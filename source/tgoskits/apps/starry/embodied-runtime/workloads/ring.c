#include "ring.h"
#include <errno.h>

int wl_ring_write_begin(struct wl_shared *s, struct wl_slot **slot, uint64_t *position)
{
    uint64_t p = atomic_load_explicit(&s->published, memory_order_relaxed);
    uint64_t c = atomic_load_explicit(&s->ack, memory_order_acquire);
    uint64_t used = p - c;
    if (used > s->config.slots) {
        errno = EPROTO;
        return -1;
    }
    if (used == s->config.slots)
        return 0;
    *position = p;
    *slot = &s->slots[p & (s->config.slots - 1u)];
    return 1;
}

void wl_ring_publish(struct wl_shared *s, uint64_t position)
{
    atomic_store_explicit(&s->published, position + UINT64_C(1), memory_order_release);
}

int wl_ring_read_begin(struct wl_shared *s, struct wl_slot **slot, uint64_t *position)
{
    uint64_t c = atomic_load_explicit(&s->ack, memory_order_relaxed);
    uint64_t p = atomic_load_explicit(&s->published, memory_order_acquire);
    uint64_t used = p - c;
    if (used > s->config.slots) {
        errno = EPROTO;
        return -1;
    }
    if (used == 0)
        return 0;
    *position = c;
    *slot = &s->slots[c & (s->config.slots - 1u)];
    return 1;
}

void wl_ring_release(struct wl_shared *s, uint64_t position)
{
    atomic_store_explicit(&s->ack, position + UINT64_C(1), memory_order_release);
}

/* CRC-32/ISO-HDLC: reflected 0xedb88320, init/xorout 0xffffffff. */
uint32_t wl_crc32(const void *data, size_t bytes)
{
    const unsigned char *p = data;
    uint32_t crc = UINT32_MAX;
    for (size_t i = 0; i < bytes; ++i) {
        crc ^= p[i];
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ (UINT32_C(0xedb88320) & (0u - (crc & 1u)));
    }
    return crc ^ UINT32_MAX;
}
