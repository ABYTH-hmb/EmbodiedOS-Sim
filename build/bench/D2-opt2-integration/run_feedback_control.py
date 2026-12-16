from pathlib import Path
import json, os, subprocess, sys
w=Path(__file__).resolve().parent
trial=int(sys.argv[1]); out=w.parent/f"D2-opt2-feedback-r{trial}"
with (w/f"feedback-r{trial}-controller.log").open("x") as log:
    process=subprocess.Popen([sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(trial),"--gate","--feedback","--reuse=/tmp/eos-opt2-feedback-r1"],stdout=log,stderr=subprocess.STDOUT)
    (w/f"feedback-r{trial}-controller.pid").write_text(str(process.pid))
    rc=process.wait()
if (out/"feedback-during-transport.json").exists():
    subprocess.run([sys.executable,str(w/"analyze_feedback.py"),str(out)],check=True)
if (out/"frame-gate-workflow.json").exists():
    subprocess.run([sys.executable,"scripts/bench/verify_mechanism_trial.py",str(out),"--out",str(out/"mechanism-combination.json")],check=True)
raise SystemExit(rc)
