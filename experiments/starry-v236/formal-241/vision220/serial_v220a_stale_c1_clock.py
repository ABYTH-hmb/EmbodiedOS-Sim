"""Run a private native-camera clock build, keeping the baseline simulator intact."""
from pathlib import Path
from datetime import datetime
import hashlib, json, os, shutil, socket, statistics, subprocess, sys, time, urllib.request

sys.path[:0]=['scripts/bench','build/bench/D2-hwaccel-verification']
from run_live import host_idle,qemu_pids
from scheduler_receipts import read_receipts
from settling import calculate
repo=Path.cwd();w=Path(__file__).resolve().parent;bench=w.parent
n=int(sys.argv[1]);port=18047;gated='--gate' in sys.argv[2:]
combined='--combined' in sys.argv[2:]
trace_feedback='--feedback' in sys.argv[2:]
cycles='--cycles' in sys.argv[2:]
formal='--formal-live' in sys.argv[2:]
stale_control='--joint-stale-control' in sys.argv[2:]
slot_control='--job-slot-control' in sys.argv[2:]
reobserve_control='--grasp-reobserve' in sys.argv[2:]
dispatch_control=reobserve_control or '--grasp-dispatch-control' in sys.argv[2:]
candidate_control=dispatch_control or '--candidate-source-control' in sys.argv[2:]
model_check = "--verify-robot-model" in sys.argv[2:]
reclaim = "--reclaim-kernel" in sys.argv[2:]
s1_route = "--formal-s1-route" in sys.argv[2:]
chain = "--formal-chain" in sys.argv[2:]
design_single = "--design-single-idle" in sys.argv[2:]
design_chain = "--design-chain-idle" in sys.argv[2:]
design_idle = design_single or design_chain
design_s4_chain = "--s4-design-chain" in sys.argv[2:]
measurement = next((v.split("=",1)[1] for v in sys.argv[2:] if v.startswith("--measure=")), None)
assert __debug__ and measurement=="motion" and not formal and not design_s4_chain and not design_idle
if measurement:
    assert measurement=="motion" or measurement in ("vision", "navigation", "posture", "gripper", "arm", "p2a", "expiry", "carry", "loadedstop", "pilotdrop", "mixed")
if chain or design_idle or design_s4_chain or measurement in ("expiry","carry","pilotdrop"):
    # The matched disk is immutable. Bind approval to the live device for both groups in new chains.
    model_check = True
elif model_check and (not stale_control or formal or not combined or not any(a.startswith("--reuse=") for a in sys.argv[2:])):
    raise ValueError("Resource-scope recovery requires a distinct same-condition joint diagnostic")
workers = "--formal-s1-workers" in sys.argv[2:]
buffer_control = "--held-be-buffer" in sys.argv[2:]
batch_control = "--be-batch-planning" in sys.argv[2:]
cpu_control = "--four-guest-cpu" in sys.argv[2:]
browser_control = "--studio-browser" in sys.argv[2:]
candidates_block_only="--s4-candidates-block" in sys.argv[2:]
capture_block_only="--s4-capture-block" in sys.argv[2:]
locate_block_only="--s4-locate-block" in sys.argv[2:]
state_block_only="--s4-state-block" in sys.argv[2:]
route_block_only="--s4-route-block" in sys.argv[2:] or state_block_only or locate_block_only or capture_block_only or candidates_block_only
full_s4="--s4-full" in sys.argv[2:] or route_block_only
hold_idle="--hold-first-idle" in sys.argv[2:]
natural_s4="--s4-natural" in sys.argv[2:]
if sum((batch_control,buffer_control,cpu_control,browser_control,full_s4))>1: raise ValueError("Select only one background diagnostic")
fixed = "--formal-s2-fixed" in sys.argv[2:] or buffer_control or batch_control or cpu_control or browser_control or full_s4 or hold_idle
matched_job = bool(measurement) or chain or workers or fixed or natural_s4 or design_idle or design_s4_chain
if sum((chain,workers,fixed,natural_s4,design_single,design_chain,design_s4_chain))>1: raise ValueError("Select one experiment")
if matched_job and (not (gated and trace_feedback) or combined != cycles or any((reclaim,formal,s1_route,candidate_control,stale_control,slot_control))):
    raise ValueError("The matched experiment must use the matched, validated seed")
if s1_route and (not (gated and trace_feedback and reclaim) or combined != cycles or formal or stale_control or slot_control or candidate_control or not any(a.startswith("--reuse=") for a in sys.argv[2:])):
    raise ValueError("S1 route needs its matched idle donor and verified kernel")
if reobserve_control and combined and not (reclaim and cycles):
    raise ValueError("Matched joint reobservation requires periodic accounting on the corrected kernel")
if reclaim and not (s1_route or reobserve_control) and (not (cycles and combined and trace_feedback and gated) or formal or stale_control or
                candidate_control or not any(a.startswith("--reuse=") for a in sys.argv[2:])):
    raise ValueError("Reclamation verification needs the matched joint donor in a dedicated trial")
if candidate_control and (formal or (combined and not reobserve_control) or slot_control or stale_control or not (gated and trace_feedback) or not any(a.startswith('--reuse=') for a in sys.argv[2:])):
    raise ValueError('Candidate diagnostic requires a dedicated independent feedback guest and donor')
if slot_control and (formal or stale_control or not (cycles and combined and trace_feedback and gated)):
    raise ValueError('Job-slot diagnostic needs a dedicated joint guest')
if stale_control and (formal or not (cycles and combined and trace_feedback and gated)):
    raise ValueError('Joint stale control requires a dedicated combined periodic guest')
