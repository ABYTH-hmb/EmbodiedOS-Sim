from pathlib import Path
from fastapi.responses import Response
import asyncio, hashlib, json, os, runpy, sys, tempfile
Frame=runpy.run_path(sys.argv[1])['JointFrameResponse']
async def test(size,abort=False):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'timing'
        os.environ['EMBODIED_JOINT_FRAME_TIMING']=str(path)
        buf=os.urandom(size)
        args=dict(content=buf,media_type='image/png',headers={'X-Semantic-Sequence':'706'})
        ref=Response(**args)
        frame=Frame("test-motion",706,**args)
        messages=[]
        async def sink(m):
            if abort and len(messages)==2:raise ConnectionResetError
            messages.append(m)
        try:
            await frame({},None,sink)
            assert not abort
        except ConnectionResetError:
            assert abort and not path.exists()and len(messages)==2
            return
        assert messages[0]['headers']==ref.raw_headers and messages[0]['status']==200
        assert all(x['more_body']for x in messages[1:-1])and not messages[-1]['more_body']
        assert b''.join(x['body']for x in messages[1:])==buf
        record=json.loads(path.read_text())
        assert record['sha256']==hashlib.sha256(buf).hexdigest()
        assert sum(i[1]for i in record['pieces'])==size
        assert len(record['pieces'])==(size+4095)//4096
        assert all(0<i[1]<=4096 and i[2]<=i[3]for i in record['pieces'])
        assert all(b[2]>a[3] for a,b in zip(record['pieces'],record['pieces'][1:]))
for n in (0,1,4095,4096,4097,8192,35748,36647):
    asyncio.run(test(n))
asyncio.run(test(35748,True))
print('9 tests passed')
