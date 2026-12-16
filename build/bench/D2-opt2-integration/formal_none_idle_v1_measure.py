"""Run one owned qualification and save the measurements before releasing its guest."""
from contextlib import ExitStack
import sys
from pathlib import Path
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from pathlib import Path
import json
import os
import secrets
import socket
import sys
import threading
import time
import traceback
from math import dist

from common import SemanticClient, TrajectorySampler
from exp_a_latency import default_ability_cases
from native_s4_locate_observation import locate_metrics
from release_native_trial import release_native_trial
from s4_buffer_host import BufferPressure, CpuContention


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2,ensure_ascii=False)


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main(work,guest,kind,*,relay=None):
    sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
    cfg=read(guest/"continue-run.json")
    trial=work.parent/cfg["stage"]
    spec=read(work/"ce-validation/jobs"/(trial.name+".json"))
    verdict=dict(spec,passed=False)
    try:
        start=read(trial/"formal-start.json")
        assert start["formal"] and spec["formal"] and spec["group_round"] in range(1,11)
        assert start["kernel"]==spec["kernel"]
        assert start["resources"]==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration="kvm")
        assert read(trial/"seed-storage.json")["top_sha256"]==spec["seed_image"]
        assert ("periodic-control-accounting" in cfg["mechanisms"])==(spec["group"]=="Opt1+Opt2")
        cls=SemanticClient
        if spec.get("studio_session"):
            from native_studio_session import ExecutionSessionClient
            assert kind=="loadedstop" and spec["revision"]=="stop-atomic-v1"
            cls=ExecutionSessionClient
        client=cls("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                              "admin",(guest/"admin-password").read_text().strip(),target="starry",timeout=40)
        client.login()
        client.instance_id=start["scene"]
        assert kind=="motion" and spec["protocol"]=="matched-vision-v1"
        from formal_none_idle_v1 import measure
        verdict.update(measure(client,guest,trial,spec))
    except Exception as error:
        verdict.update(error=type(error).__name__,
                       frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(error.__traceback__)])
    finally:
        save(trial/"measurement.json",verdict)
        if not (trial/"exp_a/scene-release.json").is_file():
            release_native_trial(work,guest,trial)
    return verdict["passed"]


if __name__=="__main__":
    w,g,k=sys.argv[1:]
    raise SystemExit(0 if main(Path(w).resolve(),Path(g).resolve(),k) else 1)
