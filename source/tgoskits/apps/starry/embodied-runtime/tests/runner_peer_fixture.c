#define _GNU_SOURCE
#include "shared.h"
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* Faults live only in this test executable, never in production peer options. */
int main(int argc, char **argv)
{
    const char *mode = getenv("WL_TEST_PEER_MODE");
    if (!mode)
        return 90;
    if (!strcmp(mode, "early-exit"))
        return 42;
    if (!strcmp(mode, "delayed-ready")) {
        const char *closed = getenv("WL_TEST_CLOSED_FD");
        if (closed && (fcntl(atoi(closed), F_GETFD) != -1 || errno != EBADF))
            return 91;
        struct timespec ts = {0, 120000000};
        while (nanosleep(&ts, &ts) && errno == EINTR) {}
        const char *real = getenv("WL_TEST_REAL_SENSOR");
        if (!real)
            return 92;
        argv[0] = (char *)real;
        execv(real, argv);
        return 93;
    }
    if (!strcmp(mode, "no-ready")) {
        signal(SIGTERM, SIG_IGN);
        for (;;)
            pause();
    }
    struct wl_peer peer;
    if (wl_peer_open(&peer, argc, argv, 0))
        return 94;
    if (!strcmp(mode, "go-closed")) {
        close(peer.go_fd);
        peer.go_fd = -1;
        atomic_store_explicit(&peer.shared->ready_ns[0], wl_now(), memory_order_release);
        if (write(peer.ready_fd, "R", 1) != 1)
            return 95;
        /* Stay alive: the parent must reach GO and observe EPIPE, not early reap. */
        for (;;)
            pause();
    }
    if (wl_peer_start(&peer))
        return 96;
    if (!strcmp(mode, "go-stall")) {
        signal(SIGTERM, SIG_IGN);
        for (;;)
            pause();
    }
    if (!strcmp(mode, "bad-payload")) {
        int failed = 0;
        for (unsigned seq = 1; !failed && seq <= WL_FRAMES; ++seq) {
            failed = wl_wait_value(&peer.shared->ack, seq - 1, peer.shared->deadline_ns);
            if (!failed) {
                for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i)
                    peer.shared->payload[i] = wl_payload_byte(seq, i);
                if (seq == 1)
                    peer.shared->payload[0] ^= 1;
                atomic_store_explicit(&peer.shared->published, seq, memory_order_release);
            }
        }
        if (!failed)
            failed = wl_wait_value(&peer.shared->ack, WL_FRAMES, peer.shared->deadline_ns);
        wl_peer_close(&peer);
        return failed ? 44 : 0;
    }
    return 97;
}
