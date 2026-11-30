#include "ring.h"
#include "transport.h"
#include <errno.h>

int wl_sensor_run(struct wl_peer *peer)
{
    struct wl_shared *s = peer->shared;
    uint64_t epoch = atomic_load_explicit(&s->epoch_ns, memory_order_acquire);
    for (unsigned seq = 0; seq < s->config.frames; ++seq) {
        struct wl_frame *frame = &s->frames[seq];
        frame->release_ns = epoch + (uint64_t)seq * s->config.period_ns;
        if (wl_sleep_until(frame->release_ns, s->deadline_ns))
            return -1;
        frame->sample_ns = wl_now();
        if (!frame->sample_ns)
            return -1;
        struct wl_slot *slot;
        uint64_t position;
        int available = wl_ring_write_begin(s, &slot, &position);
        if (available < 0)
            return -1;
        if (available == 0) {
            frame->disposition = 2;
            atomic_fetch_add_explicit(&s->dropped_full, 1, memory_order_relaxed);
        } else {
            struct wl_packet packet = {.frame_seq = seq, .payload_bytes = WL_PAYLOAD_BYTES};
            unsigned char *payload = s->config.transport ? packet.payload : slot->payload;
            slot->frame_seq = seq;
            for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i)
                payload[i] = wl_payload_byte(seq, i);
            slot->crc32 = wl_crc32(payload, WL_PAYLOAD_BYTES);
            if (s->config.transport) {
                packet.crc32 = slot->crc32;
                if (wl_pipe_transfer(peer, &packet, 1))
                    return -1;
            }
            frame->crc32 = slot->crc32;
            frame->publish_ns = wl_now();
            if (!frame->publish_ns)
                return -1;
            frame->disposition = 1;
            wl_ring_publish(s, position);
        }
        atomic_store_explicit(&s->attempted, seq + 1, memory_order_release);
    }
    atomic_store_explicit(&s->producer_done, 1, memory_order_release);
    uint64_t published = atomic_load_explicit(&s->published, memory_order_relaxed);
    return wl_wait_value(&s->ack, published, s->deadline_ns);
}
