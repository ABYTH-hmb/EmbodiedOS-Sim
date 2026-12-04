#define _GNU_SOURCE
#include "shared.h"
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

int wl_config_valid(const struct wl_config *config)
{
    if (!config->frames || config->frames > WL_MAX_FRAMES || config->slots < 2 ||
        config->slots > WL_MAX_SLOTS || (config->slots & (config->slots - 1u)) ||
        !config->period_ns || config->period_ns > UINT64_C(1000000000) ||
        config->consumer_delay_ns > UINT64_C(1000000000) || config->transport > 1 ||
        config->controller_enabled > 1 || config->background_enabled > 1 ||
        config->baseline > 2 || (config->baseline && (!config->controller_enabled || !config->background_enabled ||
        config->cpu >= 1024 || !config->runtime_hi_ns || config->runtime_hi_ns > UINT64_C(10000000))) ||
        (config->background_enabled && (config->background_memory_bytes > WL_BACKGROUND_MAX_BYTES ||
         !config->background_work_ns || config->background_work_ns > UINT64_C(10000000) ||
         config->background_work_ns > config->background_period_ns ||
         config->background_period_ns > UINT64_C(1000000000) ||
         !config->background_cycles || config->background_cycles > 1000))) {
        errno = EINVAL;
        return -1;
    }
    return 0;
}

int wl_shared_init(struct wl_shared *shared, const struct wl_config *config, uint64_t deadline)
{
    if (wl_config_valid(config))
        return -1;
    memset(shared, 0, sizeof(*shared));
    shared->magic = WL_MAGIC;
    shared->bytes = sizeof(*shared);
    shared->config = *config;
    shared->deadline_ns = deadline;
    atomic_init(&shared->epoch_ns, 0);
    atomic_init(&shared->published, config->cursor_start);
    atomic_init(&shared->ack, config->cursor_start);
    atomic_init(&shared->stop_background, 0);
    atomic_init(&shared->pipe_write_bytes, 0);
    atomic_init(&shared->pipe_read_bytes, 0);
    atomic_init(&shared->producer_done, 0);
    atomic_init(&shared->attempted, 0);
    atomic_init(&shared->dropped_full, 0);
    for (unsigned i = 0; i < WL_MAX_PEERS; ++i) {
        atomic_init(&shared->ready_ns[i], 0);
        atomic_init(&shared->start_ns[i], 0);
    }
    return 0;
}

uint64_t wl_now(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts))
        return 0;
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}

int wl_pause(uint64_t deadline)
{
    uint64_t now = wl_now();
    if (!now)
        return -1;
    if (now >= deadline) {
        errno = ETIMEDOUT;
        return -1;
    }
    uint64_t delay = deadline - now;
    if (delay > UINT64_C(1000000))
        delay = UINT64_C(1000000);
    struct timespec ts = {0, (long)delay};
    if (nanosleep(&ts, NULL) && errno != EINTR)
        return -1;
    return 0;
}

int wl_wait_value(_Atomic uint64_t *value, uint64_t expected, uint64_t deadline)
{
    for (;;) {
        uint64_t now = wl_now();
        if (!now)
            return -1;
        if (now >= deadline) {
            errno = ETIMEDOUT;
            return -1;
        }
        uint64_t observed = atomic_load_explicit(value, memory_order_acquire);
        if (observed == expected)
            return 0;
        if (wl_pause(deadline))
            return -1;
    }
}

int wl_sleep_until(uint64_t target, uint64_t deadline)
{
    if (target >= deadline) {
        errno = ETIMEDOUT;
        return -1;
    }
    struct timespec ts = {(time_t)(target / UINT64_C(1000000000)),
                          (long)(target % UINT64_C(1000000000))};
    int status;
    do {
        status = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL);
    } while (status == EINTR);
    if (status) {
        errno = status;
        return -1;
    }
    uint64_t now = wl_now();
    if (!now)
        return -1;
    if (now >= deadline) {
        errno = ETIMEDOUT;
        return -1;
    }
    return 0;
}

unsigned char wl_payload_byte(unsigned seq, unsigned offset)
{
    return (unsigned char)((seq * 17u + offset * 29u) ^ (offset >> 2));
}

static int parse_fd(const char *text)
{
    if (!text[0])
        return -1;
    unsigned long value = 0;
    for (const char *p = text; *p; ++p) {
        if (*p < '0' || *p > '9' || value > ((unsigned long)INT_MAX - (*p - '0')) / 10)
            return -1;
        value = value * 10 + (unsigned)(*p - '0');
    }
    return (int)value;
}

