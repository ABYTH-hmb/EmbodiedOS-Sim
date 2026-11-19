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
    return 0;
}
