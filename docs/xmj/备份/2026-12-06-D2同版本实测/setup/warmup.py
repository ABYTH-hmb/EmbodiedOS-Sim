import fcntl,json,sys,time
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path.home()/'EmbodiedOS/d2-matched-20261206/bench/scripts/bench'))
import common
os=sys.argv[1]
port=13000 if os=='linux' else 13003
root=Path.home()/'EmbodiedOS/d2-matched-20261206'
lock=(root/'run'/f'{os}-warmup.lock').open('w')
fcntl.flock(lock,fcntl.LOCK_EX)
done=root/'run'/f'{os}-warmup-done'
if done.exists() and "--repeat" not in sys.argv:
 print('Warm-up already recorded in this environment.')
 sys.exit(0)
secret=(root/'linux/configs/secrets.json') if os=='linux' else (root/'g-live/admin-password')
client=common.SemanticClient(studio_url=f'http://127.0.0.1:{port}',runtime_url='http://127.0.0.1:18037',username='admin',password=common.resolve_password(SimpleNamespace(password_file=secret)),timeout=100)
client.login()
projects=client.api('GET','/api/v1/projects').get('projects',[])
project=next((x for x in projects if x.get('name')=='D2 matched native-mujoco'),None)
if project is None:
 project=client.api('POST','/api/v1/projects',{'name':'D2 matched native-mujoco','runtime_profile_id':'native-mujoco'})['project']
if not project.get('is_active'):
 client.api('POST',f"/api/v1/projects/{project['id']}/activate",{})
scene_path=f"/api/v1/projects/{project['id']}/simulation/project-scenes"
scenes=client.api('GET',scene_path).get('project_scenes',[])
if not any(r.get('catalog_scene_id')=='depalletizing-r1pro' for r in scenes):
 client.api('POST',scene_path,{'catalog_scene_id':'depalletizing-r1pro','scene_version':'1.0.0','default_variant_id':'layout_smoke'})
t=time.monotonic()
device=client.ensure_ready(variant='layout_smoke',seed=7,wait_sec=(600 if os=='starry' else 180))
print(json.dumps({'ready_seconds':round(time.monotonic()-t,3),'project_id':client.project_id,'instance_id':client.instance_id,'generation':client.generation,'pilot':(device.get('pilot') or {}).get('status'),'ability_framework':(device.get('ability_framework') or {}).get('status'),'selected_healthy':sum(1 for a in device.get('abilities',[]) if a.get('selected') and a.get('healthy'))}),flush=True)
for i in range(3):
 r=client.run_ability_debug('robot_state','GetRobotState',{},timeout=35)
 print(json.dumps({'warmup':i+1,'status':r['status'],'elapsed_s':r['elapsed_s']}),flush=True)
done.touch()
