#define _GNU_SOURCE
#include "ring.h"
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
        struct wl_shared *s = peer.shared;
        uint64_t epoch = atomic_load(&s->epoch_ns);
        int failed = 0;
        for (unsigned seq = 0; !failed && seq < s->config.frames; ++seq) {
            struct wl_frame *frame = &s->frames[seq];
            frame->release_ns = epoch + (uint64_t)seq * s->config.period_ns;
            failed = wl_sleep_until(frame->release_ns, s->deadline_ns);
            if (failed)
                break;
            frame->sample_ns = wl_now();
            struct wl_slot *slot;
            uint64_t position;
            int available = wl_ring_write_begin(s, &slot, &position);
            if (available < 0) {
                failed = 1;
                break;
            }
            if (!available) {
                frame->disposition = 2;
                atomic_fetch_add(&s->dropped_full, 1);
            } else {
                slot->frame_seq = seq;
                for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i)
                    slot->payload[i] = wl_payload_byte(seq, i);
                slot->crc32 = wl_crc32(slot->payload, WL_PAYLOAD_BYTES);
                if (seq == 0)
                    slot->payload[0] ^= 1;
                frame->crc32 = slot->crc32;
                frame->publish_ns = wl_now();
                frame->disposition = 1;
                wl_ring_publish(s, position);
            }
            atomic_store(&s->attempted, seq + 1);
        }
        atomic_store_explicit(&s->producer_done, 1, memory_order_release);
        if (!failed)
            failed = wl_wait_value(&s->ack, atomic_load(&s->published), s->deadline_ns);
        wl_peer_close(&peer);
        return failed ? 44 : 0;
    }
    return 97;
}
