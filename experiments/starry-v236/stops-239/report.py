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

s=read(P/'state.json')
D=C/'stops-239';out=[];notes=[]
for name,key,base in [('空载','stop239','stop133'),('携物','loaded240','loaded134')]:
 p=D/(key+'.review.json')
 if not p.exists():continue
 doc=read(p);a=doc['original'];b=doc['measured']
 assert s[key]['review_sha']==sha(p) and s[key]['records']==[b] and doc['released'] and not a['formal'] and not b['formal']
 assert a['execution']!=b['execution']
 prior='stop205' if key=='stop239' else 'loaded206'
 past=read(C/'stops-205'/(prior+'.review.json'))
 assert past['measured']==s[prior]['records'][0] and past['released']
 for ver,r in [('单核',a),('v200 双核',past['measured']),('v236 双核',b)]:
  assert r['paired']
  boot=read(B/r['directory']/'formal-start.json')
  assert boot['resources']['vcpu']==(1 if ver=='单核'else 2)
  assert boot['kernel']==read(B/r['directory']/'kernel-transition.json')['observed']==read(Path(s[key if ver=='v236 双核'else (prior if ver=='v200 双核' else base)]['order']))['qualification'][0]['kernel']
  out.append(dict(工况=name,版本=ver,通过=r['accepted134' if key=='loaded240' else 'accepted133'],停车毫米=r['stop_mm'],保持毫米=r['hold_mm'],保持后峰值毫米=r.get('peak_after_hold_mm'),确认毫秒=r['ack_ms'],生效毫秒=r['effect_ms'] if key=='loaded240' else r['durations']['effect'],执行号=r['execution'],试次目录=r['directory']))
 if key=='stop239':
  notes+=['空载v236 双核从请求到生效 %.2f 毫秒，单核 %.2f 毫秒。确认耗时相对单核变化 %.2f 毫秒。服务端保存从 %.2f 变为 %.2f 毫秒，执行端事务等待从 %.2f 变为 %.2f 毫秒。各段可能重叠。停车距离距上限余量为 %.3f 毫米，单轮不能保证正式十轮全部通过。'%(b['durations']['effect'],a['durations']['effect'],b['ack_ms']-a['ack_ms'],a['server_save_ms'],b['server_save_ms'],a['pilot_transaction_wait_ms'],b['pilot_transaction_wait_ms'],5-b['stop_mm']),'']
 else:
  notes+=['携物v236 双核搬运过程中双侧接触 %d/%d 个样本，最低抬升 %.2f 毫米，执行线程预算耗尽增量 %d。携物急停要求停下后仍持箱，故不把释放或落点记作通过。'%(b['both'],b['carry_n'],b['min_lift_mm'],b['budget_delta']),'']
savecsv(D/'逐次急停.csv',out)
lines=['# 急停资格实测','',now()+'。每个配置每种负载仅一轮独立资格验证。停车距离与保持漂移分别要求严格小于 5 毫米，携物还核对保持后的峰值，执行状态和实物证据需同时成立。时间单位为毫秒。','',
'|工况|版本|结果|停车毫米|保持毫米|保持后峰值毫米|确认毫秒|生效毫秒|','|---|---|---|---:|---:|---:|---:|---:|']
for x in out:
 lines.append('|%s|%s|%s|'%(x['工况'],x['版本'],'通过'if x['通过']else'失败')+'|'.join('—'if v is None else format(v,'.6f' if i==1 else '.3f')for i,v in enumerate(list(x.values())[3:8]))+'|')
lines+=['']+notes+['[执行号和试次记录](逐次急停.csv)']
(D/'急停资格.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[6:]))