if cycles and not (combined and trace_feedback and gated):raise ValueError('Cycle accounting requires the combined feedback build')
if trace_feedback and not gated:raise ValueError('Feedback diagnostic uses the matched gate configuration')
if combined and not gated:raise ValueError('Combined comparison needs --gate')
prev=bench/'D2-opt2-contention-r1'
def read(p):return json.loads(p.read_text())
def save(p,v):
    with p.open('x') as f:json.dump(v,f,indent=2,ensure_ascii=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def existing_modules_match(image, modules, bench):
    root=read(bench/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    inspector=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    for name,digest in modules.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            return False
        output=subprocess.run([str(inspector),"-R","cat "+root+"/"+name,str(image)],capture_output=True,check=True).stdout
        if not output or hashlib.sha256(output).hexdigest()!=digest:
            return False
    return bool(modules)
def run(name,*args):subprocess.run([sys.executable,'-Bu',str(w/name),*map(str,args)],check=True)
if not measurement and not design_idle and not design_s4_chain and not natural_s4 and not browser_control and not hold_idle and not full_s4 and (w/"s4-priority-order.json").is_file():
    run("run_s4_priority.py")
assert read(prev/'comparison.json')['verified'] and read(prev/'exp_a/scene-release.json')['guest_released']
if gated:
    earlier=read(bench/'D2-opt2-frame-clock-r1/clock-workflow-validation.json')
    assert earlier['clock_verified'] and earlier['physical_pass']
    build=w/'frame-gate-kernel-r1'
    for _ in range(600):
        if (build/'kernel.json').is_file():break
        monitor=Path('/proc')/(build/'supervisor.pid').read_text().strip()/'stat'
        if not monitor.exists() or monitor.read_text().split(') ',1)[1][0]=='Z':raise RuntimeError("Frame-gate build failed before kernel receipt")
        time.sleep(3)
    else:raise RuntimeError("Kernel did not finish")
    assert read(build/'host-restored.json')['swap_removed']
host_idle();assert not list(qemu_pids())
for bind_attempt in range(41):
    try:
        with socket.socket() as test:
            test.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            test.bind(('127.0.0.1',port))
            test.listen(1)
        break
    except OSError as exc:
        import errno
        if exc.errno != errno.EADDRINUSE or bind_attempt == 40:
            raise
        time.sleep(.25)
old=Path('/tmp/eos-opt2-worker-r1')
variant='frame-gate' if gated else 'frame-clock'
if trace_feedback:variant='feedback'
if cycles:variant='cycles'
cohort='opt12' if combined else 'opt2'
trial_name=f'{cohort}-{variant}-r{n}'
if fixed:
    prefix='formal-s2-fixed-'
    if batch_control:prefix='diag-fixed-batch-'
    if buffer_control:prefix='diag-fixed-buffer-'
    if cpu_control:prefix='diag-fixed-cpu-'
    if browser_control:prefix='diag-fixed-browser-'
    if hold_idle:prefix='qual-hold-idle-'
    if full_s4:prefix='qual-s4-fixed-' if '--formal-s4-round' not in sys.argv else 'formal-s4-fixed-'
    if route_block_only:prefix="formal-s4-route-" if "--formal-s4-route" in sys.argv else "qual-s4-route-"
    if candidates_block_only:prefix="formal-s4-candidates-" if "--formal-s4-candidates" in sys.argv else "qual-s4-candidates-"
    if capture_block_only:prefix="formal-s4-capture-" if "--formal-s4-capture" in sys.argv else "qual-s4-capture-"
    if locate_block_only:prefix="formal-s4-locate-" if "--formal-s4-locate" in sys.argv else "qual-s4-locate-"
    if state_block_only:prefix="formal-s4-state-" if "--formal-s4-state" in sys.argv else "qual-s4-state-"
    trial_name=prefix+trial_name
if natural_s4:trial_name=('qual-s4-natural-' if '--qualification-natural' in sys.argv else 'formal-s4-natural-')+trial_name
if design_s4_chain:trial_name=("qual-design-chain-s4-" if "--qualification-chain" in sys.argv else "formal-design-chain-s4-")+trial_name
if design_idle:trial_name=('formal-design-chain-idle-' if design_chain else 'formal-design-single-idle-')+trial_name
if workers:trial_name='formal-s1-workers-'+trial_name
if chain:trial_name='formal-chain-idle-'+trial_name
if s1_route:trial_name='formal-s1-route-'+trial_name
if reclaim and not (slot_control or s1_route or reobserve_control):trial_name='diag-reclaim-'+trial_name
if formal:trial_name='formal-live-idle-'+trial_name
if stale_control:trial_name='diag-stale-'+trial_name
if slot_control:trial_name='diag-accounting-'+trial_name
if candidate_control:trial_name=(('diag-reobserve-fixed-' if reclaim else 'diag-reobserve-') if reobserve_control else ('diag-dispatch-' if dispatch_control else 'diag-candidate-'))+trial_name
attempt=int(next((v.split('=',1)[1] for v in sys.argv[2:] if v.startswith('--attempt=')),'1'))
if attempt<1:raise ValueError('Attempt must be positive')
if attempt>1:trial_name+=f'-a{attempt}'

supplement_formal="--formal-s4-supplement" in sys.argv[2:]
formal_carry="--formal-s4-carry" in sys.argv[2:]
if formal_carry:
    assert measurement=="carry" and not formal and not design_s4_chain and not supplement_formal
    assert gated and trace_feedback and combined==cycles and attempt in (1,2) and 1<=n<=5
    trial_name="formal-design-chain-s4-"+trial_name
elif supplement_formal:
    assert measurement=="arm" and n==1 and attempt==1 and not formal and gated and trace_feedback
    trial_name="formal-s4-supplement-"+trial_name
elif measurement:
    label,=[v.split("=",1)[1] for v in sys.argv[2:] if v.startswith("--motion-label=")]
    load_kind,phase,mode=label.split("-")
    assert load_kind in ("idle","S4") and phase in ("C","Q") and mode in ("user","kernel")
    fresh_formal=phase=="C"
    assert (fresh_formal and 1<=n<=10) or (phase=="Q" and n==39+2*(mode=="kernel")+(load_kind=="S4"))
    trial_name=("formal" if fresh_formal else "qual")+"-vision-stale-"+label+"-"+trial_name
assert measurement=='motion' and combined and cycles and '-opt12-cycles-' in trial_name
trial_name=trial_name.replace('-opt12-cycles-','-v220a-opt12-cycles-')
tag='D2-'+trial_name;guest=Path('/tmp/eos-'+trial_name);out=bench/tag
if design_s4_chain and not tag.startswith("D2-qual-") and (w/"matched-s4-carry-v1.json").exists():
    raise ValueError("Use the registered matched S4 carry runner")
if not measurement and (w/"ce-validation/priority.active").exists():
    from measurement_queue import serve
    serve(w)
if natural_s4 and '--qualification-natural' not in sys.argv:
    from dispatch_s4_design_chain import before_primary
    before_primary(w,tag)
guest.mkdir(mode=0o700);out.mkdir()
launch_history=w/'launch-history.json'
if launch_history.is_file():
    prior_launch=read(launch_history).get(tag)
    if prior_launch:
        save(out/'launch-attempt.json',dict(prior_launch,observed=datetime.now().astimezone().isoformat(),directory=tag))

if stale_control:
    run("verify_seed_disks.py",out/"seed-disk-digests.json")
reuse = next((item.split("=",1)[1] for item in sys.argv[2:] if item.startswith("--reuse=")),None)
if matched_job:
    assert reuse
    donor=Path(reuse).resolve(strict=True)
    match_state=read(w/"matched-storage-state.json")
    assert match_state["phase"]=="verified"
    pair=read(bench/match_state["trial"]/"paired-geometry-storage.json")
    source=bench/pair["joint" if combined else "independent"]
    assert pair["matched"] and donor==Path("/tmp")/("eos-"+source.name[3:])
    previous=read(donor/"continue-run.json")
    assert previous["stage"]==source.name and previous["solver_wall_budget_s"]==3
    assert read(source/"exp_a/scene-release.json")["guest_released"] and read(source/"grasp-reobservation-verification.json")["verified"]
    storage=read(source/"seed-storage.json")
    assert storage["raw_equivalent"] and storage["format"]=="qcow2" and (donor/"seed-format").read_text().strip()=="qcow2"
    assert storage["image_inode"]==(donor/"seed.img").stat().st_ino==previous["seed_inode"]
    assert sha(donor/"starryos.elf")==pair["kernel"]==previous["kernel_sha256"]
    assert combined==("ability-scheduler" in previous["mechanisms"])==("periodic-control-accounting" in previous["mechanisms"])
    versioned = None
    measurement_kernel = None
    if measurement:
        from run_s4_priority import inherited_slot
        assert inherited_slot()
        spec = read(w/"ce-validation"/"jobs"/(tag+".json"))
        assert spec["directory"]==tag and spec["group"]==("Opt1+Opt2" if combined else "Opt2")
        assert spec["protocol"]=="matched-vision-v1" and spec["profile"]=="matched-cohort-v1"
        assert spec["revision"]=="vision-poll-v1" and spec["kind"]=="vision" and spec["formal"]==fresh_formal
        assert spec["group_round"]==n and spec["load"]+"-"+("C" if fresh_formal else "Q")+"-"+mode==label
        assert spec["variant"]==mode and spec["controls"]==[mode] and spec["stale"] and spec["delay_ms"]==2200
        assert spec["group_round"]==n and spec["formal"]
        reg=w/"postcompare/serial-v135/typed220"/(spec["family"]+".json")
        state=read(w/"postcompare/state.json")
        assert state["current_trial"]==tag and state["serial220"]["phase"]=="running"
        assert state["serial220"]["owner"]==inherited_slot()
        assert sha(reg)==state["serial220"]["order_sha"] and read(reg)["runs"][spec["ordinal"]-1]==spec
        original=read(w/"ce-validation/jobs"/(spec["reference_trial"]+".json"))
        assert original["directory"]==spec["reference_trial"] and original["kernel"]==spec["control_kernel"]==pair["kernel"]
        assert all(original[k]==spec[k] for k in original.keys()-{"registered","directory","kernel","source_sha256","clock","vcpu"})
        assert all(sha(Path(k))==v for k,v in spec["source_sha256"].items())
        assert sha(Path(__file__))==spec["clock_sha"] and Path(__file__).resolve()==Path(spec["clock"])
        assert original==read(w/"matched-vision-stale-formal-order.json")["runs" if fresh_formal else "qualification"][spec["index"]-1]
        assert spec["load"] in ("idle","S4") and spec["design"]=="C"
        if formal_carry:
            from run_matched_s4_carry import check
            assert check(w,spec) and spec["pair"]==n and spec.get("attempt",1)==attempt
        if supplement_formal:
            assert spec["formal"] and spec["protocol"]=="matched-s4-supplement-v1" and spec["calls"]==30
            assert spec in read(w/"s4-supplement-order.json")["runs"]
            assert spec["profile"]=="matched-cohort-v1" and spec["revision"]=="nav-v5"
        revision="placement-worker"
        versioned=read(w/"ce-validation"/spec["revision"]/("joint" if combined else "independent")/"seal.json")
        assert versioned["verified"] and versioned["kernel"]==spec["control_kernel"] and versioned["donor_trial"]==source.name
        assert versioned["top_sha256"]==spec["seed_image"] and versioned["original_solver_sha256"]==spec["solver_digest"]
        assert sha(w/"ce-validation"/spec["revision"]/"joint/seal.json")==spec["seed_seal"]
        measurement_kernel=w/"multicore-236/starryos-2.elf"
        assert sha(measurement_kernel)==spec["kernel"]==state["core212a"]["kernel"]
        assert state["core212a"]["phase"]=="complete_reviewed" and spec["revision"] in ("vision-poll-v1","wrist-v1","nav-v5")
        if spec["revision"] in ("inode-reader-v1","load-evidence-v1","lift-window-v1","jaw-stage-v1","load-stream-v1","load-window-v2","load-span-v1","placement-stream-v1","opening-stage-v1","verify-stream-v1","release-stage-v1","lift-stage-v1","carry-grasp-v1","carry-replan-v1","stop-trace-v1","stop-wal-v1","stop-atomic-v1","pilot-drop-v1","pilot-drop-v2","be-admission-v1","state-wire-v1"):
            from measurement_kernel import inode_reader_kernel
            assert measurement in ("carry","loadedstop","pilotdrop","mixed") and spec["formal"]==formal_carry and not spec["test_delay_ms"]
            assert spec["control_kernel"]==pair["kernel"] and spec["control_revision"]=="locate-depth-v1"
            measurement_kernel=inode_reader_kernel(w,"joint" if combined else "independent",versioned,pair["kernel"])
        else:
            assert versioned["kernel"]==pair["kernel"]
        assert versioned["navigation"]==(measurement in ("motion","navigation","posture","gripper","arm","p2a"))
        assert bool(versioned.get("reconcile"))==(measurement in ("expiry","carry","loadedstop","pilotdrop","mixed"))
        assert versioned.get("p2a",False)==(measurement=="p2a")
        assert versioned.get("posture",False)==(measurement=="motion" and spec["kind"]=="vision")
        assert sha(Path(versioned["image"]))==spec["seed_image"]==versioned["top_sha256"]
        storage=dict(versioned,control_kernel=versioned["kernel"],kernel=spec["kernel"],role=spec["family"])
    if full_s4 or hold_idle or natural_s4 or design_idle or design_s4_chain:
        order = "s4-natural-order.json" if natural_s4 else "s4-fixed-order.json"
        if design_s4_chain:order="design-s4-chain-order.json"
        if design_idle:order="design-native-idle-series-order.json"
        if route_block_only:order="s4-route-standalone-order.json"
        spec, = [r for r in read(w/order)["runs"] if r["directory"] == tag]
        if spec.get("interference_probe_sha256"):
            assert sha(repo/"scripts/bench/s4_batch_guest.py")==spec["interference_probe_sha256"]
        revision = "placement-worker" if design_idle or design_s4_chain else spec.get("clearance_repair")
        if revision is not None:
            assert revision in ("hold-first","direct-frame","paired-depth","staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker")
            seed_revision = spec.get("locate_seed",revision)
            if "locate_seed" in spec:
                assert revision=="placement-commit" and seed_revision in ("placement-locate-v1","placement-route-v2","placement-state-v3","placement-lift-v4","placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9")
                if seed_revision in ("placement-route-v2","placement-state-v3","placement-lift-v4","placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9"):
                    assert "audit_route_commit" in spec["audits"]
                assert spec["scenario"]=="S2" and "audit_s2_locate_depth" in spec["audits"]
                assert hold_idle or full_s4
            versioned = read(w/(seed_revision+"-repair")/("joint" if combined else "independent")/"seal.json")
            assert versioned.get("revision","hold-first") == seed_revision
            if "locate_seed" in spec:
                assert spec["seed_image"]==versioned["top_sha256"]
                assert read(w/(seed_revision+"-repair")/"lineage.json")["new_sha"]==versioned["modules"]["managed_gate"]["after"]
                if seed_revision in ("placement-route-v2","placement-state-v3","placement-lift-v4","placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9"):
                    assert read(w/(seed_revision+"-repair")/"lineage.json")["transport"]==versioned["modules"]["managed_clearance_transport"]["after"]
                if seed_revision in ("placement-state-v3","placement-lift-v4","placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9"):
                    assert read(w/(seed_revision+"-repair")/"lineage.json")["evidence"]==versioned["modules"]["managed_tool_evidence"]["after"]
                    assert versioned["modules"]["tool_load"]["before"]!=versioned["modules"]["tool_load"]["after"]
            if seed_revision in ("placement-alignment-v8","grasp-stream-v9"):
                binding=read(w/(seed_revision+"-repair")/"lineage.json")["alignment"]
                assert set(binding)=={"mujoco","managed_placement"}
                assert all(versioned["modules"][k]["after"]==v for k,v in binding.items())
            assert versioned["verified"] and versioned["donor_trial"] == source.name
            assert versioned["kernel"] == pair["kernel"] and versioned["donor_inode"] == (donor/"seed.img").stat().st_ino
            artifact = Path(versioned["image"])
            assert artifact.stat().st_ino == versioned["image_inode"] and sha(artifact) == versioned["top_sha256"]
            if design_s4_chain:
                assert versioned["top_sha256"]==spec["seed_image"] and pair["kernel"]==spec["kernel"]
            if design_idle:
                assert versioned["top_sha256"]==spec["qualified_top_sha256"] and pair["kernel"]==spec["kernel"]
            if "fixed_kernel" in spec:
                from audit_s2_inode import verify_pair
                from run_s4_priority import inherited_slot
                assert inherited_slot() and (hold_idle or full_s4)
                assert spec["control_kernel"] == pair["kernel"] and spec["directory"] == tag
                measurement_kernel = verify_pair(w,spec,versioned)
            storage = versioned
    for name in ["seed.img","starryos.elf","smp","admin-password"]:
        item = Path(versioned["image"]) if name == "seed.img" and versioned else donor/name
        if name=="starryos.elf" and measurement_kernel is not None:
            item=measurement_kernel
        if name=="smp":
            assert item.read_text().strip()=="1"
            with (guest/name).open("x") as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))
    image=guest/"seed.img"
    (guest/"seed-format").write_text("qcow2\n")
    cfg=dict(previous,stage=tag,chain_pair=n,chain_attempt=attempt,seed_inode=image.stat().st_ino)
    if measurement_kernel is not None:
        assert sha(guest/"starryos.elf")==spec["kernel"]
        cfg.update(kernel_path=str(measurement_kernel.resolve()),kernel_sha256=spec["kernel"])
        save(out/"kernel-transition.json",dict(control=pair["kernel"],observed=cfg["kernel_sha256"],
             image_unchanged=versioned["top_sha256"]==spec["seed_image"],revision=spec["revision"]))
    if versioned:
        cfg["clearance_modules"]=versioned["modules"]
        cfg["clearance_revision"]=revision
    save(out/"seed-storage.json",dict(storage,reused_from=source.name,top_sha256=sha(image)))
    save(out/"seed-reuse.json",dict(previous=source.name,inode=image.stat().st_ino,kernel=cfg["kernel_sha256"]))
