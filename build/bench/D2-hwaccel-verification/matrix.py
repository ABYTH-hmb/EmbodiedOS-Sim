"""Serial matrix on the shared simulator. Each platform has explicit ownership and each round an immutable directory."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from advance import call, owned_boot, live, suite, work, wait_path
os.umask(0o077)
bench=Path("build/bench")
from advance import cred
def phase(s):
    now=datetime.datetime.now().astimezone().isoformat()
    with (work/"matrix-events.jsonl").open("a") as f:f.write(json.dumps(dict(time=now,phase=s))+"\n")
    print(now,s,flush=True)
def run_log(label,*cmd,env=None):
    phase(label)
    with (work/(label+".log")).open("x",buffering=1) as f:
        p=subprocess.Popen([sys.executable,"-Bu",*map(str,cmd)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace")
        for line in p.stdout:
            f.write(line.replace(cred.read_text().strip(),"[REDACTED]") if env and "DEEPSEEK_API_KEY" in env else line)
        if p.wait():raise RuntimeError(f"{label} failed; see log")
def wait_original():
    while True:
        busy=False
        for proc in Path("/proc").glob("[0-9]*"):
            try:busy |= b"build/bench/D2-hwaccel-verification/advance.py" in (proc/"cmdline").read_bytes().split(b"\0")
            except FileNotFoundError:pass
        if not busy:return
        time.sleep(5)
if __name__=="__main__":
    section=sys.argv[1]
    if section=="old":
        wait_original()
        old=Path("/tmp/eos-kw-opt1-24-r1")
        if not (bench/"D2-opt1-KVM-waypoint24-r1/exp_a/scene-release.json").exists():
            stop_file=bench/"D2-opt1-stop-10/result.json"
            remaining=10-len(json.loads(stop_file.read_text())["rounds"]) if stop_file.exists() else 10
            resumed=bench/"D2-opt1-stop-10-resume/result.json"
            if resumed.exists():remaining-=len(json.loads(resumed.read_text())["rounds"])
            if remaining>0:
                tag="Opt1-stop10-resume" if stop_file.exists() else "Opt1-stop10"
                dest=bench/("D2-opt1-stop-10-resume" if stop_file.exists() else "D2-opt1-stop-10")
                run_log(tag,work/"stop_trials.py",dest,"--guest",old,"--rounds",str(remaining))
            run_log("Opt1-release2" if (work/"Opt1-release.log").exists() else "Opt1-release",work/"release.py",old)
    if section=="fair":
        if not (bench/"D2-Board-linux-boot-probe/result.json").is_file():
            run_log("Board-boot-probe",work/"board_probe.py")
        guest=Path("/tmp/eos-kw-fair-3-r3")
        phase("Fair-3s-S3")
        proc,record=owned_boot(guest)
        if record["status"]!="completed":raise RuntimeError(f"Inspect Fair workflow: {record}")
        run_log("Fair-S1-probe",work/"s1_supplement.py",bench/"D2-fair-S1-extra-probe","--guest",guest,"--iters","1","--load","idle")
        run_log("Fair-suite",work/"suite.py","--guest",guest,"--tag","D2-fair-KVM-waypoint3-suite-r1")
        run_log("Fair-direct30",work/"guest_framework.py",guest,bench/"D2-fair-KVM-direct-30","--iters","30")
        run_log("Fair-stop10",work/"stop_trials.py",bench/"D2-fair-stop-10","--guest",guest)
        phase("Fair-design-S3")
        live(guest,"D2-fair-KVM-design-short",5)
        run_log("Fair-release",work/"release.py",guest)
        proc.wait(timeout=35)
    if section=="linux":
        base=Path("/tmp/eos-linux014-qualified/install")
        try:
            run_log("Board-stock-live",work/"board_stock.py","1")
        except (RuntimeError,subprocess.SubprocessError):
            phase("Board-stock-attempt-needs-review")
        # The native baseline has its own runtime and is independent of the Board test.
        run_log("Linux-start",work/"stock_control.py","start")
        sys.path.insert(0,"scripts/bench");import common
        try:
            run_log("Linux-live","scripts/bench/exp_a_latency.py","--target","linux","--stage-tag","L0-KVM-comparison-S3","--studio-url","http://127.0.0.1:19300","--runtime-url","http://127.0.0.1:19336","--password-file",base/"admin-password","--mode","live-ai","--save-s3-trajectory","--ready-timeout","600",env=dict(os.environ,DEEPSEEK_API_KEY=cred.read_text().strip()))
            try:
                run_log("Linux-S4-probe",work/"with_load.py","--linux",base,"--out",bench/"L0-S4-validation","--",sys.executable,"-c","import time;time.sleep(30)")
            except RuntimeError:
                phase("resident-S4-probe-needs-review")
            run_log("Linux-suite",work/"suite.py","--linux",base,"--tag","L0-KVM-comparison-suite-r1")
            run_log("Linux-short",work/"chain.py","--linux",base,"--tag","L0-design-short","--prompt","把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果","--rounds","5","--credential-file",cred)
            run_log("Linux-formal",work/"design_suite.py","--linux",base,"--tag","L0-formal","--only","acdefb")
            for load in ["idle","s4"]:
                run_log("Linux-pairs-"+load,work/"pairs.py","--linux",base,"--load",load,"--tag","L0-S3-pairs-"+load)
            run_log("Linux-ambiguous",work/"f4_prompt.py",bench/"L0-formal-F4-ambiguous","--linux",base)
            run_log("Linux-reconnect",work/"reconnect_linux.py")
        finally:
            c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",(base/"admin-password").read_text().strip(),target="linux")
            c.login();c.api("DELETE","/api/v1/settings/keys/deepseek",expected=(200,204,404))
            run_log("Linux-stop",work/"stock_control.py","stop")
    if section in {"opt1-formal","fair-formal"}:
        if section=="opt1-formal":
            first=bench/"L0-formal-F4-ambiguous/result.json"
            repeat=bench/"L0-formal-F4-ambiguous-r2"
            first_rows=json.loads(first.read_text())["rows"] if first.exists() else []
            if len(first_rows)==1 and "未配置 API Token" in str(first_rows[0].get("error")) and not repeat.exists():
                stock=Path("/tmp/eos-linux014-qualified/recovery-install-1")
                env=dict(os.environ,EOS_BENCH_STOCK_ROOT=str(stock))
                try:
                    run_log("Linux-F4-provider-restart",work/"stock_control.py","start",env=env)
                    run_log("Linux-F4-provider-repeat",work/"f4_prompt.py",repeat,"--linux",stock,env=env)
                except (RuntimeError,subprocess.SubprocessError):
                    phase("Linux-F4-provider-repeat-needs-review")
                finally:
                    run_log("Linux-F4-provider-release",work/"stock_control.py","stop",env=env)
                subprocess.run([sys.executable,str(work/"formal_report.py")],check=True)
        if section=="opt1-formal" and not (bench/"D2-Board-Linux-stock014-r3").exists():
            try:
                run_log("Board-stock-os-release",work/"board_stock.py","3")
            except (RuntimeError,subprocess.SubprocessError):
                phase("Board-guest-followup-needs-review")
        if section=="opt1-formal" and (bench/"D2-Board-Linux-stock014-r5/executions.json").exists() and not (bench/"D2-Board-Linux-stock014-r6").exists():
            try:
                run_log("Board-stock-guest-asset-path",work/"board_stock.py","6")
            except (RuntimeError,subprocess.SubprocessError):
                phase("Board-stock-guest-asset-path-needs-review")
        if section=="opt1-formal" and (work/"verify-clean-Fair-before-Opt1").is_file():
            repeat=bench/"D2-fair-isolated-runtime-S4-r1"
            if not repeat.exists():
                try:
                    run_log("Fair-fresh-runtime-verified-load",work/"fresh_fair_pair.py")
                except (RuntimeError,subprocess.SubprocessError):
                    phase("Fair-fresh-runtime-needs-review")
            from run_live import host_idle,qemu_pids
            host_idle()
            if list(qemu_pids()):
                raise RuntimeError("The independent Fair diagnostic guest still needs scene release")
            receipt=repeat/"deployment.json"
            paired_result=repeat/"result.json"
            if receipt.is_file() and paired_result.is_file():
                reference=json.loads(receipt.read_text())
                observed=json.loads(paired_result.read_text()).get("pairs",[])
                if reference.get("owned_runtime_released") and len(observed)==1:
                    phase("Fair-clean-reference-pass" if reference.get("strict_pair_pass") else "Fair-clean-reference-observed-failure")
                    patched=bench/"D2-fair-isolated-runtime-handoff-S4-r1"
                    if not patched.exists():
                        try:
                            run_log("Fair-handoff-fresh-runtime-verified-load",work/"fresh_fair_pair.py","--handoff")
                        except (RuntimeError,subprocess.SubprocessError):
                            phase("Fair-handoff-fresh-runtime-needs-review")
                    host_idle()
                    if list(qemu_pids()):
                        raise RuntimeError("The optional handoff trial still needs its owned scene released")
        which=section.split("-")[0]
        r=1 if which=="opt1" else 2
        guest=Path(f"/tmp/eos-kw-{which}-3-r{r}")
        if not guest.exists():call(work/"stage.py",which,"3",str(r))
        if "navigation_stop_sha256" not in json.loads((guest/"continue-run.json").read_text()):call(work/"stage_stop.py",guest)
        phase(section+"-S3")
        proc,record=owned_boot(guest)
        if record["status"]!="completed":raise RuntimeError(f"Inspect {which} S3: {record}")
        try:
            run_log(section+"-S4-probe",work/"with_load.py","--guest",guest,"--out",bench/("D2-"+section+"-S4-validation"),"--",sys.executable,"-c","import time;time.sleep(30)")
        except RuntimeError:
            phase("resident-S4-probe-needs-review")
        if which=="opt1":
            location=bench/"D2-Opt1-real-ablation-probe"
            try:run_log("Opt1-control-ablation",work/"ablation_probe.py",guest,location)
            except RuntimeError:
                phase("Opt1-control-ablation-needs-review")
                sys.path.insert(0,"scripts/bench");import common
                cfg=json.loads((guest/"continue-run.json").read_text())
                control=common.SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:8036","admin",(guest/"admin-password").read_text().strip(),target="starry")
                control.login()
                firmware=control.get_embodied_status()
                if not firmware.get("available") or firmware["counters"]["ablation"]!=0:
                    run_log(section+"-ablation-halt-release",work/"release.py",guest)
                    raise RuntimeError("Default firmware policy could not be confirmed")
        run_log(section+"-suite",work/"design_suite.py","--guest",guest,"--tag","D2-"+section,"--only","acefb")
        phase(section+"-short")
        for load in ["idle","s4"]:
            run_log(section+"-pairs-"+load,work/"pairs.py","--guest",guest,"--load",load,"--tag","D2-"+section+"-pairs-"+load)
        run_log(section+"-ambiguous",work/"f4_prompt.py",bench/("D2-"+section+"-F4-ambiguous"),"--guest",guest)
        run_log(section+"-release",work/"release.py",guest)
        proc.wait(timeout=35)
        if which=="opt1":
            for cohort in ["opt1","fair"]:
                try:
                    run_log(cohort+"-isolated-Pilot-reconnect",work/"reconnect_starry.py",cohort)
                except (RuntimeError,subprocess.SubprocessError):
                    phase(cohort+"-isolated-Pilot-reconnect-needs-review")
                    from run_live import host_idle,qemu_pids
                    host_idle()
                    if list(qemu_pids()):raise RuntimeError("fault-test guest still active")
    phase(section+"-complete")
