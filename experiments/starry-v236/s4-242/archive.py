from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')


import shutil,fcntl
s=read(P/'state.json')
D=C/'s4-238';N=R/'nl238';G=P/'chain-v238a';a=s['chain238a'];row=read(Path(a['order']))['runs'][1];t=B/row['directory'];
Z=C/'s4-242/failure-r2'
assert not s['current_trial'] and a['phase']=='audit_pending' and a['last']['directory']==t.name and a['last']['released']
assert not any(x.read_text().startswith("qemu-system")for x in Path('/proc').glob('[0-9]*/comm')if x.exists())
assert read(t/'priority-verdict.json')['physical']==2 and read(t/'design-s4-chain.json')['passed']
assert read(t/'exp_a/scene-release.json')['guest_released'] and read(t/'exp_a/scene-release.json')['scene_released']
assert read(N/'pending.json')['directory']==t.name
def rows(p):return [json.loads(l)for l in p.read_text().splitlines()]
b=t/'box-01'
first,second=read(b/'grasp-dispatch-window.json')
gates=read(b/'gate-window.json')
g,h=[g for g in gates if g.get('paired_depth')]
assert g['allowed'] and g['buffer_released'] and g['sequence']==first['safety_sequence']==77 and not g.get('runtime_ack')
assert g['age_upper_ns']<=1500000000<first['safety_final_age_upper_ns'] and first['new_sequence']==78
assert not first['allowed']and first['hold_confirmed']and first['error']=='Frame expired during geometry revalidation'
assert h['runtime_ack'] and h['allowed'] and h['sequence']==second['safety_sequence']==101 and second['allowed']and second['revalidated']
assert second['safety_final_age_upper_ns']<=1500000000 and second['new_final_age_upper_ns']<=1500000000
assert h['guest_request_ns']>first['hold_end_ns'] and first['generation']==second['generation'] and first['scene']==second['scene']
for gate,r in [(g,first),(h,second)]:
 assert gate['invocation']==r['invocation'] and gate['reference']==r['command']
host=rows(t/'host-command-receipts.jsonl');commit=rows(t/'clearance-commit-receipts.jsonl')
assert not any(x['command']==first['command']for x in host+commit)
assert sum(x['command']==second['command']for x in host)==sum(x['command']==second['command']and x['accepted']for x in commit)==1
ev=rows(b/'ability-invocations.jsonl');f,=[x for x in ev if x['invocation_id']==first['invocation']and x['status']=='failed'];p,=[x for x in ev if x['invocation_id']==second['invocation']and x['status']=='succeeded']
assert f['execution']==p['execution'] and f['error_code']=='VISION_REJECTED' and f['sequence']<p['sequence']
rev=runpy.run_path(str(G/'audit_pair.py'))
try:rev['pair_receipts'](b)
except KeyError as e:assert e.args==('runtime_ack',)
else:raise AssertionError('old audit no longer reproducible')
pair=rows(t/'pair-send-v120.jsonl');assert len(pair)==3 and len(host)==50 and len(commit)==48
boxes=[];files=[t/x for x in ['exp_a/scene-release.json','priority-verdict.json','design-s4-chain.json','host-command-receipts.jsonl','clearance-commit-receipts.jsonl','pair-send-v120.jsonl','formal-start.json','qemu-identity.json','pressure-activation.json','load-state-host.json']]
for n in [1,2]:
 c=t/('box-%02d'%n);r=read(c/'design-box.json');audit=read(c/'s4-box-audit.json')
 assert r['physical_success']and r['passed'] and all(r['checks'].values()) and audit['verified']
 assert r['final_xy_mm']<=5 and r['held_s']>=1 and r['settled_s']>=1 and r['max_lift_m']>=0.08
 boxes.append({k:r[k]for k in ['elapsed_s','execution_ids','max_lift_m','held_s','settled_s','final_xy_mm','model_calls']})
 files.extend(c/x for x in ['design-box.json','s4-box-audit.json','transport/round-01/s3-trajectory.jsonl','gate-window.json','grasp-dispatch-window.json','ability-invocations.jsonl'])
assert len({k for x in boxes for k in x['execution_ids']})==8
Z.mkdir(exist_ok=True)
for v in [D/'state.json',D/'handoff.json',D/'run238.log',N/'pending.json',N/'armed.json',P/'state.json',C/'stops-239/phase.json',C/'formal-241/handoff.json',G/(t.name+'.power.json')]:
 dest=Z/(v.parent.name+'-'+v.name)
 if not dest.exists():shutil.copyfile(v,dest)
 assert sha(dest)==sha(v)
files.extend([Z/'nl238-pending.json',Z/'postcompare-state.json',Z/'s4-238-state.json'])
receipt=dict(directory=t.name,attempt=1,raw_pass=True,strict_pair=False,physical=2,release=True,boxes=boxes,held=True,first_command_absent=True,execution=f['execution'],gate_ns=g['age_upper_ns'],final_ns=first['safety_final_age_upper_ns'],second_ns=second['safety_final_age_upper_ns'],pairs=len(pair),host=len(host),commits=len(commit),sha={str(p):sha(p)for p in files})
save(Z/'receipt.json',receipt)
(Z/'审查.md').write_text("""# 第二对首箱末次校验拒绝及审查中止

两箱均完成物理搬运，原始终态通过，严格资格保留为未通过。首箱帧 77 第一次校验帧龄上界 1484.91 毫秒，几何复核结束后上界达到 1501.32 毫秒，越过 1500 毫秒期限。系统确认保持，无该命令的提交和宿主接收记录，故没有执行回执。旧审查将首次允许视为实际提交，读取缺失的 runtime_ack 时退出。该次同一执行号在第 28 个事件被拒绝，第 62 个事件使用新观察成功，后续帧为 101、102。两箱共 3 次成对读图、50 条命令接收、48 条提交，未满足原 2 次及 48 条接收的严格对照规格。保留全部原始记录，独立新目录复测，不补造回执，不改门槛。""")
print({k:v for k,v in receipt.items() if k not in ('sha','boxes')})
