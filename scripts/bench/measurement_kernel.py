"""Bind a replacement kernel to the original group-specific disk and build settings."""
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_load_evidence(work, group, seal):
    from stage_load_probe import BASE, REVISION, LIFT_REVISION, HANDLER, change, lift_probe, lift_handler

    from stage_load_probe import JAW_REVISION, TRANSPORT, stage_jaw, STREAM_REVISION, stream_probe, FULL_REVISION, full_probe, SPAN_REVISION, span_probe
    from stage_load_probe import ALIGN_REVISION, ALIGN_MODULES, align_module
    from stage_load_probe import OPEN_REVISION, GATE, opening_gate, opening_transport
    from stage_load_probe import VERIFY_REVISION, verify_stream_probe
    from stage_load_probe import RELEASE_REVISION, release_transport
    from stage_load_probe import LIFT_STAGE_REVISION, lift_transport, lift_gate, CARRY_GRASP_REVISION, carry_grasp_probe

    original = read(work / "ce-validation" / BASE / group / "seal.json")
    from stage_load_probe import REPLAN_REVISION, GRASP_ZIP, GRASP_PARENT_SHA, replan_archive
    actual = seal["measurement_revision"]
    revision = CARRY_GRASP_REVISION if actual == REPLAN_REVISION else actual
    assert revision in (REVISION, LIFT_REVISION, JAW_REVISION, STREAM_REVISION, FULL_REVISION, SPAN_REVISION, ALIGN_REVISION, OPEN_REVISION, VERIFY_REVISION, RELEASE_REVISION, LIFT_STAGE_REVISION, CARRY_GRASP_REVISION)
    update = {CARRY_GRASP_REVISION: carry_grasp_probe, LIFT_STAGE_REVISION: verify_stream_probe, RELEASE_REVISION: verify_stream_probe, VERIFY_REVISION: verify_stream_probe, OPEN_REVISION: span_probe, ALIGN_REVISION: span_probe, SPAN_REVISION: span_probe, FULL_REVISION: full_probe, STREAM_REVISION: stream_probe, LIFT_REVISION: lift_probe, JAW_REVISION: lift_probe, REVISION: change}[revision]
    folder = work / "ce-validation" / actual / group
    source = folder / "tool_load.original.py"
    image = folder / "seed.img"
    changes = {
        "tool_load": dict(before=sha(source), after=hashlib.sha256(update(source.read_text()).encode()).hexdigest()),
        "managed_tool_evidence": dict(before=None, after=sha(Path("platform/guest/managed_tool_evidence.py"))),
    }
    if revision in (JAW_REVISION, STREAM_REVISION, FULL_REVISION, SPAN_REVISION, ALIGN_REVISION, OPEN_REVISION, VERIFY_REVISION, RELEASE_REVISION, LIFT_STAGE_REVISION, CARRY_GRASP_REVISION):
        transport = folder / "transport.original.py"
        assert sha(transport) == original["modules"][TRANSPORT]["after"]
        patch = (lift_transport if revision in (LIFT_STAGE_REVISION, CARRY_GRASP_REVISION) else
                 release_transport if revision == RELEASE_REVISION else
                 opening_transport if revision in {OPEN_REVISION, VERIFY_REVISION} else stage_jaw)
        changes[TRANSPORT] = dict(before=sha(transport), after=hashlib.sha256(patch(transport.read_text()).encode()).hexdigest())
    if revision in (LIFT_REVISION, JAW_REVISION, STREAM_REVISION, FULL_REVISION, SPAN_REVISION, ALIGN_REVISION, OPEN_REVISION, VERIFY_REVISION, RELEASE_REVISION, LIFT_STAGE_REVISION, CARRY_GRASP_REVISION):
        handler = folder / "manipulator_motion.original.py"
        assert sha(handler) == original["modules"][HANDLER]["after"]
        changes[HANDLER] = dict(before=sha(handler), after=hashlib.sha256(lift_handler(handler.read_text()).encode()).hexdigest())
    if revision in (OPEN_REVISION, VERIFY_REVISION, RELEASE_REVISION, LIFT_STAGE_REVISION, CARRY_GRASP_REVISION):
        gate = folder / "managed_gate.original.py"
        assert sha(gate) == original["modules"][GATE]["after"]
        gate_patch = lift_gate if revision in (LIFT_STAGE_REVISION, CARRY_GRASP_REVISION) else opening_gate
        changes[GATE] = dict(before=sha(gate), after=hashlib.sha256(gate_patch(gate.read_text()).encode()).hexdigest())
    if revision in (ALIGN_REVISION, OPEN_REVISION, VERIFY_REVISION, RELEASE_REVISION, LIFT_STAGE_REVISION, CARRY_GRASP_REVISION):
        for name in ALIGN_MODULES:
            base = folder / (name+".original.py")
            assert sha(base) == original["modules"][name]["after"]
            updated = align_module(name, base.read_text())
            changes[name] = dict(before=sha(base), after=hashlib.sha256(updated.encode()).hexdigest())
    if group == "joint":
        assert changes["tool_load"]["before"] == original["modules"]["tool_load"]["after"]
    assert sha(Path(original["image"])) == original["top_sha256"]
    assert image.resolve() == Path(seal["image"]) and image.stat().st_ino == seal["image_inode"]
    assert sha(image) == seal["top_sha256"] and Path(seal["chain"][0]["full-backing-filename"]).samefile(original["image"])
    if actual == REPLAN_REVISION:
        old_zip = (folder/GRASP_ZIP).read_bytes()
        changes[GRASP_ZIP] = dict(before=GRASP_PARENT_SHA, after=hashlib.sha256(replan_archive(old_zip)).hexdigest())
    expected = dict(original, measurement_revision=actual, image=str(image.resolve()), image_inode=image.stat().st_ino,
                    top_sha256=seal["top_sha256"], chain=seal["chain"], bytes_allocated=image.stat().st_blocks * 512,
                    modules={**original["modules"], **changes}, measurement_modules={**original["measurement_modules"], **changes},
                    load_probe_parent=original["top_sha256"], load_probe=changes)
    assert seal == expected
    if actual == REPLAN_REVISION:
        parent = read(work/"ce-validation"/CARRY_GRASP_REVISION/group/"seal.json")
        assert parent["verified"] and parent["measurement_revision"] == CARRY_GRASP_REVISION
        assert all(parent[x] == seal[x] for x in ("kernel","original_solver_sha256","group","load_probe_parent"))
        assert set(parent["modules"]) | {GRASP_ZIP} == set(seal["modules"])
        assert all(parent["modules"][n] == seal["modules"][n] for n in parent["modules"])
    if actual == CARRY_GRASP_REVISION:
        previous = read(work/"ce-validation"/LIFT_STAGE_REVISION/group/"seal.json")
        assert previous["verified"] and previous["measurement_revision"] == LIFT_STAGE_REVISION
        assert previous["load_probe_parent"] == seal["load_probe_parent"]
        assert all(previous[x] == seal[x] for x in ("kernel", "original_solver_sha256", "group"))
        assert previous["modules"].keys() == seal["modules"].keys()
        assert {x for x in seal["modules"] if previous["modules"][x] != seal["modules"][x]} == {"tool_load"}
        assert previous["modules"]["tool_load"]["after"] == hashlib.sha256(verify_stream_probe(source.read_text()).encode()).hexdigest()
    return original