elif reuse:
    donor = Path(reuse).resolve(strict=True)
    assert donor.parent == Path("/tmp") and donor.name.startswith("eos-"+cohort+"-"+variant+"-r")
    previous = read(donor/"continue-run.json")
    evidence = read(bench/previous["stage"]/"exp_a"/"boot-evidence.json")
    assert previous["physics_port"] == port and previous["solver_wall_budget_s"] == 3
    assert previous["mechanisms"] == evidence["mechanisms"]
    assert combined == ("ability-scheduler" in previous["mechanisms"])
    assert trace_feedback == ("feedback-observer" in previous["mechanisms"])
    assert gated == ("vision-frame-gate" in previous["mechanisms"])
    image = guest/"seed.img"
    compact_seed=reobserve_control and reclaim
    verified_seed=reobserve_control and reclaim and not combined
    if verified_seed:
        completed=read(w/"grasp-reobservation-state.json")
        assert completed["phase"]=="verified" and completed["group"]=="Opt2"
        original=bench/completed["trial"]
        assert original.parent==bench and original.name.startswith("D2-diag-reobserve-opt2-feedback-r")
        assert read(original/"grasp-reobservation-verification.json")["verified"] and read(original/"exp_a/scene-release.json")["guest_released"]
        original_seed=Path("/tmp")/("eos-"+original.name[3:])/"seed.img"
        receipt=read(original/"candidate-image.json")
        assert original_seed.stat().st_ino==receipt["seed_inode"] and receipt["donor_inode"]==(donor/"seed.img").stat().st_ino
        assert not original_seed.is_symlink() and existing_modules_match(original_seed,receipt["modules"],bench)
        run("stage_delta_seed.py",guest,donor,original_seed,original)
    elif compact_seed:
        run("stage_delta_seed.py",guest,donor)
    elif candidate_control:
        subprocess.run(["cp","--reflink=auto","--sparse=always","--",str(donor/"seed.img"),str(image)],check=True)
    else:
        image.symlink_to((donor/"seed.img").resolve(strict=True))
    for name in ("starryos.elf","smp","admin-password"):
        source = donor/name
        if reclaim and name=="starryos.elf":
            source=w/"accounting-reclaim-kernel-r1"/name
        (guest/name).symlink_to(source.resolve(strict=True))
    assert (donor/"seed.img").stat().st_ino == previous["seed_inode"] == evidence["seed_inode"]
    if compact_seed:
        storage=read(out/"seed-storage.json")
        assert storage["raw_equivalent"] and storage["format"]=="qcow2" and storage["image_inode"]==image.stat().st_ino
        (guest/"seed-format").write_text("qcow2\n")
    if candidate_control:
        assert not image.is_symlink() and not image.samefile(donor/"seed.img")
    else:
        assert image.samefile(donor/"seed.img")
    expected=previous["kernel_sha256"]
    assert sha(donor/"starryos.elf")==expected==evidence["kernel_sha256"]
    cfg = dict(previous,stage=tag)
    if compact_seed: cfg["seed_storage"]=dict(format="qcow2",backing_format="raw",snapshot=True,raw_equivalent=True)
    if reclaim:
        fixed=w/"accounting-reclaim-kernel-r1"
        metadata=read(fixed/"kernel.json")
        assert metadata["control_sha256"]==expected and read(fixed/"host-restored.json")["swap_removed"]
        expected=metadata["sha256"]
        cfg.update(kernel_sha256=expected,kernel_path=str((guest/"starryos.elf").resolve()))
    assert sha(guest/"starryos.elf")==expected
    if candidate_control:
        if not compact_seed: run("stage_candidate_variant.py",guest,donor)
        patch_receipt=read(out/"candidate-image.json")
        cfg["seed_inode"]=patch_receipt["seed_inode"]
        cfg["modified"]={**previous["modified"],**patch_receipt["modules"]}
        cfg["mechanisms"]=[*previous["mechanisms"],patch_receipt["feature"]]
        if dispatch_control: cfg["mechanisms"].append("grasp-clearance-dispatch")
        if reobserve_control: cfg["mechanisms"].append("grasp-clearance-reobservation")
    save(out/"seed-reuse.json",dict(previous=previous["stage"],inode=image.stat().st_ino,kernel=cfg["kernel_sha256"]))
