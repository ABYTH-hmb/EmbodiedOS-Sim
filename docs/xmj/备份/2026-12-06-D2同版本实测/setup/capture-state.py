import json,sys
from pathlib import Path
from types import SimpleNamespace
root=Path.home()/'EmbodiedOS/d2-matched-20261206'
sys.path.insert(0,str(root/'bench/scripts/bench'))
from common import SemanticClient,resolve_password
os=sys.argv[1]
port=13000 if os=='linux' else 13003
secret=root/('linux/configs/secrets.json' if os=='linux' else 'g-live/admin-password')
c=SemanticClient(f'http://127.0.0.1:{port}','http://127.0.0.1:18037','admin',resolve_password(SimpleNamespace(password_file=secret)),timeout=15)
c.login()
pid=c.resolve_project()
obs={}
for key,path in (('device',f'/api/v1/devices/{c.robot_id}'),('executions',f'/api/v1/projects/{pid}/robot-executions'),('simulation',f'/api/v1/projects/{pid}/simulation/snapshot')):
 try:
  data=c.api('GET',path)
 except Exception as e:
  obs[key]={'error':str(e)}
  continue
 if key=='device':
  d=data.get('device') or {}
  obs[key]={k:d.get(k) for k in ['robot_id','status','current_execution_id','pilot','ability_framework']}
  obs[key]['abilities']=[{k:a.get(k) for k in ['role','status','selected','healthy']} for a in d.get('abilities',[])]
 elif key=='executions':
  fields=['id','status','skill_name','skill_version','error_code','created_at','started_at','completed_at','updated_at','latest_step']
  obs[key]=[{k:a.get(k) for k in fields if a.get(k) is not None} for a in (data.get('executions') or [])][:80]
 else:
  d=(data.get('simulation') or {}).get('instance') or {}
  obs[key]={k:d.get(k) for k in ['instance_id','state','layout','seed','generation','error']}
print(json.dumps(obs,ensure_ascii=False,indent=2))
