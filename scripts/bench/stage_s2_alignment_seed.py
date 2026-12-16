"""Qualify two fresh alignment observations over one HTTP connection in fixed S2 only."""
import ast
import datetime
import shutil
from pathlib import Path
from stage_s2_locate_seed import read, sha, persist, build, pending, put
from stage_s2_state_seed import launch

VARIANT = "placement-alignment-v8"
CONTROL = "placement-posture-v7"
FAILED = "D2-formal-s4-fixed-opt12-cycles-r5"


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Unexpected S2 control source")
    code = source.replace(before, after, 1)
    ast.parse(code)
    return code


def sdk_source(code):
    # Scope pooling to one alignment invocation. Unrelated state, holds and commands
    # must retain their normal transport even while authorization is in progress.
    anchor = '        self._scene_instance_id = scene_instance_id'
    code = replace_once(code, anchor, anchor + """
        from contextvars import ContextVar
        self._alignment_reads = ContextVar("alignment_reads", default=None)""")
    anchor = '        data = None if body is None else json.dumps(body).encode("utf-8")'
    return replace_once(code, anchor, """        reads = self._alignment_reads.get()
        if reads is not None and method == "GET" and body is None:
            channel, proof = reads
            depth = self._robot_path("sensors", "camera.depth", "frames", "latest", "content")
            query = urllib.parse.urlencode({"motion_generation": channel.generation,
                                            "motion_command": channel.command})
            instance = urllib.parse.quote(self._scene_instance_id, safe="")
            snapshot = f"/api/v1/scene-instances/{instance}/snapshot"
            if path == depth + "?" + query or path == snapshot:
                from time import monotonic_ns
                kind = "depth" if path != snapshot else "snapshot"
                stamp = {"kind": kind, "start_ns": monotonic_ns()}
                before = channel.connection.sock
                proof.append(stamp)
                result = channel.request(method, path, None, timings=stamp)
                stamp["reused"] = before is not None and before is channel.connection.sock
                stamp["bytes"] = len(result[1])
                return result
""" + anchor)


def placement_source(code):
    # Keep the SDK validation, both kernel checks and all hold paths intact.
    anchor = '    gate = authorize(backend,scene.generation,"placement-alignment",invocation+":alignment")'
    code = replace_once(code, anchor, """    from .managed_clearance_transport import ClearanceTransport
    channel = ClearanceTransport(backend, scene.generation, invocation+":alignment", None)
    proof = []
    token = backend._alignment_reads.set((channel, proof))
    try:
        gate = authorize(backend,scene.generation,"placement-alignment",invocation+":alignment")
    except BaseException:
        backend._alignment_reads.reset(token)
        channel.connection.close()
        raise""")
    anchor = '        current = sdk.state.scene_snapshot()'
    return replace_once(code, anchor, """        try:
            current = sdk.state.scene_snapshot()
        finally:
            backend._alignment_reads.reset(token)
            channel.connection.close()
            gate["alignment_http"] = proof""")


def stage(w):
    source, dest = [w/(v+"-repair") for v in (CONTROL, VARIANT)]
    manifest = read(source/"source-manifest.json")
    assert all(sha(f) == manifest[f.stem] for f in (source/"sources").iterdir())
    changes = {"managed_placement": placement_source, "mujoco": sdk_source}
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(source/"sources",dest/"sources")
        for key, transform in changes.items():
            f = dest/"sources"/(key+".py")
            f.write_text(transform(f.read_text()))
            manifest[key] = sha(f)
        persist(dest/"source-manifest.json", manifest)
        persist(dest/"lineage.json",dict(revision=VARIANT, control=CONTROL, source=FAILED,
            new_sha=manifest["managed_gate"], transport=manifest["managed_clearance_transport"],
            evidence=manifest["managed_tool_evidence"], limit_ns=1500000000,
            alignment={k:manifest[k] for k in changes}))
    for key in ("managed_gate","managed_grasp_reobserve","managed_sensor","mujoco"):
        base=source/(key+".py.before")
        for side in ("independent","joint"):
            assert sha(base)==read(source/side/"seal.json")["modules"][key]["before"]
        if not (dest/base.name).exists():
            shutil.copy2(base,dest/base.name)
        assert sha(dest/base.name)==sha(base)
    for key, transform in changes.items():
        rel = "sources/"+key+".py"
        assert (dest/rel).read_text()==transform((source/rel).read_text())
    current=read(dest/"source-manifest.json")
    assert {k for k,v in read(source/"source-manifest.json").items() if current[k]!=v}==set(changes)
    for side in ("independent","joint"):
        if not (dest/side).exists():
            build(w,side,VARIANT)
        seal=read(dest/side/"seal.json")
        old=read(source/side/"seal.json")
        assert seal["verified"] and seal["revision"]==VARIANT
        assert all(seal[k]==old[k] for k in ("kernel","original_solver_sha256","donor_sha256","donor_inode","donor_trial"))
        assert seal["modules"].keys()==old["modules"].keys()
        assert {k for k,v in seal["modules"].items() if old["modules"][k]!=v}==set(changes)
        assert all(seal["modules"][k]["after"]==current[k] for k in changes)
    return dest


