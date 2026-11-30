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

bool edge_vision_expiry_matches(const struct edge_vision_expiry *expiry, uint64_t captured_ns,
                                int sequence)
{
    return captured_ns != 0 && expiry->captured_ns == captured_ns && expiry->sequence == sequence;
}

void edge_vision_remember_denial(struct edge_vision_expiry *expiry, uint64_t captured_ns,
                                 int sequence, uint64_t checked_ns)
{
    /* Only an elapsed deadline is permanent. A future timestamp or a failed
     * check needs a new kernel decision on the next poll. */
    if (captured_ns && checked_ns >= captured_ns &&
        checked_ns - captured_ns > (uint64_t)EDGE_IMAGE_MAX_AGE_MS * UINT64_C(1000000)) {
        *expiry = (struct edge_vision_expiry){.captured_ns = captured_ns, .sequence = sequence};
    }
}
