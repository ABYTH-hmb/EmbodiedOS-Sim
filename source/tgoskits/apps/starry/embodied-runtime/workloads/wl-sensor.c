#define _GNU_SOURCE
#include "ring.h"
#include <stdio.h>

int main(int argc, char **argv)
{
    struct wl_peer peer;
    if (wl_peer_open(&peer, argc, argv, 0)) {
        perror("sensor: inherited fds/map");
        return 1;
    }
    int failed = wl_peer_start(&peer);
    if (!failed)
        failed = wl_sensor_run(&peer);
    if (failed)
        perror("sensor: barrier/data");
    if (wl_peer_close(&peer))
        failed = 1;
    return failed ? 1 : 0;
}
