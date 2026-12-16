"""Build a private QCOW2 layer for the matched clearance reobservation controls."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def profile_load(code):
    # All states still come from individual live requests. Only model descriptors
    # are immutable for the lifetime of this robot and this invocation.
    edits = (
        ('    receipts = trace.info[field] = []',
         '    receipts = trace.info[field] = []\n    descriptors = tuple(sdk.state.capabilities().tools)'),
        ('        response, raw = channel.request("GET", path, None)',
         '        timings = {}\n        response, raw = channel.request("GET", path, None, timings=timings)'),
        ('        receipts.append(dict(request_ns=round(start*1e9), received_ns=round(end*1e9),',
         '        receipts.append(dict(request_ns=round(start*1e9), received_ns=round(end*1e9), **timings,'),
        ('        return state, assess_tool_load(state, sdk.state.capabilities().tools, tool_refs, policy)',
         '        return state, assess_tool_load(state, descriptors, tool_refs, policy)'))
    for before, after in edits:
        if code.count(before) != 1:
            raise ValueError("Unexpected preflight state reader")
        code=code.replace(before,after)
    return code


def build(work, group, revision):
    pair_record = read(work / "matched-storage-state.json")
    match = read(work.parent / pair_record["trial"] / "paired-geometry-storage.json")
    assert match["matched"]
    donor_trial = work.parent / match[group]
    donor = (Path("/tmp") / ("eos-" + donor_trial.name[3:]) / "seed.img").resolve(strict=True)
    history = read(donor_trial / "seed-storage.json")
    assert history["image_inode"] == donor.stat().st_ino and history["raw_equivalent"]
    dest = work / (revision + "-repair") / group
    dest.mkdir()
    base = dest / "seed.img"
    qimg = Path.home() / ".local/opt/qemu-8.2.2/bin/qemu-img"
    debugfs = Path.home() / ".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    root = read(work.parent / "D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    digests = {}
    geometry_revision = "placement-commit" if revision in ("placement-worker", "placement-locate-v1", "placement-route-v2", "placement-state-v3", "placement-lift-v4","placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9") else revision
    modules = ["managed_gate", "managed_grasp_reobserve"]
    if geometry_revision in ("direct-frame","paired-depth","staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
        modules.append("managed_sensor")
    if geometry_revision in ("paired-depth","staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
        modules.append("managed_depth_pair")
    if geometry_revision in ("staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
        modules.extend(["managed_clearance_transport","mujoco"])
    if geometry_revision in ("placement-feedback","placement-pose","placement-commit"):
        modules.append("managed_placement")
    with tempfile.TemporaryDirectory(prefix="stage-", dir=dest) as tmp:
        raw = Path(tmp) / "private.raw"
        subprocess.run([qimg, "convert", "-f", "qcow2", "-O", "raw", donor, raw], check=True)
        def debug(command, write=False):
            args = [str(debugfs)] + (["-w"] if write else []) + ["-R", command, str(raw)]
            return subprocess.run(args, capture_output=True, check=True).stdout
        if geometry_revision in ("split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
            ik_path = root + "/semantic_robot_sdk_r1pro/providers/local_kinematics.py"
            solver_source = debug("cat " + ik_path)
            assert b"_ik_trace_begin" in solver_source and debug("stat /etc/embodied-platform/trace-ik-stop")
        for module in modules:
            source = dest.parent / "sources" / (module + ".py")
            assert sha(source) == read(dest.parent / "source-manifest.json")[module]
            ast.parse(source.read_text())
            package = "/semantic_robot_sdk_r1pro/backends/" if module=="mujoco" else "/r1pro_abilities/"
            target = root + package + source.name
            previous = dest.parent / (source.name + ".before")
            before = None
            if module in ("managed_depth_pair","managed_clearance_transport","managed_placement"):
                assert not debug("stat " + target)
            else:
                assert debug("cat " + target) == previous.read_bytes()
                before = sha(previous)
                debug("rm " + target, True)
            debug("write " + str(source.resolve()) + " " + target, True)
            assert debug("cat " + target) == source.read_bytes()
            cache = root + package + "__pycache__/" + module + ".cpython-313.pyc"
            if debug("stat " + cache):
                debug("rm " + cache, True)
            assert not debug("stat " + cache)
            digests[module] = dict(before=before, after=sha(source))
        if geometry_revision in ("paired-depth","staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
            marker = Path(tmp)/"clearance-pair"
            marker.write_text("native-published\n")
            key = "/etc/embodied-platform/clearance-pair"
            assert not debug("stat " + key)
            debug("write " + str(marker) + " " + key, True)
            assert debug("cat " + key) == marker.read_bytes()
        if revision in ("compact-worker", "placement-worker"):
            helper = dest.parent / "sources" / "configure_worker_result.py"
            assert sha(helper) == read(dest.parent / "source-manifest.json")["configure_worker_result"]
            helper_target = "/etc/embodied-platform/configure_worker_result.py"
            assert not debug("stat " + helper_target)
            debug("write " + str(helper) + " " + helper_target, True)
            assert debug("cat " + helper_target) == helper.read_bytes()
            target = "/opt/embodied-platform/init.sh"
            init_source = debug("cat " + target)
            anchor = b'"$product/bin/semantic" init -c "$cfg"\n'
            hook = b'"$venv/bin/python" -I /etc/embodied-platform/configure_worker_result.py "$cfg"\n'
            assert init_source.count(anchor) == 1 and hook not in init_source
            init = Path(tmp) / "init-compact-worker.sh"
            init.write_bytes(init_source.replace(anchor, anchor + hook))
            debug("rm " + target, True)
            debug("write " + str(init) + " " + target, True)
            debug("set_inode_field " + target + " mode 0100755", True)
            assert debug("cat " + target) == init.read_bytes() and b"0755" in debug("stat " + target)
            digests["startup"] = dict(before=hashlib.sha256(init_source).hexdigest(), after=sha(init))
            digests["worker_result_guidance"] = dict(after=sha(helper))
        if geometry_revision in ("placement-feedback","placement-pose","placement-commit"):
            rel="handlers/manipulator_motion.py"
            target=root+"/r1pro_abilities/"+rel
            base_handler=debug("cat "+target)
            assert len(base_handler)>10000
            local=Path(tmp)/rel
            local.parent.mkdir()
            local.write_bytes(base_handler)
            change=dest.parent/"sources/observed-placement-feedback.patch"
            assert sha(change)==read(dest.parent/"source-manifest.json")[change.stem]
            subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",str(change.resolve())],cwd=tmp,check=True)
            ast.parse(local.read_text())
            debug("rm "+target,True)
            debug("write "+str(local.resolve())+" "+target,True)
            assert debug("cat "+target)==local.read_bytes()
            cache=root+"/r1pro_abilities/handlers/__pycache__/manipulator_motion.cpython-313.pyc"
            if debug("stat "+cache):debug("rm "+cache,True)
            assert not debug("stat "+cache)
            digests[rel]=dict(before=hashlib.sha256(base_handler).hexdigest(),after=sha(local))
        if revision in ("placement-state-v3","placement-lift-v4","placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9"):
            from stage_load_probe import verify_stream_probe, lift_handler
            # Keep the original feedback class of each cohort. Do not add recovery reads.
            place = root + "/r1pro_abilities/"
            previous_load = debug("cat " + place + "tool_load.py")
            assert previous_load
            assert (b"ScheduledFeedbackTrace" in previous_load) == (group == "joint")
            (dest/"tool_load.original.py").write_bytes(previous_load)
            previous_handler = debug("cat " + place + rel)
            assert hashlib.sha256(previous_handler).hexdigest() == digests[rel]["after"]
            (dest/"manipulator_motion.original.py").write_bytes(previous_handler)
            evidence = dest.parent/"sources"/"managed_tool_evidence.py"
            assert sha(evidence) == read(dest.parent/"source-manifest.json")[evidence.stem]
            load_source=verify_stream_probe(previous_load.decode())
            if revision in ("placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9"):
                load_source=profile_load(load_source)
            if revision=="grasp-stream-v9":
                from audit_grasp_stream import instrument
                load_source=instrument(load_source)
            for name, new in (
                ("managed_tool_evidence",evidence.read_bytes()),
                ("tool_load",load_source.encode()),
                (rel,lift_handler(previous_handler.decode()).encode())):
                path = name if name == rel else name + ".py"
                file = dest/Path(path).name
                ast.parse(new)
                file.write_bytes(new)
                old = debug("cat " + place + path)
                assert (not old) == (name == "managed_tool_evidence")
                if old:
                    debug("rm " + place + path, True)
                debug("write " + str(file.resolve()) + " " + place + path, True)
                assert debug("cat " + place + path) == new
                cache = str(Path(place+path).parent/"__pycache__"/(file.stem+".cpython-313.pyc"))
                if debug("stat " + cache):
                    debug("rm " + cache, True)
                assert not debug("stat " + cache)
                digests[name] = dict(before=hashlib.sha256(old).hexdigest() if old else None, after=sha(file))
        if geometry_revision in ("split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
            assert debug("cat " + ik_path) == solver_source
        subprocess.run([qimg, "create", "-q", "-f", "qcow2", "-F", "raw", "-b", raw, base], check=True)
        subprocess.run([qimg, "rebase", "-q", "-f", "qcow2", "-F", "qcow2", "-b", donor, base], check=True)
        subprocess.run([qimg, "compare", "-q", "-f", "qcow2", "-F", "raw", base, raw], check=True)
        chain = json.loads(subprocess.check_output([qimg, "info", "--backing-chain", "--output=json", base]))
        assert [v["format"] for v in chain] == ["qcow2", "qcow2", "raw"]
        assert Path(chain[0]["full-backing-filename"]).samefile(donor)
    seal = dict(revision=revision, verified=True, raw_equivalent=True, format="qcow2", group=group, kernel=match["kernel"],
                donor_trial=donor_trial.name, donor_inode=donor.stat().st_ino, donor_sha256=sha(donor),
                image_inode=base.stat().st_ino, top_sha256=sha(base), image=str(base.resolve()), modules=digests,
                chain=chain, bytes_allocated=base.stat().st_blocks * 512)
    if geometry_revision in ("split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit"):
        seal["original_solver_sha256"] = hashlib.sha256(solver_source).hexdigest()
    with (dest / "seal.json").open("x") as output:
        json.dump(seal, output, indent=2)
    print(group, seal["top_sha256"], seal["bytes_allocated"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=["independent", "joint"])
    parser.add_argument("--revision", choices=["hold-first", "direct-frame", "paired-depth", "staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"], default="hold-first")
    args = parser.parse_args()
    build(Path("build/bench/D2-opt2-integration").resolve(), args.group, args.revision)
