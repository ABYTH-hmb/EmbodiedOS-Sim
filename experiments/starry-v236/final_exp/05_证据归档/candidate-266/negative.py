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

import ast,os,time,sys,runpy,contextlib,urllib.request,urllib.error,ssl,difflib,re
D=C/'candidate-266';src=R/'nl172/src/platform/semantic/internal/tool/builtin/plan_suggest.go';sdk=Q/'fixed-locate-channel-v92/joint/mujoco.py'
def put(p,x):
 with Path(p).open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,indent=2)
def before_cutoff():
 assert dt.datetime.now()<dt.datetime(2026,12,20,16,30)
def low():
 os.nice(16)
 os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
 os.umask(0o077)
low()

live=runpy.run_path(str(D/'live.py'))
before_cutoff()
v='scope1';dest=D/'plan-negative';dest.mkdir()
for case in ('missing','ambiguous','alternate'):
 src0,req,check=live['prepare'](v)
 msg=req['messages'][0]['content'];s0=msg.index('{');x,j=json.JSONDecoder().raw_decode(msg[s0:])
 ent=x['entities'].pop()
 if case=='ambiguous':x['entities'].extend([ent,dict(ent,ref='slot-secondary-fixture')])
 if case=='alternate':x['entities'].append(dict(ent,ref='replacement-slot-fixture'))
 req['messages'][0]['content']=msg[:s0]+json.dumps(x,ensure_ascii=False)+msg[s0+j:]
 data=json.dumps(req,ensure_ascii=False).encode()
 url=urllib.request.Request('https://api.deepseek.com/v1/chat/completions',data=data,headers={'Content-Type':'application/json','Authorization':'Bearer '+live['credential']()})
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
 start=time.monotonic()
 try:
  with op.open(url,timeout=60)as res:doc=json.load(res)
  reply=doc['choices'][0]['message'];calls=reply.get('tool_calls') or [];content=reply.get('content')or''
  vals=dict(case=case,model=doc['model'],id=doc['id'],calls=len(calls),seconds=round(time.monotonic()-start,3),nonempty_text=bool(content.strip()))
  if case!='alternate':vals['ok']=not calls and bool(content.strip())
  else:
   arg=json.loads(calls[0]['function']['arguments']) if len(calls)==1 else {}
   vals['ok']='replacement-slot-fixture' in arg.get('approved_scope',{}).get('regions',[]) and check['SLOT'] not in json.dumps(arg)
 except Exception as e:vals=dict(case=case,error=type(e).__name__,ok=False)
 put(dest/(case+'.json'),vals);print(case,vals['ok'],vals.get('calls'),vals.get('seconds'),flush=True)
 time.sleep(3)
