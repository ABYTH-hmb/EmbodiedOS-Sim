from pathlib import Path
import hashlib, json, subprocess, sys
from datetime import datetime
work=Path(__file__).resolve().parent
trial=int(sys.argv[1])
kernel=work/'budget-kernel-r2/starryos.elf'
guest=Path(f'/tmp/eos-opt12-threads-r{trial}')
out=work.parent/f'D2-opt12-threads-r{trial}'
def stage(name, *args):
    subprocess.run([sys.executable,'-Bu',str(work/name),*map(str,args)], check=True)
stage('stage_threads.py',trial,kernel)
boot=json.loads((out/'exp_a/boot-evidence.json').read_text())
assert boot['kernel_sha256']==json.loads((work/'budget-kernel-r2/kernel.json').read_text())['sha256']
assert boot['guest_cpu']==1 and boot['guest_mib']==4096 and boot['solver_wall_budget_s']==3
stage('verify_threads_workflow.py',guest)
v=json.loads((out/'scheduler-workflow-validation.json').read_text())
a=json.loads((out/'callback-budget-analysis.json').read_text())
profiles={k:sorted({(r['low_ns'],r['high_ns'],r['period_ns']) for r in v['receipts'] if r['task_class']==k}) for k in (0,1)}
held=(profiles=={0:[(2000000,10000000,20000000)],1:[(2000000,3000000,33000000)]})
with (out/'profile-verification.json').open('x') as f:
    json.dump(dict(verified=held,profiles=profiles,balanced=v['balanced_count'],joined=v['joined_count'],
        samples=a['samples'],physical_pass=v['physical_pass'],workflow=v['workflow_id'],kernel_sha256=boot['kernel_sha256']),f,indent=2)
