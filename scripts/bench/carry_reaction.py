"""Seal and recheck the non-instrumented S4 controller for both native carry variants."""
import hashlib
import json
from pathlib import Path

import stage_arm_reaction as feedback

PROFILE = "carry-reaction-v1"
REVISION = "carry-replan-v1"
PROHIBITED = ("paired_close", "close_rate", "preload_slew", "step_trace", "diagnostic_only")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(work, job):
    if not __debug__:
        raise RuntimeError("Safety and evidence checks require assertions")
    ce = work / "ce-validation"
    folder = ce / "reviews" / (PROFILE + "-candidate")
    file = folder / "controller.json"
    cfg = read(file)
    assert job["carry_controller"] == cfg["profile"] == PROFILE
    assert job["controller_evidence"] == sha(file)
    assert job["kind"] == "carry" and job["revision"] == REVISION
    assert not any(x in job for x in PROHIBITED)
    assert job["load"] == "S4" and job["input_condition"] == "design-verbatim"
    assert job["test_delay_ms"] == 0 and job["boxes"] == 2 and job["controls"] == ["consecutive"]
    assert job["resources"] == dict(vcpu=1, mib=4096, acceleration="kvm", solver_wall_s=3)
    assert job["prompt_sha256"] == hashlib.sha256(read(work / "s3-prompt-provenance.json")["design"].encode()).hexdigest()
    variant = {"Opt2": "independent", "Opt1+Opt2": "joint"}[job["group"]]
    seal = read(ce / REVISION / variant / "seal.json")
    assert job["seed_image"] == cfg["images"][variant] == seal["top_sha256"]
    assert seal["kernel"] == job["kernel"] and seal["original_solver_sha256"] == cfg["solver"]
    assert seal["modules"]["grasp-object-0.4.23.zip"]["after"] == cfg["skill"]
    assert cfg["controller"]["adapter"] == sha(Path(feedback.__file__))
    assert cfg["controller"]["scope"] == "constant_reference_upper_body_loaded"
    assert cfg["controller"]["stationary_torso_fraction"] == .95
    assert cfg["controller"]["time_constant"] == "one_tool_sample_period"
    assert cfg["source"] == sha(Path(__file__))
    assert cfg["base"] == read(work.parent / cfg["reference"] / "runtime-clearance-version.json")
    assert cfg["controller"] == read(work.parent / cfg["observed"] / "runtime-clearance-version.json")["arm_reaction"]
    assert not any(k in cfg["base"] for k in PROHIBITED + ("arm_reaction",))
    for name, digest in cfg["proof"].items():
        f = (work.parent / name).resolve(strict=True)
        assert work.parent.resolve() in f.parents and sha(f) == digest
    return cfg


def stage(work, job, overlay, original):
    cfg = validate(work, job)
    assert original == cfg["base"]
    path = overlay / "plugin_mujoco/native/backend.py"
    assert path.resolve().parent.parent.parent == overlay.resolve()
    assert sha(path) == cfg["controller"]["original"]
    assert not path.with_name("exp_d_step_trace.py").exists()
    actual = feedback.stage(overlay)
    assert actual == cfg["controller"] and sha(path) == actual["after"]
    return actual


def verify(work, root, job):
    cfg = validate(work, job)
    assert root.name == job["directory"]
    receipt = read(root / "runtime-clearance-version.json")
    assert receipt == dict(cfg["base"], arm_reaction=cfg["controller"])
    assert not list(root.glob("contact-trace-*"))
    assert read(root / "kernel-transition.json")["observed"] == job["kernel"]
    assert read(root / "seed-storage.json")["top_sha256"] == job["seed_image"]
    start = read(root / "formal-start.json")
    assert start["model"] == "deepseek-flash" and start["strict_s4_requested"]
    assert all(start[k] == job[k] for k in ("formal", "kernel", "resources", "input_condition", "prompt_sha256", "load"))
    joint = job["group"] == "Opt1+Opt2"
    assert ("ability-scheduler" in start["mechanisms"]) == ("periodic-control-accounting" in start["mechanisms"]) == joint
    assert {"sensor-buffer-import", "worker-accel", "vision-frame-gate"}.issubset(start["mechanisms"])
    runtime = read(root / "private-runtime.json")
    overlay = Path(runtime["overlay"])
    assert overlay == Path("/tmp") / ("eos-" + root.name[3:]) / "runtime-overlay"
    if overlay.exists():
        assert sha(overlay / "plugin_mujoco/native/backend.py") == cfg["controller"]["after"]
        assert not (overlay / "plugin_mujoco/native/exp_d_step_trace.py").exists()
    return dict(controller=PROFILE, controller_sha256=cfg["controller"]["after"], job=job["directory"],
                evidence=job["controller_evidence"], no_step_trace=True, runtime=sha(root / "runtime-clearance-version.json"))
