from pathlib import Path
import json,subprocess,sys,hashlib
w=Path(__file__).resolve().parent.parent
def read(p):return json.loads(p.read_text())
root=read(w.parent/'D2-S3-ik-diagnostics-20261209/planned-input.json')['source'].split('/semantic_robot_sdk_r1pro/')[0]
qimg=Path.home()/'.local/opt/qemu-8.2.2/bin/qemu-img'
dbg=Path.home()/'.local/opt/e2fsprogs-1.47.2/sbin/debugfs'
for group in sys.argv[1:]:
 d=w/'ce-validation'/group
 d.mkdir()
 seal=read(w/'placement-worker-repair'/group/'seal.json')
 raw=d/'private.raw'
 src=Path(seal['image'])
 assert hashlib.sha256(src.read_bytes()).hexdigest()==seal['top_sha256']
 subprocess.run([qimg,'convert','-U','-f','qcow2','-O','raw',src,raw],check=True)
 for name in ('service','managed_gate','managed_sensor','managed_vision','managed_cycles','managed_threads','task_models','execution','handlers/base','handlers/navigation','handlers/sensor_capture','handlers/object_perception','feedback_trace'):
  target=root+'/r1pro_abilities/'+name+'.py'
  f=d/(name.replace('/','-')+'.py')
  payload=subprocess.run([dbg,'-R','cat '+target,raw],check=True,capture_output=True).stdout
  if payload:f.write_bytes(payload)
 print(group,[f.name for f in d.glob('*.py')],flush=True)
