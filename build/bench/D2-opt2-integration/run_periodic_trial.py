from pathlib import Path
import json, subprocess, sys
w=Path(__file__).resolve().parent
number=int(sys.argv[1]);o=w.parent/f"D2-opt12-cycles-r{number}"
assert json.loads((w.parent/"D2-opt2-feedback-r2/mechanism-combination.json").read_text())["passed"]
with (w/f"cycles-r{number}-controller.log").open("x") as log:
    p=subprocess.Popen([sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(number),"--gate","--combined","--feedback","--cycles"],stdout=log,stderr=subprocess.STDOUT)
    (w/f"cycles-r{number}-controller.pid").write_text(str(p.pid))
    rc=p.wait()
if (o/"frame-gate-workflow.json").exists():
    subprocess.run([sys.executable,"scripts/bench/verify_mechanism_trial.py",str(o),"--out",str(o/"mechanism-combination.json")],check=True)
raise SystemExit(rc)
