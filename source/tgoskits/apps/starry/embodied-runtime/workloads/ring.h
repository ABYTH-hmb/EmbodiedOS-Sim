#ifndef EMBODIED_RING_H
#define EMBODIED_RING_H
#include "shared.h"

/* A successful begin lends the slot until the same side commits its cursor.
 * Only one producer and one consumer are permitted. No second begin while borrowed. */
int wl_ring_write_begin(struct wl_shared *s, struct wl_slot **slot, uint64_t *position);
void wl_ring_publish(struct wl_shared *s, uint64_t position);
int wl_ring_read_begin(struct wl_shared *s, struct wl_slot **slot, uint64_t *position);
void wl_ring_release(struct wl_shared *s, uint64_t position);
uint32_t wl_crc32(const void *data, size_t bytes);
int wl_sensor_run(struct wl_peer *peer);
#endif
