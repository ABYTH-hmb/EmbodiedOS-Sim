#define _GNU_SOURCE
#include "ring.h"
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

struct child {
    pid_t pid;
    int ready[2];
    int go[2];
    int is_ready;
    int reaped;
    int status;
};

static int reap(struct child children[2], int before_go, int *count)
{
    int failed = 0;
    *count = 0;
    for (unsigned i = 0; i < 2; ++i) {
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

static void close_pipes(struct child children[2])
{
    for (unsigned i = 0; i < 2; ++i) {
        close_fd(&children[i].ready[0]);
        close_fd(&children[i].ready[1]);
        close_fd(&children[i].go[0]);
        close_fd(&children[i].go[1]);
    }
}

static void cleanup(struct child children[2], int spawned)
{
    close_pipes(children);
    for (unsigned i = 0; i < 2; ++i)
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
    for (unsigned i = 0; i < 2; ++i)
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

static void exec_peer(const char *path, int memory_fd, struct child *c)
{
    /* Cover caller-owned fds too, without a potentially million-fd close loop. */
    if (syscall(SYS_close_range, (unsigned)3, UINT_MAX, WL_CLOSE_RANGE_CLOEXEC) < 0) {
        perror("runner: close_range CLOEXEC");
        _exit(126);
    }
    int fds[3] = {memory_fd, c->ready[1], c->go[0]};
    char text[3][24];
    for (unsigned i = 0; i < 3; ++i) {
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
    char *args[] = {(char *)path, text[0], text[1], text[2], NULL};
    execv(path, args);
    perror("runner: exec");
    _exit(127);
}

static int wait_ready(struct child children[2], uint64_t deadline)
{
    for (;;) {
        int count;
        if (reap(children, 1, &count))
            return -1;
        if (children[0].is_ready && children[1].is_ready)
            return 0;
        struct pollfd fds[2];
        for (unsigned i = 0; i < 2; ++i)
            fds[i] = (struct pollfd){children[i].is_ready ? -1 : children[i].ready[0], POLLIN, 0};
        int result = poll(fds, 2, 0);
        if (result < 0 && errno != EINTR)
            return -1;
        if (result > 0) {
            for (unsigned i = 0; i < 2; ++i) {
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
        atomic_load(&s->producer_done) != 1)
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
    const char *paths[2] = {"/usr/bin/wl-sensor", "/usr/bin/wl-perception"};
    unsigned timeout_ms = 3000;
    struct wl_config config = {WL_FRAMES, 4, 1000000, 0, 0};
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--help")) {
            puts("wl-runner [--sensor PATH] [--perception PATH] [--timeout-ms 100..30000]\n"
                 "  [--frames 1..256] [--slots 2|4|8|16] [--period-ns 1..1000000000]\n"
                 "  [--consumer-delay-ns 0..1000000000] [--cursor-start UINT64]");
            return 0;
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
        const char *option = argv[i++];
        uint64_t value;
        if (parse_u64(argv[i], &value))
            goto usage;
        if (!strcmp(option, "--timeout-ms")) {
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
        } else if (!strcmp(option, "--cursor-start")) {
            config.cursor_start = value;
        } else {
            goto usage;
        }
    }
    if (wl_config_valid(&config) || WL_START_MARGIN_NS +
        (uint64_t)(config.frames - 1u) * config.period_ns >= (uint64_t)timeout_ms * UINT64_C(1000000))
        goto usage;
    if (signal(SIGPIPE, SIG_IGN) == SIG_ERR) {
        perror("runner: ignore SIGPIPE");
        return 1;
    }
    printf("RUNNER_CONFIG frames=%u payload_bytes=%u timeout_ms=%u source_sha256=%s"
           " schema_version=1 planned=%u slots=%u period_ns=%" PRIu64
           " consumer_delay_ns=%" PRIu64 " cursor_start=%" PRIu64 "\n",
           config.frames, WL_PAYLOAD_BYTES, timeout_ms, RUNNER_SOURCE_SHA, config.frames,
           config.slots, config.period_ns, config.consumer_delay_ns, config.cursor_start);
    fflush(stdout);
    struct child children[2] = {
        {.ready = {-1, -1}, .go = {-1, -1}},
        {.ready = {-1, -1}, .go = {-1, -1}},
    };
    int memory_fd = -1, spawned = 0, failed = 1;
    struct wl_shared *shared = MAP_FAILED;
    const char *stage = "create memory";
    memory_fd = memfd_create("embodied-wl", MFD_CLOEXEC);
    if (memory_fd < 0 || ftruncate(memory_fd, sizeof(*shared)))
        goto done;
    shared = mmap(NULL, sizeof(*shared), PROT_READ | PROT_WRITE, MAP_SHARED, memory_fd, 0);
    if (shared == MAP_FAILED)
        goto done;
    if (wl_shared_init(shared, &config, 0))
        goto done;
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
    for (unsigned i = 0; i < 2; ++i)
        if (pipe2(children[i].ready, O_CLOEXEC) || pipe2(children[i].go, O_CLOEXEC))
            goto done;
    for (unsigned i = 0; i < 2; ++i) {
        pid_t pid = fork();
        if (pid < 0)
            goto done;
        if (pid == 0)
            exec_peer(paths[i], memory_fd, &children[i]);
        children[i].pid = pid;
        ++spawned;
    }
    for (unsigned i = 0; i < 2; ++i) {
        close_fd(&children[i].ready[1]);
        close_fd(&children[i].go[0]);
    }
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
    for (unsigned i = 0; i < 2; ++i) {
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
    for (unsigned i = 0; i < 2; ++i) {
        uint64_t ready = atomic_load_explicit(&shared->ready_ns[i], memory_order_acquire);
        uint64_t start = atomic_load_explicit(&shared->start_ns[i], memory_order_acquire);
        if (!ready || ready >= epoch || start < epoch || start >= shared->deadline_ns)
            goto done;
    }
    failed = 0;
done:
    if (failed) {
        int error = errno;
        fprintf(stderr, "runner: %s: %s\n", stage, strerror(error));
        cleanup(children, spawned);
    } else {
        close_pipes(children);
    }
    int reaped = 0;
    for (unsigned i = 0; i < 2; ++i) {
        struct child *c = &children[i];
        if (c->pid <= 0)
            continue;
        reaped += c->reaped;
        printf("RUNNER_CHILD role=%s pid=%ld reaped=%d exit=%d signal=%d ready_ns=%" PRIu64
               " start_ns=%" PRIu64 "\n", i == 0 ? "sensor" : "perception", (long)c->pid,
               c->reaped, c->reaped && WIFEXITED(c->status) ? WEXITSTATUS(c->status) : -1,
               c->reaped && WIFSIGNALED(c->status) ? WTERMSIG(c->status) : 0,
               shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->ready_ns[i], memory_order_acquire),
               shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->start_ns[i], memory_order_acquire));
    }
    uint64_t published = shared == MAP_FAILED ? 0 : atomic_load(&shared->published) - config.cursor_start;
    uint64_t ack = shared == MAP_FAILED ? 0 : atomic_load(&shared->ack) - config.cursor_start;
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
           " ack=%" PRIu64 " epoch_ns=%" PRIu64 " planned=%u dropped_full=%u deadline_ns=%" PRIu64 "\n",
           failed ? "failed" : "ok", spawned, reaped, published, ack, reported_epoch,
           config.frames, dropped, deadline);
    if (!failed)
        puts("RUNNER_OK");
    if (fflush(stdout) || ferror(stdout))
        failed = 1;
    return failed ? 1 : 0;
usage:
    fprintf(stderr, "runner: invalid arguments; use --help\n");
    return 2;
}