else:
    image=guest/'seed.img';subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(old/'seed.img'),str(image)],check=True)
    assert image.stat().st_ino!=(old/'seed.img').stat().st_ino
    cfg=read(old/'continue-run.json')
    for name in ('smp','starryos.elf','admin-password'):
        source=build/'starryos.elf' if gated and name=='starryos.elf' else old/name
        (guest/name).symlink_to(source.resolve(strict=True))
    if gated:
        cfg['kernel_sha256']=sha(guest/'starryos.elf')
        assert cfg['kernel_sha256']==read(build/'kernel.json')['sha256']
        cfg['kernel_path']=str((guest/'starryos.elf').resolve())
    files=guest/'patch-input';files.mkdir()
    dbg=Path.home()/'.local/opt/e2fsprogs-1.47.2/sbin/debugfs'
    def debug(cmd,write=False):
        return subprocess.run([str(dbg)]+(['-w'] if write else [])+['-R',cmd,str(image)],capture_output=True,check=True).stdout
    root=read(bench/'D2-S3-ik-diagnostics-20261209/planned-input.json')['source'].split('/semantic_robot_sdk_r1pro/')[0]
    mods=['r1pro_abilities/handlers/sensor_capture.py','semantic_robot_sdk_r1pro/backends/mujoco.py','semantic_robot_sdk_r1pro/modules/sensors.py']
    if gated:mods.extend(['r1pro_abilities/service.py','r1pro_abilities/handlers/end_effector.py','r1pro_abilities/handlers/object_perception.py'])
    if combined:
        mods.extend('r1pro_abilities/handlers/'+name+'.py' for name in ('navigation','grasp_planning','manipulator_motion'))
    if trace_feedback:
        for extra in ['r1pro_abilities/tool_load.py','r1pro_abilities/handlers/manipulator_motion.py']:
            if extra not in mods:mods.append(extra)
    for name in mods:
        p=files/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(debug('cat '+root+'/'+name));assert p.stat().st_size>0
    patch=repo/'platform/guest/patches/ability/native-camera-clock.opt-in.patch'
    subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(patch)],cwd=files,check=True)
    new='r1pro_abilities/managed_vision.py'
    shutil.copyfile(repo/'platform/guest/managed_vision.py',files/new)
    extras=[new]
    if gated:
        gp=repo/'platform/guest/patches/ability/native-frame-gate.opt-in.patch'
        subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(gp)],cwd=files,check=True)
        gn='r1pro_abilities/managed_gate.py';shutil.copyfile(repo/'platform/guest/managed_gate.py',files/gn);extras.append(gn)
        gatecfg=guest/'vision-gate.json'
        policy={'mode':'kernel'}
        if not combined:policy.update(delay_task='FollowRoute',delay_boundary='motion',delay_ms=2200)
        save(gatecfg,policy)
        debug('write '+str(gatecfg)+' /etc/embodied-platform/vision-gate.json',True)
        assert debug('cat /etc/embodied-platform/vision-gate.json')==gatecfg.read_bytes()
    if combined:
        # Apply the same opt-in patches in the order used by production packaging.
        ability=repo/'platform/guest/patches/ability'
        for option,reverse in [('managed-accel',True),('managed-threads',False),('managed-accel',False)]:
            subprocess.run(['patch','--batch','--fuzz=0','-R' if reverse else '--forward','-p1','-i',
                            str(ability/(option+'.opt-in.patch'))],cwd=files,check=True)
        scheduling='r1pro_abilities/managed_threads.py'
        shutil.copyfile(repo/'platform/guest/managed_threads.py',files/scheduling)
        extras.append(scheduling)
        library=root+'/r1pro_abilities/libembodied_sched.so'
        assert hashlib.sha256(debug('cat '+library)).hexdigest()==cfg['modified']['r1pro_abilities/libembodied_sched.so']
    if trace_feedback:
        if not cycles:
            subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(w/'feedback-loops.patch')],cwd=files,check=True)
        module='r1pro_abilities/feedback_trace.py'
        shutil.copyfile(repo/'scripts/bench/guest_feedback_trace.py',files/module)
        extras.append(module)
    if cycles:
        native='r1pro_abilities/managed_cycles.py'
        shutil.copyfile(repo/'platform/guest/managed_cycles.py',files/native)
        extras.append(native)
        subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',
                        str(repo/'platform/guest/patches/ability/managed-cycles.opt-in.patch')],cwd=files,check=True)
    for name in mods+extras:
        p=files/name; target=root+'/'+name
        if debug('stat '+target):debug('rm '+target,True)
        debug('write '+str(p)+' '+target,True);assert debug('cat '+target)==p.read_bytes()
        cache=root+'/'+str(Path(name).parent)+'/__pycache__/'+p.stem+'.cpython-313.pyc'
        if debug('stat '+cache):debug('rm '+cache,True)
        assert not debug('stat '+cache)
        cfg['modified'][name]=sha(p)
    name='/etc/embodied-platform/config.env';envbytes=debug('cat '+name)
    assert envbytes.count(b'http://10.0.2.2:8036')==1
    cfgbytes=envbytes.replace(b'http://10.0.2.2:8036',f'http://10.0.2.2:{port}'.encode())
    envfile=guest/'private-runtime.env';fd=os.open(envfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(cfgbytes)
    debug('rm '+name,True);debug('write '+str(envfile)+' '+name,True);assert cfgbytes==debug('cat '+name)
    cfg.update(stage=tag,physics_port=port,seed_inode=image.stat().st_ino,mechanisms=[*cfg['mechanisms'],'camera-source-clock']+(['vision-frame-gate'] if gated else []))
    if combined: cfg['mechanisms'].append('ability-scheduler')
    if trace_feedback: cfg['mechanisms'].append('feedback-observer')
    if cycles: cfg['mechanisms'].append('periodic-control-accounting')
if "--review-held-route-retry" in sys.argv[2:]:
    assert chain and attempt>1
    original=bench/tag.rsplit("-a",1)[0]
    evidence=read(original/"box-01/held-navigation-retry-review.json")
    outcome=read(original/"chain-result.json")
    assert outcome["formal"] and not outcome["passed"] and outcome["box_count"]==1 and outcome["group"]==("Opt1+Opt2" if combined else "Opt2")
    assert evidence["workflow"]==outcome["rounds"][0]["workflow"] and evidence["route_retry_review"]["verified"] and not evidence["strict_gate"]
    cfg["review_held_route_retry"]=True
if model_check:cfg['verify_robot_model']=True
save(guest/'continue-run.json',cfg)
install=Path.home()/'.local/share/semantic/runtime-envs/local-native-mujoco/0.4.0-dev.0'
package=install/'lib/python3.13/site-packages/plugin_mujoco'
overlay=guest/'runtime-overlay';overlay.mkdir()
shutil.copytree(package,overlay/'plugin_mujoco',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
hpatch=repo/'platform/guest/patches/runtime/native-camera-clock.patch'
subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(hpatch)],cwd=overlay,check=True)
if gated:
    subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(repo/'platform/guest/patches/runtime/native-motion-receipt.patch')],cwd=overlay,check=True)
