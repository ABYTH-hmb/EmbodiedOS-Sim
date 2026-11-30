#define _GNU_SOURCE
#include "embodied.h"
#include "ring.h"
#include "transport.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

/* Ubuntu 20.04 and the pinned musl headers predate this Linux UAPI entry.
 * Linux v6.12 assigns 436 on the two supported targets used here. */
#if !defined(SYS_close_range) && (defined(__x86_64__) || (defined(__riscv) && __riscv_xlen == 64))
#define SYS_close_range 436
#endif
#define WL_CLOSE_RANGE_CLOEXEC (1u << 2)

#ifndef RUNNER_SOURCE_SHA
#define RUNNER_SOURCE_SHA "unknown"
#endif

/* Bare mode flags, inherited across fork/exec via the child argv. */
static int g_managed = 0;
static int g_ablate = 0;
static int g_managed_ring = 0;
static int g_ablate_buffer = 0;
static uint64_t g_ring_handle = 0;
static uint64_t g_ring_lease = 0;
/* 0 = unset: leave the controller's compiled defaults alone. */
static uint64_t g_jobs = 0;
static uint64_t g_work_ns = 0;

struct child {
    pid_t pid;
    int ready[2];
    int go[2];
    int data_fd;
    int is_ready;
    int reaped;
    int status;
};

static int reap(struct child children[WL_MAX_PEERS], int before_go, int *count)
{
    int failed = 0;
    *count = 0;
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        struct child *c = &children[i];
        if (c->pid <= 0)
            continue;
        if (!c->reaped) {
            pid_t pid;
            do {
                pid = waitpid(c->pid, &c->status, WNOHANG);
            } while (pid < 0 && errno == EINTR);
            if (pid < 0)
                return -1;
            c->reaped = pid == c->pid;
        }
        if (c->reaped) {
            ++*count;
            if (before_go || !WIFEXITED(c->status) || WEXITSTATUS(c->status) != 0)
                failed = 1;
        }
    }
    if (failed) {
        errno = ECHILD;
        return -1;
    }
    return 0;
}

static void close_fd(int *fd)
{
    if (*fd >= 0)
        close(*fd);
    *fd = -1;
}

static void close_pipes(struct child children[WL_MAX_PEERS])
{
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        close_fd(&children[i].ready[0]);
        close_fd(&children[i].ready[1]);
        close_fd(&children[i].go[0]);
        close_fd(&children[i].go[1]);
    }
}

static void cleanup(struct child children[WL_MAX_PEERS], int spawned)
{
    close_pipes(children);
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i)
        if (children[i].pid > 0 && !children[i].reaped)
            (void)kill(children[i].pid, SIGTERM);
    uint64_t now = wl_now();
    uint64_t deadline = now + UINT64_C(100000000);
    int count = 0;
    while (now) {
        (void)reap(children, 0, &count);
        if (count == spawned || wl_pause(deadline))
            break;
        now = wl_now();
    }
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i)
        if (children[i].pid > 0 && !children[i].reaped)
            (void)kill(children[i].pid, SIGKILL);
    now = wl_now();
    deadline = now + UINT64_C(1000000000);
    while (now) {
        (void)reap(children, 0, &count);
        if (count == spawned || wl_pause(deadline))
            break;
        now = wl_now();
    }
    if (count != spawned)
        fprintf(stderr, "runner: cleanup incomplete spawned=%d reaped=%d\n", spawned, count);
}

