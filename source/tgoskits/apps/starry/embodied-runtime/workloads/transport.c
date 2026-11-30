#define _GNU_SOURCE
#include "transport.h"
#include <errno.h>
#include <unistd.h>

int wl_pipe_transfer(struct wl_peer *peer, struct wl_packet *packet, int writing)
{
    size_t offset = 0;
    while (offset < sizeof(*packet)) {
        uint64_t now = wl_now();
        if (!now || now >= peer->shared->deadline_ns) {
            errno = ETIMEDOUT;
            return -1;
        }
        unsigned char *bytes = (unsigned char *)packet;
        ssize_t n = writing ? write(peer->data_fd, bytes + offset, sizeof(*packet) - offset)
                            : read(peer->data_fd, bytes + offset, sizeof(*packet) - offset);
        if (n > 0) {
            offset += (size_t)n;
            atomic_fetch_add_explicit(writing ? &peer->shared->pipe_write_bytes : &peer->shared->pipe_read_bytes,
                                      (uint64_t)n, memory_order_relaxed);
        } else if (n == 0) {
            errno = EPIPE;
            return -1;
        } else if (errno != EINTR && errno != EAGAIN && errno != EWOULDBLOCK) {
            return -1;
        } else if (wl_pause(peer->shared->deadline_ns)) {
            return -1;
        }
    }
    return 0;
}
