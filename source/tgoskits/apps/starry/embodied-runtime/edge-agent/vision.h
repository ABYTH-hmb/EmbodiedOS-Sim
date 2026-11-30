#ifndef EMBODIED_EDGE_VISION_H
#define EMBODIED_EDGE_VISION_H

#include <stdint.h>

enum {
    EDGE_IMAGE_WIDTH = 160,
    EDGE_IMAGE_HEIGHT = 120,
    EDGE_IMAGE_BYTES = EDGE_IMAGE_WIDTH * EDGE_IMAGE_HEIGHT * 3,
    EDGE_IMAGE_MAX_AGE_MS = 1500,
    EDGE_TURN_LIMIT_MRAD = 240,
};

struct edge_vision {
    int x, y;
    int matches;
    int turn_mrad;
    uint32_t crc32;
};

struct edge_vision edge_find_target(const uint8_t pixels[EDGE_IMAGE_BYTES]);

#endif
