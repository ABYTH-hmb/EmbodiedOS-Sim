"""Validate request-bound depth at the final posture transition, without replaying a formal box."""
import ast
import datetime
import shutil
from pathlib import Path
from stage_s2_locate_seed import read, sha, persist, build, pending, put
from stage_s2_state_seed import launch

VARIANT="placement-posture-v7"
CONTROL="placement-load-v6"
FAILED="D2-formal-s4-fixed-opt2-feedback-r4"


def posture_source(previous):
    anchor='        elif observed_depth is None and task == "LocateObject" and where == "locate":'
    assert previous.count(anchor)==1
    updated=previous.replace(anchor,'''        elif observed_depth is None and task == "MoveToPosture" and where == "motion":
            # A posture request has no staged jaw payload. Require a real publication
            # after this request, before the same sealed-buffer and kernel age checks.
            if not invocation or reference != invocation + ":command":
                raise FrameRejected("Posture command identity mismatch")
            frame, clock = backend.next_motion_depth(generation, reference)
            if not (clock.get("post_request_motion") and
                    0 < clock["host_request_ns"] <= clock["host_capture_ns"] <= clock["host_serve_ns"]):
                raise FrameRejected("Posture requires a post-request depth frame")
            e.update(posture_depth_request=reference)
''' + anchor,1)
    ast.parse(updated)
    return updated


def stage(w):
    source=w/(CONTROL+"-repair")
    dest=w/(VARIANT+"-repair")
    manifest=read(source/"source-manifest.json")
    for f in (source/"sources").iterdir():
        assert sha(f)==manifest[f.stem]
    content=posture_source((source/"sources/managed_gate.py").read_text())
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(source/"sources",dest/"sources")
        gate=dest/"sources/managed_gate.py"
        gate.write_text(content)
        manifest["managed_gate"]=sha(gate)
        persist(dest/"source-manifest.json",manifest)
        persist(dest/"lineage.json",dict(revision=VARIANT,control=CONTROL,source=FAILED,
              new_sha=manifest["managed_gate"],transport=manifest["managed_clearance_transport"],
              evidence=manifest["managed_tool_evidence"],limit_ns=1500000000))
    # The original guest bytes are checked before replacing any module.
    for key in ("managed_gate","managed_grasp_reobserve","managed_sensor","mujoco"):
        base=source/(key+".py.before")
        for side in ("independent","joint"):
            assert sha(base)==read(source/side/"seal.json")["modules"][key]["before"]
        if not (dest/base.name).exists():
            shutil.copy2(base,dest/base.name)
        assert sha(dest/base.name)==sha(base)
    assert (dest/"sources/managed_gate.py").read_text()==content
    current=read(dest/"source-manifest.json")
    assert [k for k,v in read(source/"source-manifest.json").items() if current[k]!=v]==["managed_gate"]
    for side in ("independent","joint"):
        if not (dest/side).exists():
            build(w,side,VARIANT)
        seal=read(dest/side/"seal.json")
        old=read(source/side/"seal.json")
        assert seal["verified"] and seal["revision"]==VARIANT
        assert all(seal[k]==old[k] for k in ("kernel","original_solver_sha256","donor_sha256","donor_inode","donor_trial"))
        assert seal["modules"].keys()==old["modules"].keys()
        assert [k for k,v in seal["modules"].items() if old["modules"][k]!=v]==["managed_gate"]
        assert seal["modules"]["managed_gate"]["after"]==current["managed_gate"]
    return dest


def register(w,dest):
    fixed=read(w/"s4-fixed-order.json")
    order=read(w/"s4-priority-order.json")
    matrix=read(w/"formal-matrix.json")
    assert order["profile"]==matrix["profile"]=="matched-cohort-v1"
    if (dest/"registered.json").exists():
        rows=read(dest/"registered.json")["runs"]
        if all(row in fixed["runs"] and row in order["runs"] for row in rows):
            assert pending(w)==rows[0]["directory"]
            return
    assert pending(w)==FAILED
    receipt=read(w/"ce-validation/reviews"/(FAILED+"-posture-stop.json"))
    assert receipt["frame"]["hold_confirmed"] and not receipt["actual_command"]
    assert receipt["frame"]["task"]=="MoveToPosture" and receipt["frame"]["age_upper_ns"]>1500000000
    assert not read(w.parent/FAILED/"priority-verdict.json")["passed"]
    original,=[r for r in order["runs"] if r["directory"]==FAILED]
    assert original["formal"] and original["locate_seed"]==CONTROL
    cells=[c for c in matrix["formal_cells"]if c["case"]=="固定四步" and c["load"]=="S4"]
    assert len(cells)==2 and all(c["attempted"]==4 and c["target"]==10 for c in cells)
    assert len([r for c in cells for r in c["trials"] if r["directory"]==FAILED and not r["passed"]])==1
    templates=read(w/(CONTROL+"-repair")/"registered.json")["runs"]
    assert [(r["group"],r["load"])for r in templates]==[(g,l)for g in ("Opt2","Opt1+Opt2")for l in ("idle","S4")]
    now=datetime.datetime.now().astimezone().isoformat()
    rows=[]
    previous=FAILED
    for base in templates:
        side="joint" if base["group"]=="Opt1+Opt2" else "independent"
        name=base["directory"].replace("-a26","-a27")
        seal=dest/side/"seal.json"
        assert name!=base["directory"] and not base["formal"]
        assert not any(p.exists() for p in [w.parent/name,Path("/tmp")/("eos-"+name[3:]),w/(name+".priority.log")])
        req=[[previous+"/exp_a/scene-release.json",k,True]for k in ("guest_released","scene_released")]
        req.extend([[previous+"/priority-verdict.json","passed",previous!=FAILED],
                    [str(seal.relative_to(w.parent)),"verified",True]])
        item=dict(base,attempt=27,directory=name,registered=now,prerequisites=req,
                  software_cohort=VARIANT,locate_seed=VARIANT,seed_image=read(seal)["top_sha256"],
                  qualification_reason="Post-request posture depth after placement. Preserve all original timing limits and failure records.")
        item.pop("retry_of",None)
        if item["load"]=="S4":
            item["baseline"]=previous
            if side=="independent":
                item["retry_of"]=FAILED
        rows.append(item)
        previous=name
    position=order["runs"].index(original)+1
    assert not any((w.parent/r["directory"]).exists()for r in order["runs"][position:])
    assert order["runs"][position]["directory"]=="D2-formal-s4-fixed-opt2-feedback-r5"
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