static void exec_peer(const char *path, int memory_fd, struct child *c, unsigned role)
{
    /* Cover caller-owned fds too, without a potentially million-fd close loop. */
    if (syscall(SYS_close_range, (unsigned)3, UINT_MAX, WL_CLOSE_RANGE_CLOEXEC) < 0) {
        perror("runner: close_range CLOEXEC");
        _exit(126);
    }
    int fds[4] = {memory_fd, c->ready[1], c->go[0], c->data_fd};
    unsigned fd_count = c->data_fd < 0 ? 3 : 4;
    char text[4][24];
    for (unsigned i = 0; i < fd_count; ++i) {
        int flags = fcntl(fds[i], F_GETFD);
        if (flags < 0 || fcntl(fds[i], F_SETFD, flags & ~FD_CLOEXEC) < 0) {
            perror("runner: fd whitelist");
            _exit(126);
        }
        snprintf(text[i], sizeof(text[i]), "%d", fds[i]);
    }
    /* Ignored dispositions survive exec, so restore this parent-only policy. */
    if (signal(SIGPIPE, SIG_DFL) == SIG_ERR)
        _exit(126);
    char *data_args[] = {(char *)path, text[0], text[1], text[2], fd_count == 4 ? text[3] : NULL, NULL};
    int managed_work = role == 2 && g_managed;
    /* Controller-only knobs: baseline A/B must run the same job shape as the
     * managed groups, otherwise the timing columns are not comparable. */
    char jobs_text[24] = {0};
    char work_text[24] = {0};
    char *work_args[12]; /* path,--peer,3 fds,[--managed],[--ablate],[--jobs,N],[--work-ns,N],NULL */
    int work_argc = 0;
    work_args[work_argc++] = (char *)path;
    work_args[work_argc++] = "--peer";
    work_args[work_argc++] = text[0];
    work_args[work_argc++] = text[1];
    work_args[work_argc++] = text[2];
    if (managed_work)
        work_args[work_argc++] = "--managed";
    if (managed_work && g_ablate)
        work_args[work_argc++] = "--ablate";
    if (managed_work && g_ablate_buffer)
        work_args[work_argc++] = "--ablate-buffer";
    if (role == 2 && g_jobs) {
        snprintf(jobs_text, sizeof(jobs_text), "%" PRIu64, g_jobs);
        work_args[work_argc++] = "--jobs";
        work_args[work_argc++] = jobs_text;
    }
    if (role == 2 && g_work_ns) {
        snprintf(work_text, sizeof(work_text), "%" PRIu64, g_work_ns);
        work_args[work_argc++] = "--work-ns";
        work_args[work_argc++] = work_text;
    }
    work_args[work_argc] = NULL;
    execv(path, role < 2 ? data_args : work_args);
    perror("runner: exec");
    _exit(127);
}

static int wait_ready(struct child children[WL_MAX_PEERS], uint64_t deadline)
{
    for (;;) {
        int count;
        if (reap(children, 1, &count))
            return -1;
        int all_ready = 1;
        for (unsigned i = 0; i < WL_MAX_PEERS; ++i)
            if (children[i].pid > 0 && !children[i].is_ready)
                all_ready = 0;
        if (all_ready)
            return 0;
        struct pollfd fds[WL_MAX_PEERS];
        for (unsigned i = 0; i < WL_MAX_PEERS; ++i)
            fds[i] = (struct pollfd){children[i].pid <= 0 || children[i].is_ready ? -1 : children[i].ready[0], POLLIN, 0};
        int result = poll(fds, WL_MAX_PEERS, 0);
        if (result < 0 && errno != EINTR)
            return -1;
        if (result > 0) {
            for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
                if (!fds[i].revents)
                    continue;
                char token;
                ssize_t n;
                do {
                    n = read(fds[i].fd, &token, 1);
                } while (n < 0 && errno == EINTR);
                if (n != 1 || token != 'R') {
                    errno = EPROTO;
                    return -1;
                }
                children[i].is_ready = 1;
                close_fd(&children[i].ready[0]);
            }
        }
        if (wl_pause(deadline))
            return -1;
    }
}

static int parse_u64(const char *text, uint64_t *value)
{
    uint64_t result = 0;
    if (!*text)
        return -1;
    for (const char *p = text; *p; ++p) {
        if (*p < '0' || *p > '9' || result > (UINT64_MAX - (unsigned)(*p - '0')) / 10)
            return -1;
        result = result * 10 + (unsigned)(*p - '0');
    }
    *value = result;
    return 0;
}

