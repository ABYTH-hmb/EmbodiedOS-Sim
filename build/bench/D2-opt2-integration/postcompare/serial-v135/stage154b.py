from pathlib import Path
import os,sys,runpy,json,contextlib,fcntl,re
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;B=W.parent;S=Path('scripts/bench');Q=W/'ce-validation'
orig=R/'blocks';F=R/'blocks154';D=R/'audit154';v=R/'ready/ambiguity.json';runner=R/'blocks154.py'
m=runpy.run_path(str(R/'relay142.py'));z=m['load']();sha=m['sha'];put=m['put'];read=m['read']
def once(p,text):
 if p.suffix=='.py':compile(text,str(p),'exec')
 if not p.exists():
  with p.open('x')as f:f.write(text)
 assert p.read_text()==text
def stage():
 assert sha(v)=='534b61e4d2ba0999e3fe73bd5b987503ed1cd467763081c9a96f60b61b2f6da1'
 cfg=read(v);assert cfg['runner']==str(R/'blocks153.py')and all(sha(k)==d for k,d in cfg['files'].items())
 c=S/'qemu_https_mss.c'
 assert sha(c)=='707bfcd5435bed6ddc6aedcf75372ad69d0ba6ccab6ac19cd0319befd53d328c'
 lib=read(B/'D2-formal-pilotdrop-v1-v152a-opt12-cycles-r1/https-mss.json')
 assert lib['source']==sha(c) and lib['bytes']==1200 and lib['library']=='86fd563f1c4e9b347215ad0c082a5b5e0ae43fcffc590c9f6fe0e077d33f6201'
 F.mkdir(mode=0o700,exist_ok=True)
 once(F/'created.txt',(F/'created.txt').read_text()if(F/'created.txt').exists()else m['now']())
 created=(F/'created.txt').read_text()
 inv={};manifest=read(orig/'manifest.json')
 for dst,info in manifest.items():
  path=Path(info['path']);assert sha(path)==info['digest']==sha(dst)
  target=Path(dst.replace('v136e','v154a'));assert not target.exists()
  tmp=F/target.name
  src=path.read_text().replace('v136e','v154a').replace('blocks136','blocks154')
  if path.suffix=='.json':
   q=json.loads(src)
   if 'block-order' in path.name:q['runs']=[b for b in q['runs'] if not b['formal']]
   else:q['registered']=created
   for r in q['runs']:r['registered']=created
   src=json.dumps(q,ensure_ascii=False,indent=1)
  if path.name.endswith('_clock.py'):
   # Same registered HTTPS transport as the complete F2 cohort. No other sockets, budget or polling change.
   pos=src.index('if measurement and spec.get("https_mss") is not None:')
   end=src.index("with (out/'physics.log')",pos)
   frag=src[pos:end]
   frag=frag.replace('if measurement and spec.get("https_mss") is not None:',"if route_block_only and not job['formal']:")
   frag=frag.replace('    assert measurement in ("carry","pilotdrop") and spec["https_mss"]==1200 and spec["formal"]==formal_carry',"    assert job['parent']==tag and tag.startswith('D2-qual-s4-') and job['ability'] in ('CaptureRGBD','GenerateCandidates')")
   frag=frag.replace('spec["https_mss_source_sha256"]',repr(lib['source'])).replace('    boot_env["EMBODIED_TEST_HTTPS_MSS"]', "    assert sha(library)=="+repr(lib['library'])+"\n    boot_env[\"EMBODIED_TEST_HTTPS_MSS\"]")
   assert 'spec[' not in frag and repr(lib['library'])in frag and repr(lib['source'])in frag
   src=src[:pos]+frag+src[end:]
  once(tmp,src)
  inv[str(target)]=dict(path=str(tmp),digest=sha(tmp))
 assert len(inv)==6
 once(F/'manifest.json',json.dumps(inv,indent=1))
 src=(R/'blocks153.py').read_text().replace("F=R/'blocks'","F=R/'blocks154'").replace("stages=['ambiguity','abilities-s4']","stages=['ambiguity']").replace("job=read(F/'supplement.json')","job=None")
 src=''.join(x for x in src.splitlines(keepends=True)if not x.startswith(' inv[str(W/'))
 src=src.replace('v136e','v154a').replace('blocks136','blocks154')
 src=src.replace(" if b:assert start['ability']==b['ability']", """ if b:assert start['ability']==b['ability']
 assert read(t/'https-mss.json')==read(B/'D2-formal-pilotdrop-v1-v152a-opt12-cycles-r1/https-mss.json')""")
 assert 'blocks154' in src and "stages=['ambiguity']"in src and 'https-mss.json'in src
 once(runner,src)
 obj=runpy.run_path(str(runner));assert obj['install']()==inv
 groups={};old=runpy.run_path(str(R/'blocks153.py'))
 for n in range(1,11):
  slot,b,e=obj['select']('ambiguity',n);name,cmd=obj['command'](b);groups.setdefault(name,[]).append(n)
  oslot,ob,oe=old['select']('ambiguity',n)
  assert oslot==slot and oe['order']==e['order'] and name==e['parent']==oe['parent'].replace('v136e','v154a')
  assert all(ob[k]==b[k]for k in ob.keys()-{'registered','parent','directory'})
  assert all(oe[k]==e[k]for k in oe.keys()-{'registered','parent','directory'})
  assert all(not p.exists()for p in [B/name,B/b['directory'],B/e['directory'],Path('/tmp')/('eos-'+name[3:]),F/(name+'.log')])
 assert list(map(len,groups.values()))==[2,5,3]
 cfg['runner']=str(runner)
 for f in [runner,F/'manifest.json',c,R/'stage154b.py']+[Path(v['path']) for v in inv.values()]:cfg['files'][str(f)]=sha(f)
 once(F/'ready.json',json.dumps(cfg,indent=1,ensure_ascii=False))
 print('F4 version',sha(F/'ready.json'),groups)
if __name__=='__main__':
 os.umask(0o077);stage()
