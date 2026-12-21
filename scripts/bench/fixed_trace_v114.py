"""Observe one original Exp-B round independently of the Studio JSON reader.

Fork before starting pressure threads. Only read snapshots in the child. The
unmodified TrajectorySampler owns cadence, final capture and metric arithmetic.
No post-stop dwell, interpolation, filtering, or use of a different clock.
"""
from pathlib import Path
import json
import multiprocessing
import os
import time
import common


def _observe(pipe, parent, client):
    parent.close()
    try:
        pipe.send(('ready', os.getpid()))
        kind, scene, robot, output, hz = pipe.recv()
        assert kind == 'start' and hz == 25.0 and not output.exists()
        client.instance_id = scene
        client.robot_id = robot
        sampler = common.TrajectorySampler(client, out_jsonl=output, hz=hz)
        assert sampler.interval == 0.04
        sampler.start()
        pipe.send(('started', sampler.t_start_ns))
        assert pipe.recv() == 'stop'
        stopping = time.monotonic_ns()
        rows = sampler.stop()
        assert not sampler._thread.is_alive() and len(rows) > 1
        assert rows[-1]['t_ns'] >= stopping
        pipe.send(('stopped', stopping, len(rows), rows[-1]['t_ns']))
        kind, options = pipe.recv()
        assert kind == 'metrics'
        metrics = sampler.compute_metrics(**options)
        pipe.send(('metrics', metrics))
    finally:
        pipe.close()


class Observer:
    def __init__(self, client, trial):
        self.client = client
        self.trial = trial
        self.polls = []
        self.info = dict(parent=os.getpid(), hz=25, clock='monotonic_ns')
        self.phase = 'new'

    def _receive(self, expected, seconds=15):
        if not self.pipe.poll(seconds):
            raise TimeoutError('snapshot observer '+expected)
        response = self.pipe.recv()
        assert response[0] == expected
        return response[1:]

    def __enter__(self):
        assert self.phase == 'new' and len(list(Path('/proc/self/task').iterdir())) == 1
        ctx = multiprocessing.get_context('fork')
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=_observe, args=(child, self.pipe, self.client), daemon=True)
        self.process.start()
        child.close()
        try:
            pid, = self._receive('ready')
            assert pid == self.process.pid and pid != os.getpid()
            self.info['observer'] = pid
            self.phase = 'ready'
            self.client.snapshot_observer = self
            original = self.client.get_robot_execution
            self.original = original

            def timed(*args, **kwargs):
                before = time.monotonic_ns()
                cpu = time.thread_time_ns()
                try:
                    return original(*args, **kwargs)
                finally:
                    self.polls.append((before, time.monotonic_ns(), time.thread_time_ns()-cpu))

            self.client.get_robot_execution = timed
            return self
        except BaseException:
            self.close()
            raise

    def bind(self, client, out_jsonl, hz):
        assert self.phase == 'ready' and self.client is client and hz == 25.0
        assert out_jsonl.parent == self.trial/'trajectories' and not out_jsonl.exists()
        self.message = ('start', client.instance_id, client.robot_id, out_jsonl, hz)
        self.phase = 'bound'
        return self

    def start(self):
        assert self.phase == 'bound'
        self.pipe.send(self.message)
        self.info['started_ns'], = self._receive('started')
        self.phase = 'recording'

    def stop(self):
        assert self.phase == 'recording'
        self.info['stop_request_ns'] = time.monotonic_ns()
        self.pipe.send('stop')
        t, count, last = self._receive('stopped')
        self.info.update(stop_ns=t, count=count, last_ns=last)
        self.phase = 'stopped'

    def compute_metrics(self, **options):
        assert self.phase == 'stopped'
        self.pipe.send(('metrics', options))
        metrics, = self._receive('metrics')
        self.phase = 'done'
        return metrics

    def close(self):
        self.pipe.close()
        self.process.join(4)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(4)
        self.info.update(phase=self.phase, child_exit=self.process.exitcode, poll_host_ns=self.polls)
        with (self.trial/'observer-v114.json').open('x') as handle:
            json.dump(self.info, handle)

    def __exit__(self, kind, value, tb):
        self.client.get_robot_execution = self.original
        del self.client.snapshot_observer
        self.close()
        if kind is None:
            assert self.process.exitcode == 0 and self.phase == 'done'
