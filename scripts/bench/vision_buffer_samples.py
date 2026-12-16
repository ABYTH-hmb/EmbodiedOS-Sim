"""Watch real admission rejections without changing the S4 admission or stop loop.

The original synchronous one-second reports are retained. A small, nonblocking
loopback datagram can additionally attest to an actual rejected buffer import.
An optional observation only counts if it has distinct, increasing counters,
the same leases, and bracketing original reports in both clock domains.
"""
import hashlib
import json
from pathlib import Path
import socket
import struct
import threading
import time

from s4_buffer_host import BufferPressure


class ObservedBufferPressure(BufferPressure):
    """Attach a receive timestamp to each independent guest observation."""

    def probe_bytes(self):
        code = super().probe_bytes().decode()
        lhs = '    image=b"'
        assert code.count(lhs) == 1
        prefix = """    import socket, struct
    status_out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    status_out.setblocking(False)
    status_dest = ("10.0.2.2", %d)
    next_witness = time.monotonic_ns()
""" % self.feed.getsockname()[1]
        anchor = '                        rejects+=1\n'
        assert code.count(anchor) == 1
        hook = """                        stamp = time.monotonic_ns()
                        if stamp >= next_witness and len(opened) == 2 and not closed:
                            next_witness = stamp + 200_000_000
                            try:
                                status_out.sendto(struct.pack('!7Q', owner, stamp, attempts, rejects,
                                    opened[0]['handle'], opened[1]['handle'], staged), status_dest)
                            except OSError:
                                pass
"""
        instrumented = code.replace(lhs, prefix + lhs).replace(anchor, anchor + hook)
        compile(instrumented, 'vision-buffer-observer', 'exec')
        return instrumented.encode()

    def _collect(self):
        with (self.directory/'rejection-events.jsonl').open('x') as log:
            while not self.done.is_set():
                try:
                    packet, addr = self.feed.recvfrom(256)
                    received = time.monotonic_ns()
                except socket.timeout:
                    continue
                if addr[0] != '127.0.0.1' or len(packet) != 56:
                    continue
                pid, ns, attempts, rejects, h0, h1, staged = struct.unpack('!7Q', packet)
                record = dict(owner_pid=pid, guest_ns=ns, attempts=attempts, edquot=rejects,
                              handles=[h0,h1], staged_frames=staged, host_received_ns=received)
                log.write(json.dumps(record)+'\n')
                log.flush()

    def __enter__(self):
        self.done = threading.Event()
        self.feed = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.feed.bind(('127.0.0.1',0))
        self.feed.settimeout(.2)
        self.collector = threading.Thread(target=self._collect,daemon=True)
        self.collector.start()
        try:
            return super().__enter__()
        except BaseException:
            self._shutdown_witness()
            raise

    def _shutdown_witness(self):
        self.done.set()
        self.collector.join(timeout=2)
        self.feed.close()

    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self._shutdown_witness()


def with_witnesses(trial, streams):
    directory = Path(trial)/'background-buffer'
    path = directory/'rejection-events.jsonl'
    original = streams['buffer']
    start = json.loads((directory/'start.json').read_text())
    assert hashlib.sha256((directory/'probe-source.py').read_bytes()).hexdigest() == start['guest_program_sha256']
    extra = []
    for line in path.read_text().splitlines():
        sample = json.loads(line)
        for a,b in zip(original, original[1:]):
            if not (a['host_received_ns'] < sample['host_received_ns'] < b['host_received_ns']):
                continue
            assert a['owner_pid'] == b['owner_pid']
            if not all(a[k] == sample[k] == b[k] for k in ('owner_pid','handles','staged_frames')):
                break
            if not all(a[k] < sample[k] < b[k] for k in ('guest_ns','attempts','edquot')):
                break
            if sample['attempts']-sample['edquot'] != len(sample['handles']):
                break
            if extra and any(sample[k] <= extra[-1][k] for k in ('guest_ns','attempts','edquot','host_received_ns')):
                break
            # The guest reports only in the EDQUOT branch with two live
            # one-MiB handles. Neither timestamp nor count is interpolated.
            assert a['held_bytes'] == b['held_bytes'] == len(sample['handles'])*1048576 == 2097152
            extra.append(dict(sample,phase='holding',held_bytes=len(sample['handles'])*1048576,
                              source='guest-import-EDQUOT'))
            break
    joined = sorted(original+extra,key=lambda e:e['host_received_ns'])
    return dict(streams,buffer=joined)
