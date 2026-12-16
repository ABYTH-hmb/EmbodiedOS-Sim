"""Sample numeric QEMU TCP_INFO during one qualification. No payloads or network addresses."""
import argparse
import json
import re
import subprocess
import time
from pathlib import Path

KEYS = {"mss", "pmtu", "rto", "rtt", "bytes_sent", "bytes_acked", "bytes_received",
        "bytes_retrans", "unacked", "retrans", "lost", "sacked", "backoff", "notsent", "lastack"}

def start_time(proc):
    return (proc / "stat").read_text().rsplit(")", 1)[1].split()[19]


def observe(pid):
    data = subprocess.run(["ss", "-tinpeHO", "dport = :443"], stdout=subprocess.PIPE, text=True,
                          timeout=3, check=True).stdout
    for line in data.splitlines():
        if "pid=" + str(pid) + "," not in line:
            continue
        fields = {}
        for item in line.split():
            key, _, value = item.partition(":")
            if key in KEYS and re.fullmatch(r"[0-9./]+", value):
                fields[key] = value
        ino = re.search(r"\bino:(\d+)\b", line)
        if ino and fields:
            yield dict(inode=int(ino[1]), state=line.split()[0], **fields)


def sample(trial):
    guest = Path("/tmp") / ("eos-" + trial.name[3:]) / "run"
    pid = int((guest/"pid").read_text())
    proc = Path("/proc") / str(pid)
    if not (proc / "comm").read_text().startswith("qemu-system") or bytes(guest/"console.sock") not in (proc/"cmdline").read_bytes():
        raise ValueError("Not the registered QEMU guest")
    born = start_time(proc)
    review = trial.parent / "D2-opt2-integration/ce-validation/reviews"
    dst = review / (trial.name + "-egress.jsonl")
    with dst.open("x", buffering=1) as output:
        output.write(json.dumps(dict(guest=pid, ticks=born, sample_start_ns=time.time_ns())) + "\n")
        while proc.exists() and not (trial/"exp_a/scene-release.json").exists():
            try:
                if start_time(proc) != born:
                    break
                for row in observe(pid):
                    output.write(json.dumps(dict(observed_ns=time.time_ns(), **row))+"\n")
            except FileNotFoundError:
                if proc.exists():
                    raise
                break
            time.sleep(1)
        output.write(json.dumps(dict(sample_end_ns=time.time_ns()))+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    sample(parser.parse_args().trial)