def register(w,dest):
    fixed = read(w/"s4-fixed-order.json")
    order = read(w/"s4-priority-order.json")
    matrix = read(w/"formal-matrix.json")
    assert order["profile"] == matrix["profile"] == "matched-cohort-v1"
    assert pending(w) == FAILED
    receipt = read(w/"ce-validation/reviews"/(FAILED+"-alignment-stop.json"))
    event = receipt["frame"]
    assert event["hold_confirmed"] and not receipt["actual_descent_command"]
    assert event["allowed"] and not event["alignment_final_allowed"] and receipt["segments"]["final_upper_ms"] > 1500
    assert not read(w.parent/FAILED/"priority-verdict.json")["passed"]
    original, = [r for r in order["runs"] if r["directory"]==FAILED]
    assert original["formal"] and original["locate_seed"]==CONTROL
    cells = [c for c in matrix["formal_cells"] if c["case"]=="固定四步" and c["load"]=="S4"]
    assert len(cells)==2 and all(c["attempted"]==5 and c["target"]==10 for c in cells)
    assert len([r for c in cells for r in c["trials"] if r["directory"]==FAILED and not r["passed"]])==1
    templates = read(w/(CONTROL+"-repair")/"registered.json")["runs"]
    assert [(r["group"],r["load"])for r in templates]==[(g,l)for g in ("Opt2","Opt1+Opt2")for l in ("idle","S4")]
    rows = []
    previous = FAILED
    for base in templates:
        side = "joint" if base["group"]=="Opt1+Opt2" else "independent"
        name = base["directory"].replace("-a27","-a28")
        seal = dest/side/"seal.json"
        assert name!=base["directory"] and not base["formal"]
        assert not any(p.exists() for p in [w.parent/name,Path("/tmp")/("eos-"+name[3:]),w/(name+".priority.log")])
        req = [[previous+"/exp_a/scene-release.json",k,True]for k in ("guest_released","scene_released")]
        req.extend([[previous+"/priority-verdict.json","passed",previous!=FAILED],
                    [str(seal.relative_to(w.parent)),"verified",True]])
        item = dict(base,attempt=28,directory=name,registered=datetime.datetime.now().astimezone().isoformat(),
                    prerequisites=req,software_cohort=VARIANT,locate_seed=VARIANT,seed_image=read(seal)["top_sha256"],
                    qualification_reason="One connection for two fresh placement reads. Preserve every depth and hold check.")
        item.pop("retry_of",None)
        if item["load"]=="S4":
            item["baseline"]=previous
            if side=="joint":
                item["retry_of"]=FAILED
        rows.append(item)
        previous=name
    position=order["runs"].index(original)+1
    assert not any((w.parent/r["directory"]).exists()for r in order["runs"][position:])
    following=order["runs"][position]
    assert following["directory"]=="D2-formal-s4-fixed-opt12-cycles-r6"
    # The v7 failure must continue to block formal r6 until a reviewed transition.
    assert [FAILED+"/priority-verdict.json","passed",True] in following["prerequisites"]
    for name in ("s4-fixed-order.json","s4-priority-order.json"):
        persist(dest/(name+".before"),read(w/name))
    persist(dest/"registered.json",dict(runs=rows,retained_failure=FAILED))
    fixed["runs"].extend(rows)
    order["runs"][position:position]=rows
    try:
        for name,value in [("s4-fixed-order.json",fixed),("s4-priority-order.json",order)]:
            put(w/name,value)
            assert read(w/name)==value
        assert pending(w)==rows[0]["directory"]
    except BaseException:
        for name in ("s4-fixed-order.json","s4-priority-order.json"):
            put(w/name,read(dest/(name+".before")))
        raise


if __name__=="__main__":
    launch(Path("build/bench/D2-opt2-integration").resolve(),stage,register)
