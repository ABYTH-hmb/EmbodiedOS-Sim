#define _GNU_SOURCE
#include "ring.h"
#include "transport.h"
#include <errno.h>
#include <stdio.h>

static int consume(struct wl_peer *peer)
{
    struct wl_shared *s = peer->shared;
    uint64_t previous_seq = 0;
    int have_previous = 0;
    for (;;) {
        uint64_t now = wl_now();
        if (!now || now >= s->deadline_ns) {
            errno = ETIMEDOUT;
            return -1;
        }
        struct wl_slot *slot;
        uint64_t position;
        int available = wl_ring_read_begin(s, &slot, &position);
        if (available < 0)
            return -1;
        if (!available) {
            if (atomic_load_explicit(&s->producer_done, memory_order_acquire)) {
                /* done must be acquired before the final prod observation. */
                available = wl_ring_read_begin(s, &slot, &position);
                if (available < 0)
                    return -1;
                if (!available)
                    return 0;
            } else {
                if (wl_pause(s->deadline_ns))
                    return -1;
                continue;
            }
        }
        uint64_t seq = slot->frame_seq;
        if (seq >= s->config.frames || (have_previous && seq <= previous_seq)) {
            errno = EPROTO;
            return -1;
        }
        struct wl_frame *frame = &s->frames[seq];
        now = wl_now();
        if (!now || now >= s->deadline_ns || frame->disposition != 1 ||
            !frame->publish_ns || frame->publish_ns > now) {
            errno = EPROTO;
            return -1;
        }
        frame->consume_start_ns = now;
        struct wl_packet packet;
        const unsigned char *payload = slot->payload;
        if (s->config.transport) {
            if (wl_pipe_transfer(peer, &packet, 0))
                return -1;
            if (packet.frame_seq != seq || packet.payload_bytes != WL_PAYLOAD_BYTES || packet.crc32 != slot->crc32) {
                errno = EPROTO;
                return -1;
            }
            payload = packet.payload;
        }
        if (s->config.consumer_delay_ns &&
            wl_sleep_until(now + s->config.consumer_delay_ns, s->deadline_ns))
            return -1;
        /* The slot remains borrowed during processing; validate before releasing. */
        for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i) {
            if (payload[i] != wl_payload_byte((unsigned)seq, i)) {
                errno = EBADMSG;
                return -1;
            }
        }
        if (slot->crc32 != wl_crc32(payload, WL_PAYLOAD_BYTES) ||
            slot->crc32 != frame->crc32) {
            errno = EBADMSG;
            return -1;
        }
        frame->consume_finish_ns = wl_now();
        if (!frame->consume_finish_ns || frame->consume_finish_ns >= s->deadline_ns) {
            errno = ETIMEDOUT;
            return -1;
        }
        frame->verified = 1;
        previous_seq = seq;
        have_previous = 1;
        wl_ring_release(s, position);
    }
}

int main(int argc, char **argv)
{
    struct wl_peer peer;
    if (wl_peer_open(&peer, argc, argv, 1)) {
        perror("perception: inherited fds/map");
        return 1;
    }
    int failed = wl_peer_start(&peer);
    if (!failed)
        failed = consume(&peer);
    if (failed)
        perror("perception: barrier/data");
    if (wl_peer_close(&peer))
        failed = 1;
    return failed ? 1 : 0;
}