def inode_reader_kernel(work, group, seal, baseline):
    if seal["measurement_revision"] == "state-wire-v1":
        from stage_state_wire import verify
        seal = verify(work, group, seal)
    if seal["measurement_revision"] == "be-admission-v1":
        original = read(work / "ce-validation" / "lift-stage-v1" / group / "seal.json")
        ancestor = inode_reader_kernel(work, group, original, baseline)
        build = work / "be-admission-kernel-r1"
        target = build / "starryos.elf"
        receipt = read(build / "kernel.json")
        source = read(build / "source-change.json")
        restored = read(build / "host-restored.json")
        assert restored["swap_removed"] and restored["original_devices"] == restored["current_devices"]
        assert receipt["sha256"] == sha(target) != sha(ancestor)
        assert receipt["control_sha256"] == source["baseline_kernel"] == original["kernel"] == sha(ancestor)
        assert read(build / "settings.json") == read(ancestor.parent / "settings.json")
        assert all(sha(Path(path)) == digest for path, digest in source["after"].items())
        assert seal == dict(original, measurement_revision="be-admission-v1", kernel=receipt["sha256"],
                            admission_control_kernel=original["kernel"])
        return target
    if seal["measurement_revision"]=="pilot-drop-v2":
        from stage_pilot_reports import verify
        seal=verify(work,group,seal)
    if seal["measurement_revision"]=="pilot-drop-v1":
        from stage_pilot_drop import verify
        seal=verify(work,group,seal)
    if seal["measurement_revision"] in ("stop-trace-v1","stop-wal-v1","stop-atomic-v1"):
        import stage_stop_trace
        seal=stage_stop_trace.verify(work,group,seal)
    # Explicitly disallow overlays on another experiment or a different user image.
    build = work / "inode-reader-kernel-r1"
    control = work / "accounting-reclaim-kernel-r1"
    kernel = build / "starryos.elf"
    receipt = read(build / "kernel.json")
    assert receipt["control_sha256"] == baseline == sha(control / "starryos.elf")
    assert receipt["sha256"] == sha(kernel) != baseline
    assert receipt["feature"] == "starry-kernel/embodied" and receipt["smp"] == 1
    assert read(control / "settings.json") == read(build / "settings.json")
    assert read(build / "host-restored.json")["swap_removed"]
    parent = read(work / "ce-validation" / "locate-depth-v1" / group / "seal.json")
    assert parent["group"] == group and parent["kernel"] == baseline and parent["verified"]
    assert parent["measurement_revision"] == "locate-depth-v1" and parent["locate_depth"]
    expected = dict(parent, measurement_revision="inode-reader-v1", kernel=receipt["sha256"],
                    control_kernel=baseline, control_revision="locate-depth-v1")
    if seal["measurement_revision"] in ("load-evidence-v1", "lift-window-v1", "jaw-stage-v1", "load-stream-v1", "load-window-v2", "load-span-v1", "placement-stream-v1", "opening-stage-v1", "verify-stream-v1", "release-stage-v1", "lift-stage-v1", "carry-grasp-v1","carry-replan-v1"):
        seal = _verify_load_evidence(work, group, seal)
    assert seal == expected
    return kernel