if cfg.get("clearance_revision") in ("paired-depth","staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"):
    sealed = w/(cfg["clearance_revision"]+"-repair")
    version = read(sealed/"source-manifest.json")
    files = [("runtime_clearance_pair",".py"),("native-clearance-pair",".patch")]
    if cfg["clearance_revision"] in ("staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"):
        files += [("runtime_clearance_submit",".py"),("native-staged-clearance",".patch")]
    if cfg["clearance_revision"] in ("fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"):
        files.append(("native-post-request-depth",".patch"))
    if cfg["clearance_revision"] in ("split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"):
        files.append(("native-split-observation",".patch"))
    if cfg["clearance_revision"] in ("single-frame-commit", "compact-worker","placement-commit","placement-worker"):
        files.append(("native-staged-single-frame",".patch"))
    receipt = {}
    for name,suffix in files:
        item=sealed/"sources"/(name+suffix)
        receipt[name]=sha(item)
        assert receipt[name]==version[name]
        if suffix==".py":
            shutil.copyfile(item,overlay/"plugin_mujoco"/item.name)
        else:
            subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",str(item)],cwd=overlay,check=True)
    # Match the original receipt format for existing paired-depth controls.
    if cfg["clearance_revision"]=="paired-depth":
        receipt=dict(module=receipt["runtime_clearance_pair"],route=receipt["native-clearance-pair"])
    if measurement in ("expiry","carry","loadedstop","pilotdrop","mixed"):
        overlay_patch=repo/"platform/guest/patches/runtime/reconcile-expiry.opt-in.patch"
        assert sha(overlay_patch)==versioned["runtime_patch_sha"]==spec["runtime_patch_sha"]
        subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",str(overlay_patch)],cwd=overlay,check=True)
        receipt["reconcile_expiry"]=sha(overlay_patch)
    if measurement=="loadedstop" and spec["revision"] in ("stop-trace-v1","stop-wal-v1","stop-atomic-v1"):
        from stage_stop_trace import host_trace
        if spec["revision"]=="stop-atomic-v1":
            from stage_atomic_stop import host as atomic_host
            receipt.update(atomic_host(overlay/"plugin_mujoco/runtime/instance.py",out))
            assert receipt["atomic_builder"]==versioned["atomic_builder"]
        else:
            receipt["stop_trace"]=host_trace(overlay/"plugin_mujoco/runtime/instance.py",out)
    if measurement=="mixed" and spec["revision"]=="state-wire-v1":
        from stage_state_wire import host as state_wire_host
        receipt["load_state_wire"]=state_wire_host(overlay)
        assert receipt["load_state_wire"]["module"]==versioned["wire_host"]
        if spec.get("paired_close"):
            from stage_paired_close import stage as paired_stage, SOURCE
            receipt["paired_close"]=paired_stage(overlay)
            assert receipt["paired_close"]["adapter"]==spec["policy_sources"][str(SOURCE.resolve())]
    if measurement=="mixed" and spec.get("close_rate"):
        import stage_close_rate
        assert spec["paired_close"]
        receipt["close_rate"]=stage_close_rate.stage(overlay)
        assert receipt["close_rate"]["adapter"]==spec["policy_sources"][str(Path(stage_close_rate.__file__).resolve())]
        assert receipt["close_rate"]["original"]==receipt["paired_close"]["physics"]
        if spec.get("baseline") and not spec.get("step_trace") and not spec.get("control_only"):
            assert receipt["close_rate"]==read(out.parent/spec["baseline"]/"runtime-clearance-version.json")["close_rate"]
    if measurement=="mixed" and spec.get("preload_slew"):
        import stage_preload_slew
        assert spec["close_rate"]
        receipt["preload_slew"]=stage_preload_slew.stage(overlay)
        assert receipt["preload_slew"]["adapter"]==spec["policy_sources"][str(Path(stage_preload_slew.__file__).resolve())]
        assert receipt["preload_slew"]["original"]==receipt["close_rate"]["after"]
        if spec.get("baseline") and not spec.get("step_trace") and not spec.get("control_only"):
            assert receipt["preload_slew"]==read(out.parent/spec["baseline"]/"runtime-clearance-version.json")["preload_slew"]
    if measurement=="mixed" and spec.get("arm_reaction"):
        import stage_arm_reaction
        assert spec["preload_slew"]
        receipt["arm_reaction"]=stage_arm_reaction.stage(overlay)
        assert receipt["arm_reaction"]["adapter"]==spec["policy_sources"][str(Path(stage_arm_reaction.__file__).resolve())]
        assert receipt["arm_reaction"]["original"]==receipt["preload_slew"]["after"]
        if spec.get("baseline") and not spec.get("step_trace") and not spec.get("control_only"):
            assert receipt["arm_reaction"]==read(out.parent/spec["baseline"]/"runtime-clearance-version.json")["arm_reaction"]
    if measurement=="mixed" and spec.get("step_trace"):
        from stage_contact_steps import stage as sample_contacts, SOURCE
        assert spec["diagnostic_only"] and not spec["formal"] and spec["paired_close"]
        receipt["step_trace"]=sample_contacts(overlay)
        assert receipt["step_trace"]["hook"]==spec["policy_sources"][str(SOURCE.resolve())]
        assert receipt["step_trace"]["original"]==receipt.get("arm_reaction",receipt.get("preload_slew",receipt.get("close_rate",{}))).get("after",receipt["paired_close"]["physics"])
    if measurement=="carry" and "carry_controller" in spec:
        from carry_reaction import stage as prepare_carry_controller
        receipt["arm_reaction"]=prepare_carry_controller(w,spec,overlay,receipt)
    save(out/"runtime-clearance-version.json",receipt)
