#include "vision.h"

#include <assert.h>
#include <string.h>

static uint8_t pixels[EDGE_IMAGE_BYTES];

static struct edge_vision target(unsigned x, unsigned y)
{
    memset(pixels, 0, sizeof(pixels));
    for (unsigned row = y; row < y + 10; row++) {
        for (unsigned col = x; col < x + 10; col++) {
            unsigned pos = (row * EDGE_IMAGE_WIDTH + col) * 3;
            pixels[pos + 0] = 31;
            pixels[pos + 1] = 110;
            pixels[pos + 2] = 78;
        }
    }
    return edge_find_target(pixels);
}

static void test_expiry(void)
{
    const uint64_t captured = UINT64_C(2000000000);
    const uint64_t maximum_age = (uint64_t)EDGE_IMAGE_MAX_AGE_MS * UINT64_C(1000000);
    struct edge_vision_expiry expiry = {0};

    assert(!edge_vision_expiry_matches(&expiry, 0, 0));
    edge_vision_remember_denial(&expiry, captured, 4, captured - 1);
    assert(!edge_vision_expiry_matches(&expiry, captured, 4));
    edge_vision_remember_denial(&expiry, captured, 4, captured + maximum_age);
    assert(!edge_vision_expiry_matches(&expiry, captured, 4));

    edge_vision_remember_denial(&expiry, captured, 4, captured + maximum_age + 1);
    assert(edge_vision_expiry_matches(&expiry, captured, 4));
    assert(!edge_vision_expiry_matches(&expiry, captured + 1, 4));
    assert(!edge_vision_expiry_matches(&expiry, captured, 5));
}

int main(void)
{
    struct edge_vision result = edge_find_target(pixels);
    assert(result.matches == 0 && result.turn_mrad == 0 && result.x == -1);
    result = target(4, 30);
    assert(result.matches == 100 && result.x == 8 && result.y == 34 && result.turn_mrad == 240);
    result = target(145, 50);
    assert(result.x == 149 && result.turn_mrad == -240);
    result = target(75, 55);
    assert(result.x == 79 && result.turn_mrad == 0);
    test_expiry();
    return 0;
}
