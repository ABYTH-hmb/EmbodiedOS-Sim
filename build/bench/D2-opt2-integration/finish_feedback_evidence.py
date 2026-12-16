from pathlib import Path
import json,subprocess,sys,time
w=Path(__file__).resolve().parent
o=w.parent/'D2-opt2-feedback-r1'
pid=int((w/'feedback-r1-controller.pid').read_text())
while Path('/proc',str(pid),'stat').is_file():
    if Path('/proc',str(pid),'stat').read_text().split(') ',1)[1][0]=='Z':break
    if b'run_camera_clock.py' not in Path('/proc',str(pid),'cmdline').read_bytes():break
    time.sleep(5)
if (o/'feedback-during-transport.json').is_file():
    subprocess.run([sys.executable,str(w/'analyze_feedback.py'),str(o)],check=True)
if (o/'frame-gate-workflow.json').is_file():
    subprocess.run([sys.executable,'scripts/bench/verify_mechanism_trial.py',str(o),'--out',str(o/'mechanism-combination.json')],check=True)
