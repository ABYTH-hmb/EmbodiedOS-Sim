"""Repeat the original resident D workload in a fresh same-spec Opt1 guest after the main one releases."""
from pathlib import Path
import json,os,subprocess,sys
from run_live import host_idle,qemu_pids

def run():
    base=Path("/tmp/eos-kw-opt1-3-r1")
    g=Path("/tmp/eos-opt1-resident-direct-r2")
    w=Path(__file__).parent
    formal=w.parent/"D2-opt1-formal"
    out=formal/"exp_d_resident_direct-r2"
    prior=formal/"exp_d_resident_direct/result.json"
    if out.exists() or not prior.exists():
        return
    original=json.loads(prior.read_text())["platform"]["s4"]
    if original.get("interference_receipt",{}).get("verified"):
        return
    cfg=json.loads((base/"continue-run.json").read_text())
    assert cfg["expect_embodied"] and cfg["solver_wall_budget_s"]==3 and not list(qemu_pids())
    host_idle()
    g.mkdir(mode=0o700)
    for leaf in ["smp","seed.img","starryos.elf","admin-password"]:
        (g/leaf).symlink_to((base/leaf).resolve(strict=True))
    assert (g/"seed.img").stat().st_ino==cfg["seed_inode"]
    cfg.update(port=13248,stage="D2-opt1-resident-direct-r2-warmup")
    (g/"continue-run.json").write_text(json.dumps(cfg,indent=2))
    target=w.parent/cfg["stage"]/"exp_a"
    def call(*args):
        subprocess.run([sys.executable,"-Bu",*map(str,args)],env=dict(os.environ,EMBODIED_QEMU_ACCEL="kvm"),check=True)
    try:
        call(w/"run_live.py",g,"--preheat-only","--review-seconds","0")
        call(w/"guest_framework.py",g,out,"--resident")
        j=json.loads((out/"result.json").read_text())["platform"]["s4"]
        # Finish timed concurrency before changing controls on this private guest.
        previous=w.parent/"D2-Opt1-real-ablation-probe-r2/result.json"
        repeat=w.parent/"D2-Opt1-real-ablation-probe-r3"
        if previous.is_file() and not repeat.exists():
            prior_cases=json.loads(previous.read_text()).get("cases",{})
            if not all("observed_after" in prior_cases.get(key,{}) for key in ["enabled","CS","CM","CA_candidate"]):
                call(w/"ablation_probe.py",g,repeat)
        if len(j.get("samples",[]))!=90 or not j.get("interference_receipt",{}).get("verified"):
            raise RuntimeError("Fresh repeat did not verify all simultaneous background components; raw results retained")
    finally:
        if (target/"fault-ready.json").exists():
            call(w/"release.py",g,"--fault-only")
        call(w/"formal_report.py")

if __name__=="__main__":
    os.umask(0o077)
    run()
