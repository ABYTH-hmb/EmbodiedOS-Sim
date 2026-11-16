#define _GNU_SOURCE
#include "shared.h"
#include <stdio.h>

int main(int argc, char **argv)
{
    struct wl_peer peer;
    if (wl_peer_open(&peer, argc, argv, 0)) {
        perror("sensor: inherited fds/map");
        return 1;
    }
    int failed = wl_peer_start(&peer);
    for (unsigned seq = 1; !failed && seq <= WL_FRAMES; ++seq) {
        failed = wl_wait_value(&peer.shared->ack, seq - 1, peer.shared->deadline_ns);
        if (!failed) {
            for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i)
                peer.shared->payload[i] = wl_payload_byte(seq, i);
            /* The acquire ACK above authorizes reusing the single payload slot. */
            atomic_store_explicit(&peer.shared->published, seq, memory_order_release);
        }
    }
    if (!failed)
        failed = wl_wait_value(&peer.shared->ack, WL_FRAMES, peer.shared->deadline_ns);
    if (failed)
        perror("sensor: barrier/data");
    if (wl_peer_close(&peer))
        failed = 1;
    return failed ? 1 : 0;
}