static int validate_frames(struct wl_shared *s, uint64_t epoch)
{
    uint64_t published = atomic_load(&s->published) - s->config.cursor_start;
    uint64_t consumed = atomic_load(&s->ack) - s->config.cursor_start;
    unsigned dropped = atomic_load(&s->dropped_full), rows_published = 0, rows_dropped = 0;
    if (!published || published > s->config.frames || consumed != published ||
        published + dropped != s->config.frames || atomic_load(&s->attempted) != s->config.frames ||
        atomic_load(&s->producer_done) != 1 ||
        atomic_load(&s->pipe_write_bytes) != (s->config.transport ? published * sizeof(struct wl_packet) : 0) ||
        atomic_load(&s->pipe_read_bytes) != (s->config.transport ? published * sizeof(struct wl_packet) : 0))
        return -1;
    for (unsigned seq = 0; seq < s->config.frames; ++seq) {
        const struct wl_frame *f = &s->frames[seq];
        if (f->release_ns != epoch + (uint64_t)seq * s->config.period_ns ||
            f->sample_ns < f->release_ns || f->sample_ns >= s->deadline_ns)
            return -1;
        if (f->disposition == 2) {
            if (f->publish_ns || f->consume_start_ns || f->consume_finish_ns || f->verified || f->crc32)
                return -1;
            ++rows_dropped;
        } else if (f->disposition == 1) {
            if (!f->verified || f->publish_ns < f->sample_ns ||
                f->consume_start_ns < f->publish_ns || f->consume_finish_ns < f->consume_start_ns ||
                f->consume_finish_ns >= s->deadline_ns)
                return -1;
            ++rows_published;
        } else {
            return -1;
        }
    }
    return rows_published == published && rows_dropped == dropped ? 0 : -1;
}

static void print_frames(const struct wl_shared *s)
{
    puts("FRAME_CSV_V1_BEGIN");
    puts("frame_seq,release_ns,sample_ns,publish_ns,consume_start_ns,consume_finish_ns,payload_bytes,crc32,status,drop_reason");
    for (unsigned seq = 0; seq < s->config.frames; ++seq) {
        const struct wl_frame *f = &s->frames[seq];
        printf("%u,%" PRIu64 ",%" PRIu64 ",", seq, f->release_ns, f->sample_ns);
        if (f->disposition == 2)
            printf("NA,NA,NA,%u,NA,dropped,full\n", WL_PAYLOAD_BYTES);
        else
            printf("%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%u,%" PRIu32 ",consumed,NA\n",
                   f->publish_ns, f->consume_start_ns, f->consume_finish_ns,
                   WL_PAYLOAD_BYTES, f->crc32);
    }
    puts("FRAME_CSV_V1_END");
}

