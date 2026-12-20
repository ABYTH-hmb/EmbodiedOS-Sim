import json,hashlib
from pathlib import Path
from bind_core_v132a import validate as original
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def validate(work,spec):
 st=read(work/'postcompare/state.json')
 a=st['core132a'];o=work/'postcompare-fixed-v132a-formal.json'
 assert a['phase']=='complete_reviewed' and sha(o)==a['order_sha256']
 ref=read(o)['runs'][0];assert a['records'][0]['passed'] and a['records'][0]['directory']==ref['directory']
 reg=work/'postcompare-fixed-v135b-idle.json';q=st['idle135b']
 assert q['order_sha256']==sha(reg)==sha(work/'postcompare/idle-v135b/registration.json')
 rows=read(reg)['runs'];i=spec['pair']-1
 assert len(rows)==10 and 0<=i<10 and rows[i]==spec and spec['formal']and spec['load']=='idle'
 assert spec['directory']=='D2-formal-s2-fixed-v135b-opt12-cycles-r'+str(i+1)
 assert spec['group_round']==spec['pair'] and spec['attempt']==1
 assert spec['predecessor']==(ref['directory']if i==0 else rows[i-1]['directory'])
 assert set(spec)==set(ref) and all(spec[k]==ref[k] for k in ref.keys()-{'pair','directory','registered','group_round','formal','baseline','predecessor'})
 cell=[r for r in read(work/'formal-matrix.json')['formal_cells']if r['group']=='Opt1+Opt2'][8]
 assert cell['trials'][i]['directory']==spec['baseline']
 return original(work,ref)
