#ifndef EMBODIED_SHARED_H
#define EMBODIED_SHARED_H
#include "native_sched.h"
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

#define WL_MAGIC UINT32_C(0x574c3034)
#define WL_MAX_PEERS 4u
#define WL_BACKGROUND_MAX_BYTES UINT64_C(33554432)
#define WL_FRAMES 32u
#define WL_MAX_FRAMES 256u
#define WL_MAX_SLOTS 16u
#define WL_PAYLOAD_BYTES 256u
#define WL_START_MARGIN_NS UINT64_C(50000000)

struct wl_config {
    unsigned frames;
    unsigned slots;
    uint64_t period_ns;
    uint64_t consumer_delay_ns;
    uint64_t cursor_start;
    unsigned transport; /* 0 shared payload, 1 pipe payload. */
    unsigned controller_enabled, background_enabled;
    uint64_t background_memory_bytes, background_work_ns, background_period_ns;
    unsigned background_cycles;
    unsigned baseline, cpu; /* 0 unchanged, 1 A/Fair, 2 B/native Deadline. */
    uint64_t runtime_hi_ns;
};

struct wl_slot {
    uint64_t frame_seq;
    uint32_t crc32;
    unsigned char payload[WL_PAYLOAD_BYTES];
};

/* Producer initializes its fields before publishing; consumer writes only its fields. */
struct wl_frame {
    uint64_t release_ns, sample_ns, publish_ns;
    uint64_t consume_start_ns, consume_finish_ns;
    uint32_t crc32;
    unsigned disposition; /* 1 = published, 2 = dropped-full; producer-owned. */
    unsigned verified;    /* Consumer-owned. */
};

/* Private, same-build protocol; lock-free atomics on coherent MAP_SHARED memory. */
struct wl_shared {
    uint32_t magic;
    uint32_t bytes;
    struct wl_config config;
    uint64_t deadline_ns;
    _Atomic uint64_t epoch_ns;
    _Atomic uint64_t ready_ns[WL_MAX_PEERS];
    _Atomic uint64_t start_ns[WL_MAX_PEERS];
    _Atomic uint64_t published;
    _Atomic uint64_t ack;
    _Atomic unsigned stop_background;
    _Atomic uint64_t pipe_write_bytes, pipe_read_bytes;
    _Atomic unsigned producer_done;
    _Atomic unsigned attempted;
    _Atomic unsigned dropped_full;
    struct wl_sched_observed sched[WL_MAX_PEERS];
    struct wl_slot slots[WL_MAX_SLOTS];
    struct wl_frame frames[WL_MAX_FRAMES];
};

struct wl_peer {
    struct wl_shared *shared;
    int memory_fd;
    int ready_fd;
    int go_fd;
    unsigned role;
    int data_fd;
};

int wl_config_valid(const struct wl_config *config);
int wl_shared_init(struct wl_shared *shared, const struct wl_config *config, uint64_t deadline);
uint64_t wl_now(void);
int wl_pause(uint64_t deadline);
int wl_sleep_until(uint64_t target, uint64_t deadline);
int wl_wait_value(_Atomic uint64_t *value, uint64_t expected, uint64_t deadline);
int wl_peer_open(struct wl_peer *peer, int argc, char **argv, unsigned role);
int wl_peer_start(struct wl_peer *peer);
int wl_peer_close(struct wl_peer *peer);
unsigned char wl_payload_byte(unsigned seq, unsigned offset);
#endif
