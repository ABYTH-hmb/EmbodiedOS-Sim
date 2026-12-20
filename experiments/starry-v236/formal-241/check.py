from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
m=runpy.run_path(str(D/'matrix.py'))
w=runpy.run_path(str(D/'start.py'))
stops=runpy.run_path(str(D/'stops.py'))
def rejects(fn,*args):
 try:fn(*args)
 except (AssertionError,KeyError,FileNotFoundError):return
 raise RuntimeError('unexpected acceptance')
def test():
 m['test']();a=m['matrix']()
 assert w['choose'](a,{})[0]['id']=='stop-empty-001'
 assert w['choose'](a,{t['id']:True for t in a['slots'] if t['stage']=='stop-empty'})[0]['id']=='stop-loaded-001'
 assert w['choose'](a,{t['id']:True for t in a['slots']})==(None,None)
 z=m['read'](m['P']/'state.json')
 for stage,key,slot in [('stop-empty','stop133',0),('stop-loaded','loaded134',10)]:
  old=z[key]['records'][1]
  rejects(stops['validate'],stage,{key: z[key]})
  t=a['slots'][slot]
  oldreceipt=dict(seal="test",slot=t['id'],kernel=z['core132a']['kernel'],resources=dict(a['resources'],vcpu=1),directory=old['directory'],formal=True,verified=True,released=True)
  rejects(m['reviewed'],a,t,oldreceipt,'test')
  rejects(m['reviewed'],a,t,dict(oldreceipt,kernel=a['kernel'],resources=a['resources'],formal=False),'test')
  rejects(m['reviewed'],a,t,dict(oldreceipt,kernel=a['kernel'],resources=a['resources'],released=False),'test')
  assert t['refs'][0][1]==1
 if not all(w['preconditions']().values()):rejects(w['qualification'])
 print('stage order, incomplete regression, missing releases, wrong kernel and qualification exclusions checked')
if __name__=='__main__':test()
