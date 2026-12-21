"""Opt-in invariant TSC guest launch for the joint group. No guest or clock edits."""
from pathlib import Path


def adapt(source, dest, runner, live, root):
    shell = source.read_text()
    rel = str(dest.parent.resolve().relative_to(root.resolve()))
    parent = "/".join([".."] * len(Path(rel).parts))
    original = '$(dirname -- "${BASH_SOURCE[0]}")/..'
    assert shell.count(original) == 1 and shell.count("kvm) cpu_model=host ;;") == 1
    shell = shell.replace(original, original[:-2] + parent)
    shell = shell.replace("kvm) cpu_model=host ;;", "kvm) cpu_model=host,+invtsc ;;")
    wrapper = runner.read_text()
    assert wrapper.count('"scripts/democtl.sh"') == 1
    wrapper = wrapper.replace('"scripts/democtl.sh"', '"' + str(dest.resolve().relative_to(root.resolve())) + '"')
    return shell, wrapper


def launch_identity(receipt):
    if receipt["launch_flags"] != {"-machine": "q35", "-accel": "kvm", "-cpu": "host,+invtsc",
                                    "-smp": "2", "-m": "4G"}:
        raise ValueError("Different CPU or VM resources")
    if not (receipt["kvm_device_open"] and receipt["kvm_vm_open"] and receipt["vcpu_handles"] == ["0", "1"]):
        raise ValueError("Missing KVM proof")


def ratio_bounds(vision, gates):
    """Bound average guest ns per host ns from causal HTTP request/reply brackets."""
    points = []
    for frame in vision + gates:
        if "host_serve_ns" not in frame:
            continue
        before, after = frame["guest_request_ns"], frame["guest_receive_ns"]
        if not 0 < before <= after:
            raise ValueError("Invalid request bracket")
        for stamp in ("host_request_ns", "host_serve_ns"):
            if stamp in frame:
                points.append((frame[stamp], before, after))
    intervals = [(b - a, start2 - end, end2 - start)
                 for a, start, end in points for b, start2, end2 in points
                 if b - a > 1_000_000_000]
    if not intervals:
        raise ValueError("Insufficient clock observations")
    lo = max(l / d for d, l, u in intervals)
    hi = min(u / d for d, l, u in intervals)
    return dict(points=len(points), span_s=max(d for d, _, _ in intervals) / 1e9,
                lower=lo, upper=hi, consistent=lo <= hi)
