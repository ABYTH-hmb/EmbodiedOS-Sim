#include "vision.h"

struct edge_vision edge_find_target(const uint8_t pixels[EDGE_IMAGE_BYTES])
{
    struct edge_vision result = {.x = -1, .y = -1};
    int sum_x = 0, sum_y = 0;
    for (int y = 0; y < EDGE_IMAGE_HEIGHT; y++) {
        for (int x = 0; x < EDGE_IMAGE_WIDTH; x++) {
            int offset = (y * EDGE_IMAGE_WIDTH + x) * 3;
            int red = pixels[offset], green = pixels[offset + 1], blue = pixels[offset + 2];
            if (green >= 65 && green - red >= 35 && green - blue >= 15) {
                sum_x += x;
                sum_y += y;
                result.matches++;
            }
        }
    }
    if (result.matches < 25)
        return result;

    result.x = sum_x / result.matches;
    result.y = sum_y / result.matches;
    int error = EDGE_IMAGE_WIDTH / 2 - result.x;
    if (error >= -8 && error <= 8)
        return result;

    int delta = error * 8;
    if (delta > EDGE_TURN_LIMIT_MRAD)
        delta = EDGE_TURN_LIMIT_MRAD;
    if (delta < -EDGE_TURN_LIMIT_MRAD)
        delta = -EDGE_TURN_LIMIT_MRAD;
    result.turn_mrad = delta;
    return result;
}
