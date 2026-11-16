#ifndef EMBODIED_SHARED_H
#define EMBODIED_SHARED_H
#include <stdatomic.h>
#include <stdint.h>

#define WL_MAGIC UINT32_C(0x574c3031)
#define WL_FRAMES 32u
#define WL_PAYLOAD_BYTES 256u
#define WL_START_MARGIN_NS UINT64_C(50000000)

/* Private, same-build protocol. Each atomic must be lock-free across processes. */
struct wl_shared {
    uint32_t magic;
    uint32_t bytes;
    uint64_t deadline_ns;
    _Atomic uint64_t epoch_ns;
    _Atomic uint64_t ready_ns[2];
    _Atomic uint64_t start_ns[2];
    _Atomic unsigned published;
    _Atomic unsigned ack;
    unsigned char payload[WL_PAYLOAD_BYTES];
};

struct wl_peer {
    struct wl_shared *shared;
    int memory_fd;
    int ready_fd;
    int go_fd;
    unsigned role;
};

uint64_t wl_now(void);
int wl_pause(uint64_t deadline);
int wl_wait_value(_Atomic unsigned *value, unsigned expected, uint64_t deadline);
int wl_peer_open(struct wl_peer *peer, int argc, char **argv, unsigned role);
int wl_peer_start(struct wl_peer *peer);
int wl_peer_close(struct wl_peer *peer);
unsigned char wl_payload_byte(unsigned seq, unsigned offset);
#endif
