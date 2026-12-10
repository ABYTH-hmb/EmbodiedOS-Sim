"""Read-only, closed-schema evidence export from the pinned private guest at the end of its run."""
import base64,json,re,secrets,socket,time,zlib
import opt1_recovery_live as l,opt1_recovery_gate as x
def run(ids,approval):
 x.check(x.manual()==approval['pid'] and (x.G/'runner-ended.json').is_file() and (x.O/'terminal-action-audit.json').is_file(),'wrong guest or unfinished measurement')
 x.check(all(re.fullmatch(r'rex-[a-f0-9-]{36}',i) for i in ids),'invalid references')
 if (x.O/'terminal-grasp-journal.json').exists():return
 instance=approval['instance'];x.check(re.fullmatch(r'[a-zA-Z0-9_-]+',instance),'bad instance')
 path=x.D+'/robots/'+x.ROBOT+'/'+instance+'/pilot/pilot.db'
 src="""
import json,sqlite3,hashlib
def h(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
c=sqlite3.connect('file:'+p+'?mode=ro',uri=True,timeout=4);c.execute('pragma query_only=on');c.execute('begin')
for e in ids:
 row=c.execute('select body from pilot_skill_executions where id=?',(e,)).fetchone()
 if not row:continue
 a=json.loads(row[0]);cp=a.get('Checkpoint') or {}
 if a['ID']!=e or a['SkillName']!='grasp-object' or a['RobotID']!=robot:continue
 obj=(a['Input'].get('target') or {}).get('object_ref');ref=cp.get('target_observation_ref');rev=cp.get('target_revision')
 r={'execution_hash':hashlib.sha256(e.encode()).hexdigest()[:24],'stage':cp.get('stage') if cp.get('stage') in ['observe_target','approach','grasp','lift_and_verify','prepare_transport'] else None,'attempt':cp.get('observation_attempts'),'plan_revision':cp.get('plan_revision'),'has_checkpoint_ref':bool(ref),'journal_actions':0,'own_physical':0,'target_receipts':0,'exact_matches':[]}
 for oid,key,b in c.execute('select id,action_key,body from pilot_action_journal where skill_execution_id=?',(e,)):
  j=json.loads(b);r['journal_actions']+=1;assert j['ID']==oid and j['Key']==key and j['SkillExecutionID']==e and j['RobotID']==robot
  if j['Physical'] is not False:r['own_physical']+=1;continue
  if j['Action']['type']!='perception.locate_object' or j['Status']!='succeeded':continue
  for o in j.get('Observations') or []:
   if o.get('kind')!='target_pose' or o.get('subject_ref')!=obj:continue
   r['target_receipts']+=1
   if o.get('id')==ref and o.get('revision')==rev and o.get('source')=='mujoco-ground-truth://'+scene:
    r['exact_matches'].append({'observation_sha256':h(o),'id_key_binding_sha256':h([e,robot,key,oid,ref,rev,cp.get('plan_revision'),cp.get('observation_attempts')]),'key_correct':key=='grasp:observe:%s:%s'%(cp.get('plan_revision'),cp.get('observation_attempts')),'has_pose':bool((o.get('value') or {}).get('pose'))})
 print(marker+' '+json.dumps(r))
c.close()
"""
 mark='EOGR'+secrets.token_hex(6).upper();py='LD_LIBRARY_PATH=/opt/embodied-platform/glibc /opt/embodied-platform/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/bin/python'
 s='p='+repr(path)+';ids='+repr(ids)+';robot='+repr(x.ROBOT)+';scene='+repr(approval['scene'])+';marker='+repr(mark)+'\n'+src
 raw=base64.b64encode(zlib.compress(s.encode())).decode()
 cmds=['eosr=']+['eosr="$eosr"'+raw[i:i+96] for i in range(0,len(raw),96)]+[py+''' -I -B -c 'import sys,zlib,base64;exec(zlib.decompress(base64.b64decode(sys.argv[1])))' "$eosr"; printf '\\n%s %d\\n' '''+mark+'E "$?"; unset eosr']
 buf=b'';deadline=time.monotonic()+37
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(2);s.connect(str(x.G/'run/console.sock'));s.sendall(b'\n')
  for cmd in cmds:s.sendall((cmd+'\n').encode());time.sleep(.09)
  while len(buf)<600000 and time.monotonic()<deadline:
   try:a=s.recv(8192)
   except socket.timeout:continue
   if not a:break
   buf+=a
   if re.search(rb'(?:^|\n)'+mark.encode()+rb'E [0-9]+\r?\n',buf):break
 txt=buf.decode(errors='replace').replace('\r','');lines=txt.splitlines();rows=[json.loads(v[len(mark)+1:]) for v in lines if v.startswith(mark+' {')]
 rc=[int(v.split()[-1]) for v in lines if re.fullmatch(mark+r'E [0-9]+',v)]
 l.jsonfile(x.O/'terminal-grasp-journal.json',dict(time=l.now(),sql_read_only=True,exit_status=rc[0] if len(rc)==1 else None,observed_error_classes=re.findall(r'\b([A-Za-z]+Error):',txt)[-3:],rows=rows))