int main(int argc, char **argv)
{
    const char *paths[WL_MAX_PEERS] = {"/usr/bin/wl-sensor", "/usr/bin/wl-perception", NULL, NULL};
    unsigned timeout_ms = 3000;
    struct wl_config config = {.frames=WL_FRAMES, .slots=4, .period_ns=1000000,
        .background_memory_bytes=1048576, .background_work_ns=1000000,
        .background_period_ns=10000000, .background_cycles=1000, .runtime_hi_ns=2000000};
    int transport_explicit = -1;
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--help")) {
            puts("wl-runner [--sensor PATH] [--perception PATH] [--timeout-ms 100..30000]\n"
                 "  [--frames 1..256] [--slots 2|4|8|16] [--period-ns 1..1000000000]\n"
                 "  [--consumer-delay-ns 0..1000000000] [--cursor-start UINT64]\n"
                 "  [--transport shm|pipe] [--controller PATH] [--background PATH]\n"
                 "  [--background-memory-bytes 0..33554432] [--background-work-ns 1..10000000]\n"
                 "  [--background-period-ns 1..1000000000]\n"
                 "  [--baseline A|B] [--cpu 0..1023] [--runtime-hi-ns 1..10000000]\n"
                 "  [--jobs 1..100000] [--work-ns 1..1000000000]  (controller peer only)\n"
                 "  [--managed] [--ablate] [--ablate-buffer] [--managed-ring]");
            return 0;
        }
        if (!strcmp(argv[i], "--managed")) {
            g_managed = 1;
            continue;
        }
        if (!strcmp(argv[i], "--ablate")) {
            g_ablate = 1;
            continue;
        }
        if (!strcmp(argv[i], "--ablate-buffer")) {
            g_ablate_buffer = 1;
            continue;
        }
        if (!strcmp(argv[i], "--managed-ring")) {
            g_managed_ring = 1;
            continue;
        }
        if (i + 1 >= argc)
            goto usage;
        if (!strcmp(argv[i], "--sensor")) {
            paths[0] = argv[++i];
            continue;
        }
        if (!strcmp(argv[i], "--perception")) {
            paths[1] = argv[++i];
            continue;
        }
        if (!strcmp(argv[i], "--controller") || !strcmp(argv[i], "--background")) {
            unsigned role = !strcmp(argv[i], "--controller") ? 2 : 3;
            paths[role] = argv[++i];
            continue;
        }
        if (!strcmp(argv[i], "--baseline")) {
            const char *group = argv[++i];
            if (strcmp(group, "A") && strcmp(group, "B"))
                goto usage;
            config.baseline = !strcmp(group, "A") ? 1 : 2;
            continue;
        }
        if (!strcmp(argv[i], "--transport")) {
            const char *name = argv[++i];
            if (strcmp(name, "shm") && strcmp(name, "pipe"))
                goto usage;
            config.transport = !strcmp(name, "pipe");
            transport_explicit = (int)config.transport;
            continue;
        }
        const char *option = argv[i++];
        uint64_t value;
        if (parse_u64(argv[i], &value))
            goto usage;
        if (!strcmp(option, "--cpu")) {
            if (value >= 1024) goto usage;
            config.cpu = (unsigned)value;
        } else if (!strcmp(option, "--runtime-hi-ns")) {
            config.runtime_hi_ns = value;
        } else if (!strcmp(option, "--timeout-ms")) {
            if (value < 100 || value > 30000)
                goto usage;
            timeout_ms = (unsigned)value;
        } else if (!strcmp(option, "--frames") || !strcmp(option, "--slots")) {
            if (value > UINT_MAX)
                goto usage;
            if (!strcmp(option, "--frames"))
                config.frames = (unsigned)value;
            else
                config.slots = (unsigned)value;
        } else if (!strcmp(option, "--period-ns")) {
            config.period_ns = value;
        } else if (!strcmp(option, "--consumer-delay-ns")) {
            config.consumer_delay_ns = value;
        } else if (!strcmp(option, "--background-memory-bytes")) {
            config.background_memory_bytes = value;
        } else if (!strcmp(option, "--background-work-ns")) {
            config.background_work_ns = value;
        } else if (!strcmp(option, "--background-period-ns")) {
            config.background_period_ns = value;
        } else if (!strcmp(option, "--jobs")) {
            if (value == 0 || value > 100000)
                goto usage;
            g_jobs = value;
        } else if (!strcmp(option, "--work-ns")) {
            if (value == 0 || value > 1000000000)
                goto usage;
            g_work_ns = value;
        } else if (!strcmp(option, "--cursor-start")) {
            config.cursor_start = value;
        } else {
            goto usage;
        }
    }
    if (config.baseline) {
        if (transport_explicit >= 0 && transport_explicit != (config.baseline == 1))
            goto usage;
        config.transport = config.baseline == 1;
        if (!paths[2]) paths[2] = "/usr/bin/wl-controller";
        if (!paths[3]) paths[3] = "/usr/bin/wl-background";
    }
    config.controller_enabled = paths[2] != NULL;
    config.background_enabled = paths[3] != NULL;
    if (wl_config_valid(&config) || WL_START_MARGIN_NS +
        (uint64_t)(config.frames - 1u) * config.period_ns >= (uint64_t)timeout_ms * UINT64_C(1000000))
        goto usage;
    if (signal(SIGPIPE, SIG_IGN) == SIG_ERR) {
        perror("runner: ignore SIGPIPE");
        return 1;
    }
    printf("RUNNER_CONFIG frames=%u payload_bytes=%u timeout_ms=%u source_sha256=%s"
           " schema_version=1 planned=%u slots=%u period_ns=%" PRIu64
           " consumer_delay_ns=%" PRIu64 " cursor_start=%" PRIu64
           " transport=%s controller_enabled=%u background_enabled=%u baseline=%s cpu=%u runtime_hi_ns=%" PRIu64 " managed=%d ablation=%d\n",
           config.frames, WL_PAYLOAD_BYTES, timeout_ms, RUNNER_SOURCE_SHA, config.frames,
           config.slots, config.period_ns, config.consumer_delay_ns, config.cursor_start,
           config.transport ? "pipe" : "shm", config.controller_enabled, config.background_enabled,
            config.baseline == 1 ? "A" : config.baseline == 2 ? "B" : "none", config.cpu, config.runtime_hi_ns, g_managed, g_ablate);
    printf("RUNNER_MANAGED_EXTRA managed_ring=%d ablate_buffer=%d\n", g_managed_ring,
           g_ablate_buffer);
    fflush(stdout);
    struct child children[WL_MAX_PEERS] = {0};
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        children[i].ready[0] = children[i].ready[1] = -1;
        children[i].go[0] = children[i].go[1] = -1;
        children[i].data_fd = -1;
    }
    int data_pipe[2] = {-1, -1};
    int memory_fd = -1, spawned = 0, failed = 1;
    struct wl_shared *shared = MAP_FAILED;
    const char *stage = "create memory";
    /* 受管通路要求 memfd 带 MFD_ALLOW_SEALING（否则不允许加 seal），
     * 并且文件长度要按页对齐（受管导入按 4 KiB 粒度计账）。 */
    /* 受管导入按 4 KiB 粒度计账，所以受管运行要把共享区长度向上对齐到页
     * 边界；普通运行保持原来的精确长度，避免改变 A/B 组的行为。 */
    const size_t page = 4096u;
    size_t ring_bytes = sizeof(*shared);
    if (g_managed_ring)
        ring_bytes = (ring_bytes + page - 1u) & ~(page - 1u);
    memory_fd = memfd_create("embodied-wl",
                            MFD_CLOEXEC | (g_managed_ring ? MFD_ALLOW_SEALING : 0));
    if (memory_fd < 0 || ftruncate(memory_fd, (off_t)ring_bytes))
        goto done;
    if (g_managed_ring &&
        fcntl(memory_fd, F_ADD_SEALS, F_SEAL_SHRINK | F_SEAL_GROW) != 0)
        goto done;
    shared = mmap(NULL, sizeof(*shared), PROT_READ | PROT_WRITE, MAP_SHARED, memory_fd, 0);
    if (shared == MAP_FAILED)
        goto done;
    if (wl_shared_init(shared, &config, 0))
        goto done;
    if (g_managed_ring) {
        /* 把共享区登记成受管对象，再由 runner 持一条租约：
         * "数据面零拷贝"由用户态 memfd 环承担，"内存受管"由内核台账承担。 */
        uint32_t kernel_version = 0;
        if (emb_open() < 0 || emb_negotiate(&kernel_version) < 0)
            goto done;
        if (emb_buf_import(memory_fd, EMB_CLASS_SC, (uint64_t)ring_bytes, &g_ring_handle) < 0)
            goto done;
        if (emb_buf_attach(g_ring_handle, &g_ring_lease) < 0)
            goto done;
        printf("RUNNER_RING imported=1 handle=%llu lease=%llu bytes=%llu kernel=%u\n",
               (unsigned long long)g_ring_handle, (unsigned long long)g_ring_lease,
               (unsigned long long)ring_bytes, kernel_version);
    }
    if (!atomic_is_lock_free(&shared->published) || !atomic_is_lock_free(&shared->epoch_ns)) {
        errno = ENOTSUP;
        goto done;
    }
    uint64_t now = wl_now();
    uint64_t budget = (uint64_t)timeout_ms * UINT64_C(1000000);
    if (!now || now > UINT64_MAX - budget)
        goto done;
    shared->deadline_ns = now + budget;
    stage = "create pipes/fork";
    if (config.transport) {
        if (pipe2(data_pipe, O_CLOEXEC | O_NONBLOCK))
            goto done;
        children[0].data_fd = data_pipe[1];
        children[1].data_fd = data_pipe[0];
    }
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i)
        if (paths[i] && (pipe2(children[i].ready, O_CLOEXEC) || pipe2(children[i].go, O_CLOEXEC)))
            goto done;
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        if (!paths[i])
            continue;
        pid_t pid = fork();
        if (pid < 0)
            goto done;
        if (pid == 0)
            exec_peer(paths[i], memory_fd, &children[i], i);
        children[i].pid = pid;
        ++spawned;
    }
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        close_fd(&children[i].ready[1]);
        close_fd(&children[i].go[0]);
    }
    close_fd(&data_pipe[0]);
    close_fd(&data_pipe[1]);
    stage = "READY";
    if (wait_ready(children, shared->deadline_ns))
        goto done;
    now = wl_now();
    if (!now)
        goto done;
    uint64_t epoch = now + WL_START_MARGIN_NS;
    if (epoch >= shared->deadline_ns || epoch + (uint64_t)(config.frames - 1u) * config.period_ns >= shared->deadline_ns) {
        errno = ETIMEDOUT;
        goto done;
    }
    atomic_store_explicit(&shared->epoch_ns, epoch, memory_order_release);
    stage = "GO";
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        if (children[i].pid <= 0)
            continue;
        ssize_t n;
        do {
            n = write(children[i].go[1], "G", 1);
        } while (n < 0 && errno == EINTR);
        if (n != 1)
            goto done;
        close_fd(&children[i].go[1]);
    }
    stage = "wait children";
    for (;;) {
        int count;
        if (reap(children, 0, &count))
            goto done;
        if (children[0].reaped && children[1].reaped &&
            (children[2].pid <= 0 || children[2].reaped))
            atomic_store_explicit(&shared->stop_background, 1, memory_order_release);
        if (count == spawned)
            break;
        if (wl_pause(shared->deadline_ns))
            goto done;
    }
    stage = "validate results";
    now = wl_now();
    if (!now)
        goto done;
    if (now >= shared->deadline_ns) {
        errno = ETIMEDOUT;
        goto done;
    }
    errno = EPROTO;
    if (validate_frames(shared, epoch))
        goto done;
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        if (children[i].pid <= 0)
            continue;
        uint64_t ready = atomic_load_explicit(&shared->ready_ns[i], memory_order_acquire);
        uint64_t start = atomic_load_explicit(&shared->start_ns[i], memory_order_acquire);
        if (!ready || ready >= epoch || start < epoch || start >= shared->deadline_ns)
            goto done;
    }
    failed = 0;
