import ast,threading,http.client,json,urllib.parse
from types import SimpleNamespace
from unittest.mock import patch

def check(text):
    tree=ast.parse(text)
    code=next(v for v in tree.body if isinstance(v,ast.ClassDef) and v.name=='_LocateLink')
    scope=dict(urllib=urllib,json=json,BackendUnavailable=RuntimeError,BackendRequestError=RuntimeError,GenerationMismatch=RuntimeError)
    exec(compile(ast.Module(body=[code],type_ignores=[]),'<locate>','exec'),scope)
    loc=scope['_LocateLink']
    b=SimpleNamespace(robot_id='r',_scene_instance_id='s',endpoint='http://localhost:18036',timeout_seconds=10,_robot_path=lambda *a:'/d')
    p='/api/v1/scene-instances/s/snapshot'
    d='/d?motion_generation=2&motion_command=i%3Alocate'
    class Conn:
        def __init__(self,*args,**kwargs):self.sock=object();self.rows=[]
        def request(self,met,path,**kw):self.rows.append((met,path))
        def getresponse(self):
            content=b'{"instance_id":"s","generation":2}'if len(self.rows)==1 else b'fixture'
            return SimpleNamespace(status=200,read=lambda:content,will_close=False)
    cases=[]
    with patch.object(http.client,'HTTPConnection',Conn):
        for case in ('success','scene','command','generation','endpoint','socket','closed','thread','extra','broken'):
            link=loc(b,'i')
            conn=link.connection
            try:
                link.fetch(b,p if case!='scene' else '/invalid')
                if case=='thread':link.tid+=1
                if case=='closed':conn.sock=None
                if case=='socket':conn.sock=object()
                if case=='broken':conn.getresponse=lambda:(_ for _ in ()).throw(ConnectionError())
                path=dict(command=d.replace('i%3A','x%3A'),generation=d.replace('=2','=3'),endpoint='/x'+d).get(case,d)
                assert link.fetch(b,path)[1]==b'fixture'
                if case=='extra':link.fetch(b,path)
                assert case=='success' and [r['reused']for r in link.trace['requests']]==[False,True]
            except RuntimeError:
                assert case!='success'
            assert len(conn.rows)==(2 if case in ('success','extra','broken')else 0 if case=='scene' else 1)
            assert all(r[0]=='GET' for r in conn.rows)
            cases.append(case)
    return cases
