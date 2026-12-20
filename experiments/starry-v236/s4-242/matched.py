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


D=C/'s4-242';F=C/'s4-238'
s=read(P/'state.json')
labels={'chain190a':'单核','chain203a':'原双核','chain202a':'v200','chain238a':'v236'}
N=len(s['chain238a']['records']);assert N in (4,5)
rows=[];pairs=[];ids=set()
for k,label in labels.items():
 a=s[k];fail=[r for r in a.get('failed_attempts',[])if r['pair']<=N]
 for r in fail+a['records'][:N]:
  n=r['pair'];t=B/r['directory'];rep=r not in fail and any(f['pair']==n for f in fail)
  assert read(t/'formal-start.json')['kernel']==a['kernel']
  release=read(t/'exp_a/scene-release.json');assert release['scene_released'] and release['guest_released']
  pairs.append(dict(group=label,n=n,directory=t.name,retest=rep,passed=r['passed'],wire=r.get('clean_wire'),kernel=a['kernel']))
  if not r['passed']:continue
  assert r['physical']==r['strict']==2 and len(set(r['executions']))==8
  assert not ids.intersection(r['executions']);ids.update(r['executions'])
  if k=='chain238a':assert read(F/('S4-pair-%02d.json'%n))==r
  for i,j in enumerate(r['boxes'],1):
   box=t/('box-%02d'%i);g=read(box/'gate-window.json');z=next(x for x in g if x['task']=='LocateObject')
   assert z['sensor']=='camera.depth' and z['buffer_released'] and z['size']>0
   m=[x for x in g if x['boundary']=='motion']; sent=[x for x in m if x['allowed']];blocked=[x for x in m if not x['allowed']]
   assert len(sent)==24 and all(x.get('runtime_ack') for x in sent) and all(x.get('hold_confirmed') and not x.get('runtime_ack') for x in blocked)
   rs=[x for x in read(box/'scheduler-window.json')if x['scope']=='reservation']
   assert rs and all(x['after_cpu_ns']>=x['before_cpu_ns'] for x in rs)
   assert read(box/'s4-box-audit.json')['verified']
   rows.append(dict(group=label,n=n,box=i,retest=rep,seconds=j['elapsed_s'],xy=j['final_xy_mm'],first_ms=(z['depth_validated_ns']-z['buffer_end_ns'])/1e6,first_ok=z['allowed'],age=z['age_upper_ns']/1e6,holds=len(blocked),max_age=max(x['age_upper_ns'] for x in g)/1e6,charge_ms=sum(x['after_cpu_ns']-x['before_cpu_ns']for x in rs)/1e6,exhaust=sum(x['after_cbs_exhaustions']-x['before_cbs_exhaustions']for x in rs),lift_mm=j['max_lift_m']*1000,held=j['held_s'],settled=j['settled_s'],ids=j['execution_ids'],directory=t.name))
savecsv(D/f'满载归档-{N}.csv',pairs);savecsv(D/f'整对通过逐箱-{N}.csv',rows)
doc=[f'# v236 满载双箱资格对照 · 前 {N} 对','',now()+'。每对含两箱。首次严格通过要求整对全部合格。第一张表单列补测，失败不回填。额外诊断检查传输间隔，独立于严格验收。单核首对首箱有一次超龄拦截，保持后重观察，实际动作回执仍为 24 条。原双核第三、四对和 v236 第二对均有独立重测。','',
'|组别|首次严格通过|重测通过|已取得合格记录|合格记录中额外诊断通过|','|---|---:|---:|---:|---:|']
for label in labels.values():
 sub=[x for x in pairs if x['group']==label];first=[x for x in sub if not x['retest']];assert len(first)==N
 good=[x for x in sub if x['passed']]
 doc.append(f"|{label}|{sum(x['passed']for x in first)}/{N}|{sum(x['retest']for x in good)}|{len(good)}/{N}|{sum(bool(x['wire'])for x in good)}/{len(good)}|")
doc+=['','以下只比较两组都整对通过的相同序号，按箱等权。首帧取深度缓冲完成至校验完成的中位耗时，帧龄取首次定位时上界的中位数。预约计费为每箱各任务处理器计费时间之和，预算耗尽次数按预约前后差值累加。所有差异受试次顺序和宿主负载影响，不外推因果。']
mean=statistics.mean
for retry in (False,True):
 doc+=['','## '+('计入合格重测'if retry else '仅首次共同通过'),'','|对照|对号|组别|箱数|整箱均秒|落点均毫米|首帧毫秒|帧龄毫秒|平均计费秒|平均耗尽次数|','|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
 for name in ('单核','原双核','v200'):
  def good(g):return {x['n']for x in rows if x['group']==g and (retry or not x['retest'])}
  common=good(name)&good('v236')
  if not common:continue
  for g in (name,'v236'):
   q=[x for x in rows if x['group']==g and x['n']in common];assert len(q)==2*len(common)
   def agg(c,fn=mean):return fn(x[c]for x in q)
   doc.append('|%s|%s|%s|%d|%.2f|%.3f|%.2f|%.2f|%.3f|%.1f|'%(name,','.join(map(str,sorted(common))),g,len(q),agg('seconds'),agg('xy'),agg('first_ms',statistics.median),agg('age',statistics.median),agg('charge_ms')/1000,agg('exhaust')))
doc+=['','v236 第二对首次两箱均搬运成功。第一箱复核时帧龄超过 1500 毫秒，系统保持并重新观察，读图和接收数超出严格要求。详见 failure-r2 文件夹。资格数据不计入正式实验。']
dest=D/f'满载同序对比-{N}.md';dest.write_text('\n'.join(doc)+'\n');print(dest.name,len(pairs),len(rows),len(ids));print('\n'.join(l for l in doc if l.startswith('|')and not l.startswith('|-')))
