import ast,zlib,hashlib
from time import monotonic_ns
from types import SimpleNamespace

def extract(src,fn):
    a=next(a for a in ast.parse(src).body if isinstance(a,ast.FunctionDef) and a.name==fn)
    scope=dict(monotonic_ns=monotonic_ns)
    exec(compile(ast.Module(body=[a],type_ignores=[]),'<codec-test>','exec'),scope)
    return scope[fn]

def check(h,g):
    enc=extract(h,'compress_observation')
    dec=extract(g,'unpack_observation')
    sizes=[]
    for data in (b'{}',bytes(range(256))*120,b'{"frames":[{"sequence":1},{"sequence":2}],"snapshot":{}}',bytes(hashlib.sha256(str(n).encode()).digest()[0] for n in range(27000))):
        a=enc(SimpleNamespace(body=data,headers={}))
        plain,proof=dec(a,a.body)
        assert plain==data and proof["raw_bytes"]==len(data) and proof['digest']==hashlib.sha256(data).hexdigest()
        sizes.append([len(data),len(a.body)])
    failed=0
    for wire,field,val in [(a.body[:-1],"Content-Length",str(len(a.body)-1)),(a.body+b'X',"Content-Length",str(len(a.body)+1)),(a.body,"X-Pair-Size","2"),(a.body,"X-Pair-Size",str(len(plain)+1)),(a.body,"X-Pair-Digest","0"*64),(a.body,"Content-Encoding","gzip"),(a.body,"Content-Length","0"),(a.body,"X-Pair-Size",str(17*1024**2)),(a.body[:3]+b'x'+a.body[4:],"X-Pair-Digest",a.headers["X-Pair-Digest"])]:
        r=SimpleNamespace(headers=dict(a.headers,**{field:val}))
        try:dec(r,wire)
        except (ValueError,zlib.error):failed+=1
        else:raise AssertionError('invalid frame accepted')
    assert failed==9
    return dict(roundtrips=sizes,rejected=failed)
