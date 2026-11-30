#ifndef WL_TRANSPORT_H
#define WL_TRANSPORT_H
#include "shared.h"
struct wl_packet {
    uint64_t frame_seq;
    uint32_t crc32, payload_bytes;
    unsigned char payload[WL_PAYLOAD_BYTES];
};
_Static_assert(sizeof(struct wl_packet) == 272, "same-build pipe packet layout");
int wl_pipe_transfer(struct wl_peer *peer, struct wl_packet *packet, int writing);
#endif
