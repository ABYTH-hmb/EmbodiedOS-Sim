"""Exercise the production motion_frame method on success and exception paths without changing the local process priority."""
import ast,os,threading,time
from unittest.mock import patch
def exercise(path):
    unit=ast.parse(path.read_text())
    m,=[n for n in ast.walk(unit) if isinstance(n,ast.FunctionDef) and n.name=='motion_frame']
    class Scope:
        def get(self):
            return self.task,'ref'
    class Channel:
        prepared=True
        receipt='receipt'
        class connection:
            sock=True
        def request(self,method,path,data,headers,**kwargs):
            assert method=='GET' and path=='/depth' and data is None
            assert headers=={'X-Clearance-Receipt':self.receipt}
            self.at=self.nice
            self.calls+=1
            if self.error:raise TimeoutError
            return 200,b'original'
        def change(self,kind,pid,value):
            assert kind==os.PRIO_PROCESS and pid==0
            self.nice=value
            self.history.append(value)
    scope=Scope()
    ns=dict(SCOPE=scope,monotonic_ns=time.monotonic_ns,BackendUnavailable=RuntimeError)
    exec(compile(ast.Module(body=[m],type_ignores=[]),str(path),'exec'),ns)
    for scope.task in ('MoveEndEffector','Release','CloseUntilContact','FollowRoute','SetOpening','MoveToPosture'):
        for error in (True,False):
            c=Channel()
            c.nice=0;c.error=error;c.history=[];c.calls=0
            with patch.object(os,'getpriority',lambda *a:c.nice),patch.object(os,'setpriority',c.change):
                try:
                    assert ns['motion_frame'](c,'/depth')==(200,b'original') and not error
                except TimeoutError:
                    assert error
            expected=scope.task in ('MoveEndEffector','Release','CloseUntilContact')
            assert c.history==([-5,0] if expected else [])
            assert c.calls==1 and c.at==(-5 if expected else 0) and c.nice==0
            if expected:
                z=c.close_wire
                assert z['tid']==z['end_tid'] and (z['before'],z['during'],z['after'])==(0,-5,0)
    return 12
