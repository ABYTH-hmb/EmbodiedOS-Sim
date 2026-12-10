"""Private OFFLINE Pilot observation-source model for a frozen SQLite db.
Scoped RpcSkillContext peer. It has no runtime/action transport and is not a live provider.
"""
from pathlib import Path
import hashlib,json,sqlite3
from opt1_checkpoint_receipt import inspect,digest
class ForensicScopeError(RuntimeError):pass
class FrozenJournalPeer:
 def __init__(self,database,execution,robot,ref,revision,plan,attempt):
  self.path=Path(database).resolve(strict=True);self.binding=execution,robot,ref,revision,plan,attempt
  self.answer_count=0;self.call_count=0
 def call(self,method,params):
  e,r,ref,rev,plan,attempt=self.binding
  if method!='observation.get' or params!={'execution_id':e,'observation_ref':ref}:raise ForensicScopeError('historical observation lookup only')
  self.call_count+=1
  # Strictly frozen offline snapshot: no active DB/WAL; pin both file identity and data during verification.
  def sig():
   st=self.path.stat()
   with self.path.open('rb') as f:
    h=hashlib.sha256()
    for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
   return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,h.hexdigest()
  old=sig();rec=inspect(self.path,*self.binding)
  if rec['code']!='HISTORICAL_RECEIPT_ONLY':return None
  key='grasp:observe:%d:%d'%(plan,attempt);c=sqlite3.connect(self.path.as_uri()+'?mode=ro&immutable=1',uri=True)
  try:
   c.execute('pragma query_only=on');c.execute('begin');matches=[]
   for aid,body in c.execute('select id,body from pilot_action_journal where skill_execution_id=? and action_key=?',(e,key)):
    if digest([e,r,key,aid,ref,rev,plan,attempt])!=rec['binding_sha256']:continue
    for o in json.loads(body).get('Observations') or []:
     if o.get('id')==ref and digest(o)==rec['observation_sha256']:matches.append(o)
  finally:c.close()
  if len(matches)!=1 or sig()!=old:return None
  self.answer_count+=1;return matches[0]
 def send_notification(self,method,params):raise ForensicScopeError('no state mutation; history lookup only')
