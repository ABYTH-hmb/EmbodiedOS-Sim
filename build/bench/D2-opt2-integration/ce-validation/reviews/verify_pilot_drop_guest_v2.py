from pathlib import Path
import json,datetime,os,subprocess,sys
sys.dont_write_bytecode=True
w=Path('build/bench/D2-opt2-integration');b=w.parent;q=w/'ce-validation';d=Path('scripts/bench');sys.path.insert(0,str(d))
def read(f):return json.loads(f.read_text())if f.is_file()else {}
s=read(q/'state.json');p=b/s['directory'];guest=Path('/tmp')/('eos-'+p.name[3:]);reviews=q/'reviews'
def recs(f):return [json.loads(z)for z in f.read_bytes().splitlines()if z.endswith(b'}')]if f.is_file()else []
def status():
 print(datetime.datetime.now(),s['directory'],s['phase'],read(p/'exp_a/scene-release.json').get("guest_released"))
 for bx in sorted(p.glob("box-??")):
  rd=bx/'transport/round-01'
  a=read(rd/'result.json').get("s3_live_ai",{})
  obs=recs(rd/'active-observations.jsonl')
  print(bx.name,'status',a.get("status"),a.get("e2e_wct_s"),read(bx/'design-qualification.json').get('passed'),(bx/'feedback-window.json').is_file())
  if obs:print([(e["skill_name"],e['status'],e['execution_id'])for e in obs[-1]['subtasks']])
  f=rd/'s3-trajectory.jsonl'
  if f.is_file()and f.stat().st_size:
   with f.open('rb')as h:
    h.seek(max(0,h.seek(0,2)-8192))
    t=[json.loads(l)for l in h.read().splitlines()if l.startswith(b'{"t_ns":')and l.endswith(b'}')][-1]
   print(datetime.datetime.fromtimestamp(f.stat().st_mtime),t['in_hold'],t['left_contact'],t['right_contact'],[round(v,4)for v in t['base_pos']+t['tote_pos']],len([r for r in recs(p/'host-command-receipts.jsonl') if r['generation']==t['generation']]))
import fcntl,hashlib,secrets,time,socket,shlex,re
base=guest/'run'
assert s["phase"]=="running"
pid=int((base/'pid').read_text());console=base/'console.sock'
assert os.fsencode(console) in (Path('/proc')/str(pid)/'cmdline').read_bytes()
seed=read(p/'seed-storage.json');assert seed['verified']
def live_read(files):
 start='D2G'+secrets.token_hex(6);end='D2E'+secrets.token_hex(6)
 cmd=('\necho '+start+'; sha256sum '+" ".join(files)+'; echo '+end+'\n').encode()
 evidence=b''
 with (base/'receipt-audit.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  with socket.socket(socket.AF_UNIX)as sk:
   sk.settimeout(2);sk.connect(str(console));sk.sendall(cmd)
   deadline=time.monotonic()+12
   while time.monotonic()<deadline and len(evidence)<250000:
    try:data=sk.recv(8192)
    except socket.timeout:continue
    if not data:break
    evidence+=data
    if end.encode() in evidence.splitlines():break
 lines=evidence.decode(errors='replace').splitlines()
 assert lines.count(start)==lines.count(end)==1
 return [z for z in lines[lines.index(start)+1:lines.index(end)] if re.match('^[0-9a-f]{64} +/',z)]

relay=read(p/'relay-start.json')
assert s['runner_pid']==relay['pid'] and relay["loopback"] and seed["pilot_drop"]["relay"]==relay["port"]
init='/opt/embodied-platform/init.sh'
rows=live_read([init])
assert any(x.split()==[relay["init"],init]for x in rows)
print('init live',relay["init"][:16])
if not (reviews/(p.name+'-active-init.json')).is_file():
 with (reviews/(p.name+'-active-init.json')).open('x')as fp:
  json.dump(dict(trial=p.name,pid=pid,relay=relay,checked=True,observed=str(datetime.datetime.now())),fp,indent=2)
if not (reviews/(p.name+"-active-gate.json")).is_file():
 root=read(b/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
 paths={k:root+"/r1pro_abilities/"+(k if k.endswith(".py")else k+".py") for k in ("managed_placement","tool_load","managed_tool_evidence","managed_gate","managed_clearance_transport","handlers/manipulator_motion.py")}
 extra=[root+"/r1pro_abilities/handlers/robot_state.py",root+"/semantic_robot_sdk_r1pro/backends/mujoco.py"]
 seen=[]
 items=list(paths.values())+extra
 for pos in range(0,len(items),3):
  seen.extend(live_read([shlex.quote(k)for k in items[pos:pos+3]]))
 print("observed",len(seen),[(k,any(z.split()==[seed["modules"][k]["after"],v]for z in seen))for k,v in paths.items()])
 hashes={k:seed["modules"][k]["after"]for k in paths}
 assert all(any(z.split()==[hashes[k],v]for z in seen)for k,v in paths.items())
 ref={Path(k).name:z.split()[0]for k in extra for z in seen if z.split()[-1]==k}
 assert ref["mujoco.py"]==seed["modules"]["mujoco"]["after"]
 with (reviews/(p.name+'-active-gate.json')).open('x')as fp:json.dump(dict(trial=p.name,guest_pid=pid,verified=True,observed=datetime.datetime.now().astimezone().isoformat(),gate_sha256=hashes["managed_gate"],load_hashes=hashes,additional=ref),fp,indent=2)
 print("ok",datetime.datetime.now(),pid,ref)
 

root=read(b/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
dig=seed['modules']['semantic-pilot']['after']
paths=["/opt/embodied-platform/bin/semantic-pilot",root.split('/python/venv/')[0]+'/bin/semantic-pilot']
for v in paths:
 assert any(line.split()==[dig,v]for line in live_read([v]))
proof=reviews/(p.name+"-pilot-binaries.json")
if not proof.exists():
 with proof.open("x")as fp:json.dump(dict(trial=p.name,pid=pid,verified=True,sha256=dig,paths=paths),fp,indent=2)
print('pilot',dig[:16])
