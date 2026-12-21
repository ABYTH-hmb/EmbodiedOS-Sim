"""Prepare an isolated, unapplied active-proposal read correction. Use no real host, credentials, submission or approval."""
from pathlib import Path
import hashlib,os,json,runpy,difflib,subprocess,http.client,types
R=Path(__file__).resolve().parent.relative_to(Path.cwd());D=R/'audit165';B=R.parent.parent.parent;f=Path('scripts/bench/common.py')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def once(p,t):
 if not p.exists():
  with p.open('x')as fp:fp.write(t)
 assert p.read_text()==t
def check():
 os.umask(0o077)
 assert __debug__ and sha(f)=='b5d42269f0a3467a45ea066480d0d943a299d072b13f61282b3842c9cc9b8555'
 c=json.loads((R/'accepted/single-idle-005.json').read_text());proof=B/c['directory']/c['proof']
 assert sha(proof)==c['digest']=='4796f7c4250e9fa962936f8bd294611217736d4d4776117c279d190f3561d30e'
 q=json.loads(proof.read_text())
 assert not q['passed']and q['failure']=='preapproval_read'and not q['executions']
 old=f.read_text();first='        ign_props = set(ignore_proposal_ids or ())'
 anchor='                body = self.api("GET", f"/api/v1/projects/{pid}/plan-proposals/active")'
 assert old.count(anchor)==1 and old.count(first)==1
 new=old.replace(first,first+'\n        retried_active_read = False')
 new=new.replace(anchor,'''                # One disconnected read per wait, no new instructions or approvals.
                path = f"/api/v1/projects/{pid}/plan-proposals/active"
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                read_deadline = min(deadline, time.monotonic() + self.timeout)
                try:
                    body = self.api("GET", path, timeout=min(remaining, self.timeout))
                except SemanticError as read_error:
                    if retried_active_read or not isinstance(read_error.__cause__, http.client.RemoteDisconnected):
                        raise
                    remaining = read_deadline - time.monotonic()
                    if remaining <= 0:
                        raise
                    retried_active_read = True
                    body = self.api("GET", path, timeout=remaining)
                if time.monotonic() >= read_deadline:
                    raise SemanticError("Active proposal response exceeded its read deadline")''')
 patch=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+str(f),tofile='b/'+str(f)))
 out=D/'active-read-v165.patch'
 once(out,patch)
 subprocess.run(['git','apply','--check',str(out)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 tests=[]
 def run(label,source,actions,expected,delays,expect_reads,ignore=(),pending=False):
  module=dict(__name__='offline',__file__=str(f))
  exec(compile(source,str(f),'exec'),module)
  cls=module['SemanticClient'];err=module['SemanticError'];now=[0.0]
  clock=types.SimpleNamespace(monotonic=lambda:now[0],sleep=lambda x:now.__setitem__(0,now[0]+x));module['time']=clock
  calls=[]
  def api(method,path,**kw):
   assert method=='GET'
   if '/interactions?'in path:return {'interactions':[{'id':'i'}]if pending else []}
   if '/runs?'in path:return {'runs':[]}
   assert path=='/api/v1/projects/example/plan-proposals/active'
   j=len(calls);calls.append(kw.get('timeout'))
   key=actions[j];now[0]+=delays[j]
   if key=='drop':raise err('connection dropped')from http.client.RemoteDisconnected('no response')
   if key=='timeout':raise err('timed out')from TimeoutError()
   if key=='404':raise err('HTTP 404')
   if key=='403':raise err('HTTP 403')
   return {'plan_proposal':{'id':key,'status':'ready'}}
  client=object.__new__(cls);client.api=api;client.resolve_project=lambda:'example';client.target='starry';client.timeout=360
  client.__class__.wait_ready_proposal_or_clarify.__globals__['time']=clock
  try:
   kind,val=client.wait_ready_proposal_or_clarify(timeout=300,ignore_proposal_ids=ignore)
   got=val['id'] if kind=='proposal'else kind
  except err as exc:got='error'
  assert got==expected and len(calls)==expect_reads,(label,got,len(calls))
  if label=='one_disconnect':assert calls==[300,290]
  tests.append(dict(case=label,observed=got,reads=len(calls)))
 run('original_disconnect',old,['drop'],'error',[10],1)
 run('healthy',new,['valid'],'valid',[1],1)
 run('one_disconnect',new,['drop','valid'],'valid',[10,1],2)
 run('two_disconnects',new,['drop','drop'],'error',[10,1],2)
 run('late_retry',new,['drop','valid'],'error',[10,291],2)
 run('spent_deadline',new,['drop'],'error',[300],1)
 run('timeout',new,['timeout'],'error',[1],1)
 run('permission',new,['403'],'error',[1],1)
 run('ignore_old_proposal',new,['drop','old','valid'],'valid',[1,1,1],3,('old',))
 run('no_reset',new,['drop','old','drop'],'error',[1,1,1],3,('old',))
 run('not_ready',new,['404','valid'],'valid',[1,1],2)
 run('pending_interaction',new,[],'interaction',[],0,pending=True)
 record=dict(proof=c['digest'],source=sha(f),patch=sha(out),offline=True,applied=False,tests=tests)
 once(D/'active-read-tests.json',json.dumps(record,indent=2,ensure_ascii=False))
 print('validated',len(tests),'unapplied',sha(out)[:12])
if __name__=='__main__':check()