assets=Path.home()/'.local/share/semantic/releases/0.1.0-musl.3/assets/mujoco'
# For actual frame GETs expose the already sampled runtime entry point.
api=overlay/'plugin_mujoco/api/app.py'
wire_before=api.read_text()
wire_find='                "X-Semantic-Captured-Mono-Ns": str(frame.captured_mono_ns),'
assert wire_before.count(wire_find)==1
wire_after=wire_before.replace(wire_find,'                "X-Vision-Frame-Begin-Ns": str(entered),'+chr(10)+wire_find)
compile(wire_after,str(api),'exec')
api.write_text(wire_after)
save(out/'wire-probe.json',dict(before=hashlib.sha256(wire_before.encode()).hexdigest(),after=sha(api)))
# Start the regular depth producer during RGB delivery of this same RGBD job.
mod=overlay/'plugin_mujoco/runtime/instance.py'
old=mod.read_text()
i=old.index("    def encoded_sensor_frame(")
j=old.index("        descriptor = next(",i)
k=old.index("        self._frames.ensure(key, descriptor.fps, produce)",j)
k=old.index(chr(10),k)+1
ret="        return self._frames.latest(key, after_sequence=after_sequence, timeout=10.0)"
ix=old.index(ret,k)
assert 'camera.depth' not in old[j:k] and 'after_sequence' not in old[j:k]
helper="    def _start_native_camera(self, robot_id: str, sensor_id: str) -> str:\n"+old[j:k]+"        return key\n\n"
record=repr(str((out/'producer-starts.jsonl').resolve()))
new=old[:i]+helper+old[i:j]+"        key = self._start_native_camera(robot_id, sensor_id)\n"+old[k:ix]+ret.replace("return ","frame = ")+"""
        if sensor_id == "camera.rgb" and after_sequence == 0:
            import time, json
            begin = time.monotonic_ns()
            self._start_native_camera(robot_id, "camera.depth")
            done = time.monotonic_ns()
            event=dict(begin_ns=begin, end_ns=done, sensor=sensor_id, generation=frame.metadata.generation,
                       sequence=frame.metadata.sequence, robot=robot_id, scene=self.record.instance_id)
            with open("""+record+""","a",encoding="utf-8") as file:
                file.write(json.dumps(event)+chr(10))
        return frame"""+old[ix+len(ret):]
