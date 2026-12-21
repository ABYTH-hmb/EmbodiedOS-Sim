"""Check the immutable controller inventory in one process. Does not launch any trial."""
import runpy,sys,hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parent
def main():
 assert __debug__ and not(D.parent/'已锁版.json').exists()
 specs=list((D/'ready').glob('*.json'))
 files={D/'matrix.py',D/'matrix.json',D/'start.py',D/'stops.py',D/'adapters.py',*specs}
 for p in specs:
  v=json.loads(p.read_bytes())
  files.add(D/v['runner'])
  files.update(Path(f)for f in v['files'])
 def digest(p):
  return hashlib.sha256(p.read_bytes()).hexdigest()
 snapshot={p:digest(p)for p in files}
 ctl=runpy.run_path(str(D/'start.py'))
 assert ctl['matrix']()==ctl['read'](D/'matrix.json')
 assert not all(ctl['preconditions']().values()) or not (D.parent/'已锁版.json').exists()
 # This isolated in-memory check is the only caller that uses the read-only snapshot.
 def checked(k):
  p=Path(k)
  if p in snapshot:return snapshot[p]
  return digest(p)
 ctl['choose'].__globals__['sha']=checked
 import types
 inv=runpy.run_path(str(D/'adapters.py'))
 inv['update'].__globals__['runpy']=types.SimpleNamespace(run_path=lambda path:ctl if Path(path)==D/'start.py' else runpy.run_path(path))
 inv['update']()
 assert set(specs)==set((D/'ready').glob('*.json'))
 assert all(digest(p)==h for p,h in snapshot.items())
 info=ctl['read'](D/'static-status.json')
 assert info['ready_stages']==15 and info['directories']==267 and info['decisions']==705 and not info['remaining']
 print(len(snapshot),'distinct inventory files rechecked, no formal scoring')
if __name__=='__main__':main()
