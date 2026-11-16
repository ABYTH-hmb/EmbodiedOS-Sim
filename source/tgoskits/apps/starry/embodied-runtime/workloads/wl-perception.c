#define _GNU_SOURCE
#include "shared.h"
#include <errno.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    struct wl_peer peer;
    if (wl_peer_open(&peer, argc, argv, 1)) {
        perror("perception: inherited fds/map");
        return 1;
    }
    int failed = wl_peer_start(&peer);
    for (unsigned seq = 1; !failed && seq <= WL_FRAMES; ++seq) {
        failed = wl_wait_value(&peer.shared->published, seq, peer.shared->deadline_ns);
        if (!failed) {
            for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i) {
                if (peer.shared->payload[i] != wl_payload_byte(seq, i)) {
                    errno = EBADMSG;
                    failed = 1;
                    break;
                }
            }
            /* Publish ACK only after every byte has been checked. */
            if (!failed)
                atomic_store_explicit(&peer.shared->ack, seq, memory_order_release);
        }
    }
    if (failed)
        perror("perception: barrier/data");
    if (wl_peer_close(&peer))
        failed = 1;
    return failed ? 1 : 0;
}