int wl_peer_open(struct wl_peer *peer, int argc, char **argv, unsigned role)
{
    if ((argc != 4 && argc != 5) || role >= WL_MAX_PEERS) {
        errno = EINVAL;
        return -1;
    }
    int fds[4];
    for (unsigned i = 0; i < (unsigned)argc - 1; ++i) {
        fds[i] = parse_fd(argv[i + 1]);
        int flags = fds[i] < 0 ? -1 : fcntl(fds[i], F_GETFD);
        if (flags < 0 || (flags & FD_CLOEXEC)) {
            errno = EBADF;
            return -1;
        }
        for (unsigned j = 0; j < i; ++j) {
            if (fds[i] == fds[j]) {
                errno = EINVAL;
                return -1;
            }
        }
    }
    struct stat st;
    if (fstat(fds[0], &st))
        return -1;
    /* 受管运行会把 memfd 长度向上取整到 4 KiB（内核按页计账），因此这里
     * 只要求文件不小于结构体；真正的形状校验在下面 shared->bytes。 */
    if (st.st_size < (off_t)sizeof(struct wl_shared)) {
        errno = EPROTO;
        return -1;
    }
    struct wl_shared *shared = mmap(NULL, sizeof(*shared), PROT_READ | PROT_WRITE,
                                    MAP_SHARED, fds[0], 0);
    if (shared == MAP_FAILED)
        return -1;
    if (shared->magic != WL_MAGIC || shared->bytes != sizeof(*shared) || wl_config_valid(&shared->config) ||
        !atomic_is_lock_free(&shared->published) || !atomic_is_lock_free(&shared->ack) ||
        !atomic_is_lock_free(&shared->epoch_ns) || !atomic_is_lock_free(&shared->ready_ns[role])) {
        munmap(shared, sizeof(*shared));
        errno = EPROTO;
        return -1;
    }
    if ((shared->config.transport && role < 2) != (argc == 5)) {
        munmap(shared, sizeof(*shared));
        errno = EINVAL;
        return -1;
    }
    *peer = (struct wl_peer){shared, fds[0], fds[1], fds[2], role, argc == 5 ? fds[3] : -1};
    return 0;
}

int wl_peer_start(struct wl_peer *peer)
{
    struct wl_shared *shared = peer->shared;
    if (wl_native_schedule(&shared->config, peer->role, &shared->sched[peer->role])) {
        perror("peer: native scheduling setup");
        return -1;
    }
    uint64_t ready = wl_now();
    if (!ready)
        return -1;
    atomic_store_explicit(&shared->ready_ns[peer->role], ready, memory_order_release);
    ssize_t n;
    do {
        n = write(peer->ready_fd, "R", 1);
    } while (n < 0 && errno == EINTR);
    close(peer->ready_fd);
    peer->ready_fd = -1;
    if (n != 1)
        return -1;
    for (;;) {
        struct pollfd pfd = {peer->go_fd, POLLIN, 0};
        uint64_t wait_now = wl_now();
        if (!wait_now)
            return -1;
        if (wait_now >= shared->deadline_ns) {
            errno = ETIMEDOUT;
            return -1;
        }
        uint64_t remaining_ms = (shared->deadline_ns - wait_now + UINT64_C(999999)) / UINT64_C(1000000);
        int wait_ms = remaining_ms > UINT64_C(1000) ? 1000 : (int)remaining_ms;
        if (wait_ms < 1)
            wait_ms = 1;
        int result = poll(&pfd, 1, wait_ms);
        if (result < 0 && errno != EINTR)
            return -1;
        if (result > 0) {
            char go;
            do {
                n = read(peer->go_fd, &go, 1);
            } while (n < 0 && errno == EINTR);
            if (n != 1 || go != 'G') {
                errno = EPROTO;
                return -1;
            }
            break;
        }
    }
    close(peer->go_fd);
    peer->go_fd = -1;
    uint64_t epoch = atomic_load_explicit(&shared->epoch_ns, memory_order_acquire);
    if (epoch <= ready || epoch >= shared->deadline_ns) {
        errno = EPROTO;
        return -1;
    }
    if (wl_sleep_until(epoch, shared->deadline_ns))
        return -1;
    uint64_t start = wl_now();
    if (!start || start < epoch || start >= shared->deadline_ns) {
        errno = ETIMEDOUT;
        return -1;
    }
    atomic_store_explicit(&shared->start_ns[peer->role], start, memory_order_release);
    return 0;
}

int wl_peer_close(struct wl_peer *peer)
{
    int status = munmap(peer->shared, sizeof(*peer->shared));
    if (peer->data_fd >= 0 && close(peer->data_fd))
        status = -1;
    if (close(peer->memory_fd))
        status = -1;
    if (peer->ready_fd >= 0)
        close(peer->ready_fd);
    if (peer->go_fd >= 0)
        close(peer->go_fd);
    return status;
}
