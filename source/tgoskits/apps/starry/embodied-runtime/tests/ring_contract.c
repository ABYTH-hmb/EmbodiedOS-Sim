#include "ring.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "ring contract line %d: %s\n", __LINE__, #x); free(s); return 1; } } while (0)

int ring_contract_tests(void)
{
    struct wl_shared *s = calloc(1, sizeof(*s));
    if (!s)
        return 1;
    const uint64_t origins[] = {0, UINT64_MAX - 3};
    for (unsigned test = 0; test < 2; ++test) {
        struct wl_config config = {.frames=32, .slots=4, .period_ns=1000000, .cursor_start=origins[test]};
        CHECK(wl_shared_init(s, &config, UINT64_MAX) == 0);
        struct wl_slot *slot;
        uint64_t position;
        CHECK(wl_ring_read_begin(s, &slot, &position) == 0);
        for (uint64_t seq = 0; seq < 4; ++seq) {
            CHECK(wl_ring_write_begin(s, &slot, &position) == 1);
            slot->frame_seq = seq;
            memset(slot->payload, (int)(seq + 1), WL_PAYLOAD_BYTES);
            wl_ring_publish(s, position);
        }
        CHECK(wl_ring_read_begin(s, &slot, &position) == 1);
        struct wl_slot snapshot = *slot;
        struct wl_slot *held = slot;
        uint64_t held_position = position;
        uint64_t old_prod = atomic_load(&s->published), old_cons = atomic_load(&s->ack);
        CHECK(wl_ring_write_begin(s, &slot, &position) == 0);
        CHECK(atomic_load(&s->published) == old_prod && atomic_load(&s->ack) == old_cons);
        CHECK(held->frame_seq == snapshot.frame_seq && held->crc32 == snapshot.crc32);
        CHECK(memcmp(held->payload, snapshot.payload, WL_PAYLOAD_BYTES) == 0);
        wl_ring_release(s, held_position);
        CHECK(wl_ring_write_begin(s, &slot, &position) == 1);
        slot->frame_seq = 99;
        wl_ring_publish(s, position);
        const uint64_t expected[] = {1, 2, 3, 99};
        for (unsigned i = 0; i < 4; ++i) {
            CHECK(wl_ring_read_begin(s, &slot, &position) == 1);
            CHECK(slot->frame_seq == expected[i]);
            wl_ring_release(s, position);
        }
        CHECK(wl_ring_read_begin(s, &slot, &position) == 0);
        CHECK(atomic_load(&s->published) == atomic_load(&s->ack));
        CHECK(atomic_load(&s->published) == origins[test] + UINT64_C(5));
        for (uint64_t i = 0; i < 64; ++i) {
            CHECK(wl_ring_write_begin(s, &slot, &position) == 1);
            slot->frame_seq = i;
            wl_ring_publish(s, position);
            CHECK(wl_ring_read_begin(s, &slot, &position) == 1 && slot->frame_seq == i);
            wl_ring_release(s, position);
        }
    }
    CHECK(wl_crc32("123456789", 9) == UINT32_C(0xcbf43926));
    struct wl_config invalid = {.frames=32, .slots=3, .period_ns=1000000};
    CHECK(wl_shared_init(s, &invalid, UINT64_MAX) == -1);
    free(s);
    puts("SPSC_RING_CONTRACT_PASSED");
    return 0;
}
#ifdef WL_CONTRACT_MAIN
int main(void) { return ring_contract_tests(); }
#endif
