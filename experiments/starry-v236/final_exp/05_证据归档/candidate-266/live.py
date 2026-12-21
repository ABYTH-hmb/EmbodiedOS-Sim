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

def credential():
 # Reuse the original single path assignment without starting the suite.
 mod=ast.parse((B/'D2-hwaccel-verification/advance.py').read_text())
 node,=[n for n in mod.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='cred']
 assert isinstance(node.value,ast.Call) and getattr(node.value.func,'id','')=='Path'
 assert all(isinstance(x,(ast.Expression,ast.Call,ast.Name,ast.Load,ast.Constant,ast.Attribute,ast.BoolOp,ast.Or,ast.BinOp,ast.Div))for x in ast.walk(node.value))
 path=eval(compile(ast.Expression(node.value),'path','eval'),{'__builtins__':{},'Path':Path,'os':os})
 return path.read_text().strip()
def prepare(variant):
 source=src if variant=='base' else D/variant/'plan_suggest.go'
 text=source.read_text()
 desc=re.search(r'Description: "([^"]+)"',text)[1]
 schema=json.loads(text.split('ParametersJSON: `',1)[1].split('`',1)[0])
 overlay=read(R/'nl172/overlay.json')['Replace']
 wf,=[Path(v) for k,v in overlay.items() if k.endswith('/workflow_runtime.go')]
 policy,=[json.loads(x.split('+= ',1)[1]) for x in wf.read_text().splitlines() if 'derived.Instruction +=' in x and 'approved_scope.robot_ids' in x]
 design=read(W/'s3-prompt-provenance.json')
 assert hashlib.sha256(design['design'].encode()).hexdigest()==design['design_sha256']
 check=runpy.run_path(str(S/'plan_scope_evidence.py'))
 data={'online_robots':[{'robot_id':check['ROBOT']}],'entities':[{'name':'A 托盘上的蓝色大周转箱','ref':check['BOX']},{'name':'B 托盘第一行第一列空槽','ref':check['SLOT']}]}
 msg=[{'role':'system','content':'你处于 Plan Mode。下列为已查询的设备和地图业务记录，当前只生成待审批方案，不执行任何动作。'+json.dumps(data,ensure_ascii=False)+policy},{'role':'user','content':design['design']}]
 tools=[{'type':'function','function':{'name':'plan_suggest','description':desc,'parameters':schema}}]
 data=dict(model='deepseek-flash',messages=msg,tools=tools,stream=False)
 return source,data,check
def trial(variant,index):
 before_cutoff()
 source,request,check=prepare(variant)
 tag=variant+'-%02d'%index;folder=D/'plan-tests'/tag;folder.mkdir(parents=True)
 data=json.dumps(request,ensure_ascii=False).encode()
 put(folder/'start.json',dict(start=now(),variant=variant,source=sha(source),request_hash=hashlib.sha256(data).hexdigest(),prompt_hash=read(W/'s3-prompt-provenance.json')['design_sha256'],type='isolated_live_proposal_only'))
 h=credential()
 req=urllib.request.Request('https://api.deepseek.com/v1/chat/completions',data=data,headers={'Content-Type':'application/json','Authorization':'Bearer '+h})
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
 beg=time.monotonic();result=dict(tag=tag,ok=False)
 try:
  with op.open(req,timeout=65)as res:
   doc=json.load(res);result['http']=res.status
  result.update(response_id=doc.get('id'),returned_model=doc.get('model'),tokens=doc.get('usage',{}).get('total_tokens'))
  msg=doc['choices'][0]['message'];calls=msg.get('tool_calls') or []
  result['tools']=len(calls)
  if len(calls)==1 and calls[0]['function']['name']=='plan_suggest':
   arg=json.loads(calls[0]['function']['arguments'])
   tasks=arg.get('tasks',[]);scope=arg.get('approved_scope',{})
   evidence=check['proposal_record'](dict(id=tag,conversation_id=tag,status='ready',revision=1,structured_plan=arg,approved_scope=scope))
   valid=bool(arg.get('goal') and arg.get('summary') and tasks and all(t.get('goal')and t.get('required_role')in ['robot','developer','map','monitor']for t in tasks) and any(t.get('required_role')=='robot'for t in tasks))
   result.update(refs={k:evidence[k] for k in ('robot_ref','object_ref','slot_ref','crossed_entity_roles')},digest=evidence['payload_sha256'],tasks=len(tasks),valid_structure=valid,scope_slot=check['SLOT'] in scope.get('regions',[]),scope_object=check['BOX'] in scope.get('objects',[]),scope_robot=check['ROBOT'] in scope.get('robot_ids',[]))
   result['ok']=valid and all(evidence[k]for k in ['robot_ref','object_ref','slot_ref'])and not evidence['crossed_entity_roles']
 except urllib.error.HTTPError as e:result.update(http=e.code,error='HTTPError')
 except Exception as e:result['error']=type(e).__name__
 result.update(elapsed=round(time.monotonic()-beg,3),end=now());put(folder/'result.json',result)
 print(tag,{k:y for k,y in result.items()if k not in ('digest','response_id')},flush=True)
 return result
if __name__=='__main__':trial(sys.argv[1],int(sys.argv[2]))