compile(new,str(mod),'exec')
mod.write_text(new)
save(out/'producer-patch.json',dict(before=hashlib.sha256(old.encode()).hexdigest(),after=sha(mod)))
# Choose a native publication only at source, before the first depth response.
assert spec.get("bounded_publication") and fresh_formal==spec["formal"]
before_pick=mod.read_text()
mark='        frame = self._frames.latest(key, after_sequence=after_sequence, timeout=10.0)'
assert before_pick.count(mark)==1
extra="""
        if sensor_id == "camera.depth" and after_sequence == 0:
            import time, json
            previous = frame
            selected_at = time.monotonic_ns()
            stored = selected_at - previous.captured_mono_ns
            if stored < 0:
                raise ValueError("invalid depth source time")
            # At most one normal publication. Keep the same overall 10s deadline.
            # The original request clock includes this entire wait.
            budget = min(400_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 else 0
            if budget > 0:
                frame = self._frames.latest(key, after_sequence=previous.metadata.sequence,
                                            timeout=budget/1e9)
                if (frame.metadata.generation != previous.metadata.generation or
                    frame.metadata.sequence < previous.metadata.sequence or
                    frame.captured_mono_ns < previous.captured_mono_ns or
                    ((frame.metadata.sequence == previous.metadata.sequence) !=
                     (frame.captured_mono_ns == previous.captured_mono_ns))):
                    raise ValueError("depth stream changed during bounded wait")
            done = time.monotonic_ns()
            event = dict(scene=self.record.instance_id, robot=robot_id, sensor=sensor_id,
                         generation=frame.metadata.generation, previous=previous.metadata.sequence,
                         selected=frame.metadata.sequence, previous_ns=previous.captured_mono_ns,
                         selected_ns=frame.captured_mono_ns, read_ns=selected_at,
                         returned_ns=done, budget_ns=max(0,budget))
            with open("""+repr(str((out/'depth-publication.jsonl').resolve()))+""","a",encoding="utf-8") as f:
                f.write(json.dumps(event)+chr(10))
"""
modified=before_pick.replace(mark,"        import time\n        _request_start = time.monotonic_ns()\n"+mark+extra)
compile(modified,str(mod),'exec')
mod.write_text(modified)
save(out/'depth-publication-patch.json',dict(before=hashlib.sha256(before_pick.encode()).hexdigest(),after=sha(mod)))
assert spec.get('snapshot_encoding') and fresh_formal==spec['formal']
app_source=api.read_text()
anchor="    app.state.runtime_manager = manager"
assert app_source.count(anchor)==1
app_encoded=app_source.replace(anchor,"    # Only the native SDK opts in. Leave all other responses, including the\n    # browser load, byte-for-byte unchanged. Encode after FastAPI validation.\n    class NativeSnapshotEncoding:\n        def __init__(self, app):\n            self.app = app\n        async def __call__(self, scope, receive, send):\n            headers = dict(scope.get(\"headers\", ()))\n            if not (scope[\"type\"] == \"http\" and scope.get(\"method\") == \"GET\"\n                    and scope[\"path\"].endswith(\"/snapshot\")\n                    and b\"/scene-instances/\" in scope[\"path\"].encode()\n                    and headers.get(b\"x-native-vision\") == b\"1\"\n                    and headers.get(b\"accept-encoding\") == b\"gzip\"):\n                return await self.app(scope, receive, send)\n            start = None\n            async def encoded(message):\n                nonlocal start\n                if (message[\"type\"] == \"http.response.start\" and message[\"status\"] == 200\n                        and b\"content-encoding\" not in dict(message[\"headers\"])):\n                    start = message\n                    return\n                if start is not None:\n                    reply, start = start, None\n                    if message[\"type\"] == \"http.response.body\" and not message.get(\"more_body\"):\n                        import gzip, hashlib\n                        body = message[\"body\"]\n                        packed = gzip.compress(body, compresslevel=3, mtime=0)\n                        if len(packed) < len(body):\n                            items = [(k,v) for k,v in reply[\"headers\"] if k != b\"content-length\"]\n                            items.extend([(b\"content-encoding\", b\"gzip\"),\n                                          (b\"vary\", b\"Accept-Encoding, X-Native-Vision\"),\n                                          (b\"content-length\", str(len(packed)).encode()),\n                                          (b\"x-unpacked-sha256\", hashlib.sha256(body).hexdigest().encode())])\n                            reply = dict(reply, headers=items)\n                            message = dict(message, body=packed)\n                    await send(reply)\n                await send(message)\n            await self.app(scope, receive, encoded)\n    app.add_middleware(NativeSnapshotEncoding)\n"+anchor)
compile(app_encoded,str(api),'exec')
api.write_text(app_encoded)
save(out/'snapshot-encoding.json',dict(before=hashlib.sha256(app_source.encode()).hexdigest(),after=sha(api)))
assert spec['pending_observation'] and fresh_formal==spec['formal']
hub=overlay/'plugin_mujoco/streaming/latest_frame.py'
camera=overlay/'plugin_mujoco/native/backend.py'
def verified_patch(p, pairs):
    initial=p.read_text()
    text=initial
    for oldpiece,newpiece in pairs:
        assert text.count(oldpiece)==1,oldpiece
        text=text.replace(oldpiece,newpiece)
    compile(text,str(p),'exec')
    p.write_text(text)
    return dict(before=hashlib.sha256(initial.encode()).hexdigest(),after=sha(p))
# A thread-local reference is never transferred between streams. A completed
# sample remains identified by the sequence assigned by LatestFrameHub.
hub_patch=verified_patch(hub,[
("class LatestFrameHub:", """_active_native_sample = threading.local()

def mark_render_copy(stamp):
    owner = getattr(_active_native_sample, 'pending', None)
    if owner is not None:
        producer, seq = owner
        with producer.condition:
            producer.pending_native = (seq, stamp)

class LatestFrameHub:"""),
("                frame = producer.source(next_sequence)", """                _active_native_sample.pending = producer, next_sequence
                try:
                    frame = producer.source(next_sequence)
                finally:
                    del _active_native_sample.pending"""),
("    def latest(self, key:", """    def pending_time(self, key, previous):
        with self._lock:
            active = self._producers[key]
        with active.condition:
            if active.error is not None:
                raise active.error
            if active.frame is not previous:
                return active.frame.captured_mono_ns if active.frame is not None else 0
            seq, stamp = getattr(active, "pending_native", (0,0))
            return stamp if seq > previous.metadata.sequence else 0

    def latest(self, key:""")])
cam_patch=verified_patch(camera,[("                capture_clock.append(monotonic_ns())","""                capture_clock.append(monotonic_ns())
                from plugin_mujoco.streaming.latest_frame import mark_render_copy
                mark_render_copy(capture_clock[-1])""")])
update=verified_patch(mod,[("            budget = min(400_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 else 0","""            pending = self._frames.pending_time(key, previous)
            # Only wait on a real, newer physical sample already being encoded.
            # Avoid waiting for a future camera tick. The unchanged request
            # clock includes all encoding, transport and scheduling delays.
            budget = min(100_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 and pending>previous.captured_mono_ns else 0"""),
("returned_ns=done, budget_ns=max(0,budget))","returned_ns=done, budget_ns=max(0,budget), pending_ns=pending)")])
save(out/'render-observation.json',dict(camera=cam_patch,hub=hub_patch,instance=update))
env=dict(os.environ,PYTHONPATH=str(overlay),PLUGIN_MUJOCO_HOST='127.0.0.1',PLUGIN_MUJOCO_PORT=str(port),MUJOCO_GL='egl',MUJOCO_ASSET_ROOT=str(assets),PLUGIN_MUJOCO_PUBLIC_ENDPOINT=f'http://10.0.2.2:{port}',PLUGIN_MUJOCO_AUTHORING_ROOT=str(guest/'authoring'),PLUGIN_MUJOCO_REALTIME='1',PLUGIN_MUJOCO_BACKEND='mujoco')
env.pop('DEEPSEEK_API_KEY',None)
env.pop("EMBODIED_TEST_EXPIRE_ONE_COMMIT",None)
if measurement=="expiry":
    assert not spec["formal"] and spec["test_delay_ms"]==1600 and spec["boxes"]==1
    env["EMBODIED_TEST_EXPIRE_ONE_COMMIT"]="yes"
if gated:env['EMBODIED_MOTION_RECEIPTS']=str(out/'host-command-receipts.jsonl')
imported=subprocess.check_output([str(install/'bin/python'),'-c','import plugin_mujoco.native.backend as x;print(x.__file__)'],env=env,text=True).strip()
assert Path(imported).resolve()==(overlay/'plugin_mujoco/native/backend.py').resolve()
net=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def state():
    with net.open(f'http://127.0.0.1:{port}/api/v1/runtime',timeout=5) as f:return json.load(f)
if measurement=="pilotdrop":
    import atexit, threading
    from pilot_fault_relay import PilotRelay
    assert versioned["pilot_drop"]["relay"]==spec["relay"] and spec["revision"] in ("pilot-drop-v1","pilot-drop-v2")
    relay=PilotRelay(spec["relay"],int(cfg["port"]))
    listener=threading.Thread(target=relay.serve_forever,daemon=True)
    listener.start()
    atexit.register(relay.server_close)
    atexit.register(relay.shutdown)
    save(out/"relay-start.json",dict(guest=guest.name,port=spec["relay"],direct=cfg["port"],
                                   loopback=relay.server_address[0]=="127.0.0.1",
                                   pid=os.getpid(),init=versioned["pilot_drop"]["after"]))
