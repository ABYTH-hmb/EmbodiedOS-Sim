#!/bin/sh
echo LATEST_MAIN_BRIDGE_FIXTURE
mount -t proc proc /proc 2>/dev/null || true
ls -l /dev/embodied
/usr/bin/embodied-edge-agent 10.0.2.2 19465 19469