done:
    if (g_ring_lease) {
        /* 先销毁对象（进 CLOSING，页与额度留到租约释放），再释放租约；
         * 两条返回值都打印出来，便于用例与报告核对顺序。 */
        int destroy_rc = emb_buf_destroy(g_ring_handle);
        int detach_rc = emb_buf_detach(g_ring_lease);
        printf("RUNNER_RING_RELEASED destroy=%d detach=%d\n", destroy_rc, detach_rc);
        g_ring_lease = 0;
        g_ring_handle = 0;
    }
    close_fd(&data_pipe[0]);
    close_fd(&data_pipe[1]);
    if (failed) {
        int error = errno;
        fprintf(stderr, "runner: %s: %s\n", stage, strerror(error));
        cleanup(children, spawned);
    } else {
        close_pipes(children);
    }
    int reaped = 0;
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        struct child *c = &children[i];
        if (c->pid <= 0)
            continue;
        reaped += c->reaped;
        printf("RUNNER_CHILD role=%s pid=%ld reaped=%d exit=%d signal=%d ready_ns=%" PRIu64
               " start_ns=%" PRIu64 "\n", (const char *[]) {"sensor", "perception", "controller", "background"}[i], (long)c->pid,
               c->reaped, c->reaped && WIFEXITED(c->status) ? WEXITSTATUS(c->status) : -1,
               c->reaped && WIFSIGNALED(c->status) ? WTERMSIG(c->status) : 0,
               shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->ready_ns[i], memory_order_acquire),
               shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->start_ns[i], memory_order_acquire));
    }
    if (!failed && config.baseline) {
        for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
            const struct wl_sched_observed *o = &shared->sched[i];
            printf("RUNNER_SCHED role=%s policy=%u cpu=%u affinity_count=%u runtime_ns=%" PRIu64
                   " deadline_ns=%" PRIu64 " period_ns=%" PRIu64 "\n",
                   (const char *[]) {"sensor", "perception", "controller", "background"}[i],
                   o->policy, o->cpu, o->affinity_count, o->runtime_ns, o->deadline_ns, o->period_ns);
        }
    }
    uint64_t published = shared == MAP_FAILED ? 0 : atomic_load(&shared->published) - config.cursor_start;
    uint64_t ack = shared == MAP_FAILED ? 0 : atomic_load(&shared->ack) - config.cursor_start;
    uint64_t written = shared == MAP_FAILED ? 0 : atomic_load(&shared->pipe_write_bytes);
    uint64_t read_bytes = shared == MAP_FAILED ? 0 : atomic_load(&shared->pipe_read_bytes);
    unsigned dropped = shared == MAP_FAILED ? 0 : atomic_load(&shared->dropped_full);
    uint64_t reported_epoch = shared == MAP_FAILED ? 0 : atomic_load(&shared->epoch_ns);
    uint64_t deadline = shared == MAP_FAILED ? 0 : shared->deadline_ns;
    if (!failed)
        print_frames(shared);
    if (shared != MAP_FAILED && munmap(shared, sizeof(*shared)))
        failed = 1;
    if (memory_fd >= 0 && close(memory_fd))
        failed = 1;
    printf("RUNNER_SUMMARY result=%s spawned=%d reaped=%d published=%" PRIu64
           " ack=%" PRIu64 " epoch_ns=%" PRIu64 " planned=%u dropped_full=%u deadline_ns=%" PRIu64 " transport=%s"
           " pipe_write_bytes=%" PRIu64 " pipe_read_bytes=%" PRIu64 " copied_payload_bytes=%" PRIu64 "\n",
           failed ? "failed" : "ok", spawned, reaped, published, ack, reported_epoch,
           config.frames, dropped, deadline, config.transport ? "pipe" : "shm",
           written, read_bytes, config.transport ? published * WL_PAYLOAD_BYTES * 2 : 0);
    if (!failed)
        puts("RUNNER_OK");
    if (fflush(stdout) || ferror(stdout))
        failed = 1;
    return failed ? 1 : 0;
usage:
    fprintf(stderr, "runner: invalid arguments; use --help\n");
    return 2;
}
