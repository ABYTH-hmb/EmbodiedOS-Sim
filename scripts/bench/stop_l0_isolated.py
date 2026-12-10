#!/usr/bin/env python3
"""Stop just the private stack made with start_l0_isolated.py; leave logs/results intact."""
import argparse
import os
import signal
import time
from pathlib import Path
import yaml
from common import SemanticClient

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,required=True); a=p.parse_args()
    root=a.root.resolve()
    if root.is_symlink() or root==(Path.home()/'.local/share/semantic').resolve(): raise SystemExit('Refusing shared install')
    pairs={'server':'semantic-server','web':'semantic-web-gateway','runtime':'plugin-mujoco'}
    processes={}
    for label,prog in pairs.items():
        n=int((root/'run'/f'{label}.pid').read_text())
        pr=Path('/proc')/str(n)
        if not pr.exists(): continue
        cmd=(pr/'cmdline').read_bytes().split(b'\0')
        if (pr/'cwd').resolve()!=root or not any(Path(os.fsdecode(x)).name==prog for x in cmd if x): raise SystemExit('PID owner no longer matches private instance; nothing stopped')
        processes[label]=(n,(pr/'stat').read_text().rsplit(')',1)[1].split()[19])
    if 'server' in processes and 'runtime' in processes:
        cfg=yaml.safe_load((root/'configs/semantic-server.yaml').read_text())
        if Path(cfg['robot_runtime']['data_root']).resolve()!=root or Path(cfg['store']['sqlite_path']).resolve().parent!=(root/'data'): raise SystemExit('Configuration points outside this instance')
        backend='http://'+cfg['server']['http_addr']
        runtime=yaml.safe_load((root/'runtimes.d/local-native-mujoco.yaml').read_text())['endpoint']
        if not all(s.startswith('http://127.0.0.1:') for s in (backend,runtime)): raise SystemExit('Refusing remote service')
        c=SemanticClient(backend,runtime,'admin',(root/'admin-password').read_text().strip(),target='linux')
        c.login(); projs=c.api('GET','/api/v1/projects').get('projects') or []
        active=next((v['id'] for v in projs if v.get('is_active')),None)
        live=c.runtime('GET','/api/v1/runtime').get('active_instance_id')
        if live:
            if not active: raise SystemExit('Active scene owner unknown')
            sim=c.api('GET',f'/api/v1/projects/{active}/simulation/snapshot').get('simulation') or {}
            if (sim.get('instance') or {}).get('instance_id')!=live: raise SystemExit('Scene does not belong to private project')
            c.api('POST',f'/api/v1/projects/{active}/simulation/instances/{live}/stop',{})
    for label in ('web','server','runtime'):
        if label not in processes: continue
        pid,start=processes[label]; proc=Path('/proc')/str(pid)
        if not proc.exists(): continue
        status=(proc/'stat').read_text().rsplit(')',1)[1].split()
        if status[0]=='Z': continue
        if status[19]!=start or (proc/'cwd').resolve()!=root: raise SystemExit('Process replaced, not stopped')
        os.kill(pid,signal.SIGTERM)
        for _ in range(100):
            if not proc.exists() or (proc/'stat').read_text().rsplit(')',1)[1].split()[0]=='Z': break
            time.sleep(.1)
        else: raise SystemExit(f'{label} did not stop gracefully')
    print('ISOLATED_STOPPED',root)
if __name__=='__main__': main()
