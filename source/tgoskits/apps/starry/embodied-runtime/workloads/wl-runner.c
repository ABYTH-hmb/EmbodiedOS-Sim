#define _GNU_SOURCE
#include "shared.h"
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

static int parse_timeout(const char *text, unsigned *value)
{
    unsigned result = 0;
    if (!*text)
        return -1;
    for (const char *p = text; *p; ++p) {
        if (*p < '0' || *p > '9' || result > (30000u - (unsigned)(*p - '0')) / 10)
            return -1;
        result = result * 10 + (unsigned)(*p - '0');
    }
    if (result < 100 || result > 30000)
        return -1;
    *value = result;
    return 0;
}

int main(int argc, char **argv)
{
    const char *paths[2] = {"/usr/bin/wl-sensor", "/usr/bin/wl-perception"};
    unsigned timeout_ms = 3000;
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--help")) {
            puts("wl-runner [--sensor PATH] [--perception PATH] [--timeout-ms 100..30000]");
            return 0;
        }
        if (i + 1 >= argc)
            goto usage;
        if (!strcmp(argv[i], "--sensor"))
            paths[0] = argv[++i];
        else if (!strcmp(argv[i], "--perception"))
            paths[1] = argv[++i];
        else if (!strcmp(argv[i], "--timeout-ms")) {
            if (parse_timeout(argv[++i], &timeout_ms))
                goto usage;
        } else {
            goto usage;
        }
    }
    if (signal(SIGPIPE, SIG_IGN) == SIG_ERR) {
        perror("runner: ignore SIGPIPE");
        return 1;
    }
    printf("RUNNER_CONFIG frames=%u payload_bytes=%u timeout_ms=%u source_sha256=%s\n",
           WL_FRAMES, WL_PAYLOAD_BYTES, timeout_ms, RUNNER_SOURCE_SHA);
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
    memset(shared, 0, sizeof(*shared));
    shared->magic = WL_MAGIC;
    shared->bytes = sizeof(*shared);
    atomic_init(&shared->epoch_ns, 0);
    atomic_init(&shared->published, 0);
    atomic_init(&shared->ack, 0);
    for (unsigned i = 0; i < 2; ++i) {
        atomic_init(&shared->ready_ns[i], 0);
        atomic_init(&shared->start_ns[i], 0);
    }
    if (!atomic_is_lock_free(&shared->published) || !atomic_is_lock_free(&shared->epoch_ns)) {
        errno = ENOTSUP;
        goto done;
    }
    uint64_t now = wl_now();
    if (!now)
        goto done;
    shared->deadline_ns = now + (uint64_t)timeout_ms * UINT64_C(1000000);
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
    if (epoch >= shared->deadline_ns) {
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
    if (atomic_load_explicit(&shared->published, memory_order_acquire) != WL_FRAMES ||
        atomic_load_explicit(&shared->ack, memory_order_acquire) != WL_FRAMES)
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
    unsigned published = shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->published, memory_order_acquire);
    unsigned ack = shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->ack, memory_order_acquire);
    uint64_t reported_epoch = shared == MAP_FAILED ? 0 : atomic_load_explicit(&shared->epoch_ns, memory_order_acquire);
    if (shared != MAP_FAILED && munmap(shared, sizeof(*shared)))
        failed = 1;
    if (memory_fd >= 0 && close(memory_fd))
        failed = 1;
    printf("RUNNER_SUMMARY result=%s spawned=%d reaped=%d published=%u ack=%u epoch_ns=%" PRIu64 "\n",
           failed ? "failed" : "ok", spawned, reaped, published, ack, reported_epoch);
    if (!failed)
        puts("RUNNER_OK");
    if (fflush(stdout) || ferror(stdout))
        failed = 1;
    return failed ? 1 : 0;
usage:
    fprintf(stderr, "runner: invalid arguments; use --help\n");
    return 2;
}
