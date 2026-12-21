"""One-shot local timing probe for our Studio forwarding socket. No payloads."""
import json
import os
import re
import time
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def ids(proc):
    known = set()
    for path in (proc / 'fd').iterdir():
        try:
            link = os.readlink(path)
        except OSError:
            continue
        match = re.fullmatch(r'socket:\[(\d+)\]', link)
        if match:
            known.add(match[1])
    return known


def queue_snapshot(fp, port, known):
    fp.seek(0)
    own = '0100007F:%04X' % port
    rows = []
    for line in fp:
        if own not in line:
            continue
        x = line.split()
        if x[1] != own or x[3] != '01' or not x[2].startswith('0100007F:') or x[9] not in known:
            continue
        tx, rx = x[4].split(':')
        rows.append((int(x[2].split(':')[1], 16), int(x[9]), int(rx, 16), int(tx, 16)))
    return rows


def task(pid):
    stat = (pid/'stat').read_text().rsplit(')', 1)[1].split()
    return [int(pid.name), *map(int, (pid/'schedstat').read_text().split()),
            int(stat[7]), int(stat[9]), int(stat[40])]


def observe(root, done, endpoint):
    box = root/'empty-stop'
    while not (box/'stop-intent.json').is_file():
        if done.wait(.07):
            return
    identity = read(root/'qemu-identity.json')
    pid = str(identity['pid'])
    proc = Path('/proc')/pid
    cmd = (proc/'cmdline').read_bytes().split(b'\x00')
    port, = [int(m.group(1)) for arg in cmd
             for m in [re.search(rb'hostfwd=tcp:127\.0\.0\.1:(\d+)-:3000', arg)] if m]
    assert identity['vcpu_handles'] == ['0'] and identity['launch_flags']['-cpu'] == 'host,+invtsc'
    # Select by actual guest CPU ticks, not the process name.
    threads = [proc/'task'/pid]
    top = max([task(p) for p in (proc/'task').iterdir()], key=lambda x:x[-1])
    assert top[-1] > 0 and top[0] != int(pid)
    threads.append(proc/'task'/str(top[0]))
    rec = dict(pid=int(pid), vcpu_tid=top[0], port=port, hz=os.sysconf("SC_CLK_TCK"),
               fields=['tid','run_ns','queue_ns','switches','minor','major','guest_ticks'],
               samples=[], stamp_fields=['start','threads','queues','end'])
    known = set()
    with open('/proc/net/tcp', 'r') as fp:
        while not done.is_set() and not (box/'stop-clock.json').exists():
            try:
                start = time.monotonic_ns()
                if len(rec['samples']) % 24 == 0:
                    known = ids(proc)
                data = [task(p) for p in threads]
                queues = queue_snapshot(fp, port, known)
                rec['samples'].append((start, data, queues, time.monotonic_ns()))
            except (ProcessLookupError, FileNotFoundError):
                break
            done.wait(.003)
    with endpoint.open('x') as f:
        json.dump(rec, f, separators=(',',':'))


def test():
    import socket
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0))
        server.listen(1)
        with socket.create_connection(server.getsockname()) as client:
            conn, remote = server.accept()
            with conn, open('/proc/net/tcp') as fp:
                client.sendall(b'frame')
                port = server.getsockname()[1]
                owned = ids(Path('/proc/self'))
                item, = queue_snapshot(fp, port, owned)
                assert item[0] == remote[1] and item[2] == 5
                assert conn.recv(5) == b'frame'
                assert queue_snapshot(fp, port, owned)[0][2] == 0
                assert not queue_snapshot(fp, port, set())
    assert len(task(Path('/proc')/str(os.getpid()))) == 7