boot_env=dict(os.environ,EMBODIED_QEMU_ACCEL="kvm")
boot_env.pop("EMBODIED_TEST_HTTPS_MSS",None)
if measurement and spec.get("https_mss") is not None:
    assert measurement in ("carry","pilotdrop") and spec["https_mss"]==1200 and spec["formal"]==formal_carry
    source=repo/"scripts/bench/qemu_https_mss.c"
    library=guest/"qemu_https_mss.so"
    assert sha(source)==spec["https_mss_source_sha256"]
    subprocess.run(["gcc","-Wall","-Wextra","-Werror","-O2","-fPIC","-shared",str(source),"-o",str(library),"-ldl"],check=True)
    boot_env["EMBODIED_TEST_HTTPS_MSS"]="1200"
    save(out/"https-mss.json",dict(bytes=1200,source=sha(source),library=sha(library)))
with (out/'physics.log').open('x') as log:
    physics=subprocess.Popen([str(install/'bin/plugin-mujoco')],env=env,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
save(out/'private-runtime.json',dict(pid=physics.pid,port=port,package=str(package),overlay=str(overlay),patch_sha=sha(hpatch),imported=imported,assets=str(assets),seed_inode=image.stat().st_ino,kernel=cfg['kernel_sha256']))
for _ in range(90):
    if physics.poll() is not None:raise RuntimeError("Isolated runtime exited before readiness")
    try:
        if not state()['active_instance_id']:break
    except OSError:pass
    time.sleep(1)
else:raise RuntimeError("Private physics not ready")
with (guest/'boot.log').open('x') as log:
    try:
        subprocess.run([sys.executable,'-Bu',str(bench/'D2-hwaccel-verification/run_live_mc220.py'),str(guest),'--preheat-only','--review-seconds','0'],env=boot_env,stdout=log,stderr=subprocess.STDOUT,check=True)
    except subprocess.CalledProcessError:
        # Release only this child when QEMU never started and no scene was created.
        if (formal_carry and physics.poll() is None and not list(qemu_pids())
                and not any((guest/"run"/f).exists() for f in ("pid","serial.log","console.sock"))
                and not (out/"exp_a/fault-ready.json").exists() and not state()["active_instance_id"]):
            physics.terminate()
            physics.wait(timeout=20)
            save(out/"preboot-release.json",dict(pid=physics.pid,submitted=False,guest_started=False))
        raise
assert cfg['kernel_sha256'] in (guest/'run/efi.sha256').read_text()
if s1_route and attempt>1:
    first=bench/(tag.rsplit("-a",1)[0])
    if (first/"camera-startup-review.json").is_file():
        ready=read(out/"exp_a/fault-ready.json")
        scene_id=ready["scene_id"]
        assert state()["active_instance_id"]==scene_id
        base=f"http://127.0.0.1:{port}/api/v1"
        with net.open(base+"/scene-instances/"+scene_id+"/snapshot",timeout=12) as reply:
            snapshot=json.load(reply)
        robot,=[r["robot_id"] for r in snapshot["robots"]]
        frames=[]
        for sensor in ("camera.rgb","camera.depth"):
            with net.open(base+"/robots/"+robot+"/sensors/"+sensor+"/frames/latest/content",timeout=15) as reply:
                payload=reply.read()
                assert reply.status==200 and reply.headers["X-Semantic-Instance"]==scene_id
                assert int(reply.headers["X-Semantic-Generation"])==snapshot["generation"] and payload
                frames.append(dict(sensor=sensor,bytes=len(payload),sequence=int(reply.headers["X-Semantic-Sequence"])))
        save(out/"native-stream-preheat.json",dict(scene=scene_id,previous=first.name,frames=frames))
if cfg.get("clearance_revision") in ("compact-worker","placement-worker"):
    from scheduler_receipts import read_receipts
    rows=read_receipts(guest,"worker-profile")
    roles={r["role"] for r in rows}
    assert roles and "robot" not in roles and "leader" not in roles and len(rows)==len(roles)
    assert all(len(r["installed_sha256"])==64 and r["original_sha256"]!=r["installed_sha256"] for r in rows)
    save(out/"native-worker-profile-receipts.json",dict(verified=True,profiles=rows))
run('capture_smoke.py',guest);run('verify_sensor_receipts.py',guest)
proof=read(out/'verified-camera-artifacts.json')
records=read_receipts(guest,'vision');r=[x for x in records if x['invocation']==read(out/'capture-result.json')['capture']['debug']['invocation_id']]
def valid(e):
    return (0<e['host_capture_ns']<=e['host_serve_ns'] and
            0<e['capture_earliest_ns']<=e['capture_latest_ns']<=e['guest_receive_ns'] and
            e['capture_latest_ns']-e['capture_earliest_ns']==e['guest_receive_ns']-e['guest_request_ns'])
assert len(r)==2 and all(valid(x) and x['scene']==proof['scene'] and x['sha256']==proof['published_sha256'][Path(x['artifact']).name] for x in r)
save(out/'clock-smoke.json',r)
if s1_route:
    run('prepare_formal_live.py',guest,'--s1-route')
elif matched_job or reobserve_control or formal or (reclaim and not slot_control):
    run('mc220_stale_c1_prepare.py',guest)
if measurement in ("expiry","carry"):
    subprocess.run([sys.executable,"-Bu","scripts/bench/native_s4_design_chain.py",str(w),str(guest)],check=True)
elif measurement=="mixed":
    assert spec["revision"] in ("be-admission-v1","state-wire-v1")
    if spec.get("control_only"):
        assert spec["load"]=="idle" and not spec["strict_s4_requested"]
        run("formal_s2_fixed.py",guest,"--mixed-idle-control")
    else:
        assert spec["load"]=="S4" and spec["strict_s4_requested"]
        run("formal_s2_fixed.py",guest,"--s4-full")
elif measurement=="pilotdrop":
    import native_measurement
    if not native_measurement.main(w,guest,measurement,relay=relay):
        raise SystemExit(1)
elif measurement:
    subprocess.run([sys.executable,"-Bu",str(w/"mc220_stale_c1_measure.py"),str(w),str(guest),measurement],check=True)
elif s1_route:
    run('formal_s1_route.py',guest)
elif design_s4_chain:
    subprocess.run([sys.executable,"-Bu","scripts/bench/native_s4_design_chain.py",str(w),str(guest)],check=True)
elif design_idle:
    subprocess.run([sys.executable,"-Bu","scripts/bench/formal_design_s3_idle.py",str(w),str(guest)],check=True)
elif natural_s4:
    subprocess.run([sys.executable,"-Bu","scripts/bench/native_s4_live.py",str(guest)],check=True)
elif route_block_only:
    subprocess.run([sys.executable,'-Bu','scripts/bench/native_s4_route_block.py',str(guest)],check=True)
elif fixed:
    run('formal_s2_fixed.py',guest,*[arg for arg in sys.argv[2:] if arg in ('--hold-first-idle','--be-batch-planning','--held-be-buffer','--four-guest-cpu','--studio-browser','--s4-full')])
elif workers:
    run('formal_s1_workers.py',guest)
elif chain:
    run('formal_chain.py',guest)
elif reobserve_control:
    run('finish_camera_trial.py',guest,'normal-only')
elif dispatch_control:
    run('test_grasp_dispatch.py',guest)
elif candidate_control:
    run('test_candidate_source.py',guest)
elif slot_control:
    run('stress_feedback_slots.py',guest)
elif stale_control:
    run('arm_joint_stale.py',guest)
    run('finish_camera_trial.py',guest,'stale-motion')
else:
    run('finish_camera_trial.py',guest,*(['normal-only'] if (combined or formal) else []))
# The runner owns the private simulator subprocess. Await its exit before releasing
# the scene lock to the next experiment, which needs to bind the same loopback port.
if matched_job or s1_route or dispatch_control:
    physics.wait(timeout=20)
