from pathlib import Path
import os,sys,json,time,fcntl,subprocess
from datetime import datetime
from run_live import host_idle,qemu_pids
from matrix import run_log,phase
w=Path(__file__).parent
b=w.parent
g=Path('/tmp/eos-kw-opt1-3-r1')
out=b/'D2-opt1-KVM-waypoint3-r1/exp_a'
def now():return datetime.now().astimezone().isoformat(timespec='seconds')
def main():
    host_idle()
    receipt=json.loads((out/'final-scene-intent.json').read_text())
    boot=json.loads((out/'boot-evidence.json').read_text())
    assert receipt['guest_pid']==boot['guest_pid']==int((g/'run/pid').read_text())
    assert receipt['retired_scene']==receipt['original_scene']
    assert (out/'plan-audit-coverage.json').is_file() and (out/'workflow-terminal.json').is_file()
    assert (g/'run/session').read_text().split()==['test','13224']
    pid=boot['guest_pid']
    if not (out/'scene-release.json').exists():
        proc=Path('/proc')/str(pid)
        if proc.exists():
            argv=(proc/'cmdline').read_bytes().split(bytes([0]))
            assert list(qemu_pids())==[str(pid)]
            assert any(os.fsencode(g/'run/qmp.sock') in arg for arg in argv)
            assert any(b'snapshot=on' in arg and os.fsencode(g/'seed.img') in arg for arg in argv)
            phase('Opt1-retired-scene-shutdown-recovery')
            subprocess.run(['bash','scripts/democtl.sh','stop','--force'],env=dict(os.environ,EMBODIED_GUEST_DIR=str(g)),check=True)
        deadline=time.monotonic()+30
        while time.monotonic()<deadline and list(qemu_pids()):time.sleep(.5)
        assert not list(qemu_pids());host_idle()
        receipt.update(scene_released=True,guest_released=True,ended=now(),shutdown_recovery='Verified original scene was retired and physics idle. Recovered only disposable QEMU after initial graceful timeout.',initial_log='opt1-formal-release.log')
        with (out/'scene-release.json').open('x') as stream:json.dump(receipt,stream,indent=2)
    for group in ['opt1','fair']:
        host_idle()
        assert not list(qemu_pids())
        try:run_log(group+'-isolated-Pilot-reconnect',w/'reconnect_starry.py',group)
        except (RuntimeError,subprocess.SubprocessError):
            phase(group+'-isolated-Pilot-reconnect-needs-review')
            host_idle()
            assert not list(qemu_pids())
        subprocess.run([sys.executable,str(w/'formal_report.py')],check=True)
    phase('isolated-guest-recovery-sequence-ended')
if __name__=='__main__':
    os.umask(0o077)
    with (w/'isolated-guest-recovery.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);main()
