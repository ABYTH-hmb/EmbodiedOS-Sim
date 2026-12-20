"""Observe the unique registered guest, never another guest, using the original numeric TCP sampler."""
from pathlib import Path
import json,os,subprocess,sys,time,runpy
S=Path('scripts/bench/observe_qemu_egress.py')
def run_with_observer(t,cmd):
 assert __debug__ and t.name.startswith('D2-postcompare-chain-s4-v242a-')
 guest=Path('/tmp')/('eos-'+t.name[3:])/'run'
 out=t.parent/'D2-opt2-integration/ce-validation/reviews'/(t.name+'-egress.jsonl')
 assert not t.exists()and not out.exists()and not guest.exists()
 observer=None
 with subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)as driver:
  while driver.poll()is None:
   try:
    pid=int((guest/'pid').read_text().strip())
    proc=Path('/proc')/str(pid)
    if ((proc/'comm').read_text().startswith('qemu-system')and bytes(guest/'console.sock')in (proc/'cmdline').read_bytes()):
     observer=subprocess.Popen([sys.executable,'-Bu',str(S),str(t)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
     break
   except (FileNotFoundError,ValueError,ProcessLookupError):pass
   time.sleep(.25)
  rc=driver.wait()
 assert observer is not None and observer.wait(timeout=30)==0 and rc==0
 rows=[json.loads(v)for v in out.read_text().splitlines()if v.strip()]
 assert len(rows)>2 and rows[-1]['sample_end_ns']>rows[0]['sample_start_ns']
 assert rows[0]['guest']==json.loads((t/'qemu-identity.json').read_text())['pid']
 assert all(rows[0]['sample_start_ns']<=r['observed_ns']<=rows[-1]['sample_end_ns']for r in rows[1:-1])
