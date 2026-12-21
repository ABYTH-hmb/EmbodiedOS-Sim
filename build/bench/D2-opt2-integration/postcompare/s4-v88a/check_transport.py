"""Exercise the new transport branch on a pre-acknowledged connection. No motion API."""
import os,ast,time,threading
from types import SimpleNamespace
from contextvars import ContextVar
from http.client import HTTPException
from time import thread_time_ns,monotonic_ns
SCOPE=ContextVar('scope')
def run(source,kind,fail=False):
 tree=ast.parse(source)
 cl=next(v for v in tree.body if isinstance(v,ast.ClassDef)and v.name=='ClearanceTransport')
 tree.body=[cl]
 box=globals().copy()
 exec(compile(tree,'<test>','exec'),box)
 events=[]
 class Response:
  status=200
  def read(self):
   events.append('read')
   if fail:raise OSError('synthetic disconnect')
   return b'x'*31203
 class Link:
  sock=object()
  def request(self,*args,**kw):events.append((args,kw))
  def getresponse(self):events.append('head');return Response()
 x=object.__new__(box['ClearanceTransport'])
 x.connection=Link();x.prepared=True;x.receipt='test';x.prefix='/socket'
 SCOPE.set((kind,'case'))
 nice=os.getpriority(os.PRIO_PROCESS,0)
 box['BackendUnavailable']=RuntimeError
 try:
  r,data=x.motion_frame('/motion')
  assert not fail and data==b'x'*31203
 except RuntimeError:
  assert fail
 assert os.getpriority(os.PRIO_PROCESS,0)==nice and len(events)==3
 return events,getattr(x,'route_wire',None)
def verify(old,new):
 for task in ['FollowRoute','SetOpening','MoveEndEffector','LiftHeldObject']:
  for fail in (True,False):
   a,base=run(old,task,fail)
   b,probe=run(new,task,fail)
   assert a==b and base is None
   if task=='FollowRoute':
    assert probe['tid']==probe['end_tid']==threading.get_native_id()
    assert ('body_ns' in probe)==(not fail)
    for names in [('begin','sent','headers','body','end'),('cpu0','sent_cpu','headers_cpu','body_cpu','cpu1')]:
     v=[probe[k+'_ns']for k in names if k+'_ns' in probe];assert v==sorted(v)
   else:assert probe is None
 return dict(cases=8,identical_requests=True,no_reconnect=True,priority_unchanged=True,fail_closed=True)
