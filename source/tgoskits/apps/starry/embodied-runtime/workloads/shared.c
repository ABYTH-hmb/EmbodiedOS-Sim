#define _GNU_SOURCE
#include "shared.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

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

int wl_wait_value(_Atomic unsigned *value, unsigned expected, uint64_t deadline)
{
    for (;;) {
        uint64_t now = wl_now();
        if (!now)
            return -1;
        if (now >= deadline) {
            errno = ETIMEDOUT;
            return -1;
        }
        unsigned observed = atomic_load_explicit(value, memory_order_acquire);
        if (observed == expected)
            return 0;
        if (observed > expected) {
            errno = EPROTO;
            return -1;
        }
        if (wl_pause(deadline))
            return -1;
    }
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
    if (argc != 4 || role > 1) {
        errno = EINVAL;
        return -1;
    }
    int fds[3];
    for (unsigned i = 0; i < 3; ++i) {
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
    if (st.st_size != (off_t)sizeof(struct wl_shared)) {
        errno = EPROTO;
        return -1;
    }
    struct wl_shared *shared = mmap(NULL, sizeof(*shared), PROT_READ | PROT_WRITE,
                                    MAP_SHARED, fds[0], 0);
    if (shared == MAP_FAILED)
        return -1;
    if (shared->magic != WL_MAGIC || shared->bytes != sizeof(*shared) ||
        !atomic_is_lock_free(&shared->published) || !atomic_is_lock_free(&shared->ack) ||
        !atomic_is_lock_free(&shared->epoch_ns) || !atomic_is_lock_free(&shared->ready_ns[role])) {
        munmap(shared, sizeof(*shared));
        errno = EPROTO;
        return -1;
    }
    *peer = (struct wl_peer){shared, fds[0], fds[1], fds[2], role};
    return 0;
}

int wl_peer_start(struct wl_peer *peer)
{
    struct wl_shared *shared = peer->shared;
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
        int result = poll(&pfd, 1, 0);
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
        if (wl_pause(shared->deadline_ns))
            return -1;
    }
    close(peer->go_fd);
    peer->go_fd = -1;
    uint64_t epoch = atomic_load_explicit(&shared->epoch_ns, memory_order_acquire);
    if (epoch <= ready || epoch >= shared->deadline_ns) {
        errno = EPROTO;
        return -1;
    }
    struct timespec ts = {(time_t)(epoch / UINT64_C(1000000000)),
                          (long)(epoch % UINT64_C(1000000000))};
    int status;
    do {
        status = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL);
    } while (status == EINTR);
    if (status) {
        errno = status;
        return -1;
    }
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
    if (close(peer->memory_fd))
        status = -1;
    if (peer->ready_fd >= 0)
        close(peer->ready_fd);
    if (peer->go_fd >= 0)
        close(peer->go_fd);
    return status;
}
