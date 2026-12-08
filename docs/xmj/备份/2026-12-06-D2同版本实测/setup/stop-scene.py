import sys
from pathlib import Path
from types import SimpleNamespace
home=Path.home()/'EmbodiedOS/d2-matched-20261206'
sys.path.insert(0,str(home/'bench/scripts/bench'))
from common import SemanticClient,resolve_password
os=sys.argv[1]
port=13000 if os=='linux' else 13003
config=home/('linux/configs/secrets.json' if os=='linux' else 'g-live/admin-password')
c=SemanticClient(f'http://127.0.0.1:{port}','http://127.0.0.1:18037','admin',resolve_password(SimpleNamespace(password_file=config)))
c.login()
proj=c.resolve_project()
path=f'/api/v1/projects/{proj}/simulation'
snap=c.api('GET',path+'/snapshot').get('simulation') or {}
instance=snap.get('instance') or {}
if instance.get('instance_id') and instance.get('state') not in ('stopped','failed'):
 print('stopping isolated scene',instance['instance_id'])
 response=c.api('POST',path+'/instances/'+instance['instance_id']+'/stop',{})
 print('reported state',(response.get('instance') or {}).get('state'))
