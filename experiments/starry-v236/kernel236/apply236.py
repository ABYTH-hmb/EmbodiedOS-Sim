from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')


import difflib,fcntl,shutil,subprocess as sp
old=C/'kernel234';O=C/'kernel236';T=W/'multicore-194/tgoskits'
def one(s,x,y):
 assert s.count(x)==1,x
 return s.replace(x,y)


with (R/'owner.lock').open('a')as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 s=read(P/'state.json')
 assert not s['current_trial'] and s['parallel98']['tag']=='v234q' and s['parallel98']['phase']=='reviewed'
 assert not (C/'已锁版.json').exists() and not (C/'PAUSE').exists() and dt.datetime.now()<dt.datetime(2026,12,20,16,30)
 assert not (O/'change.json').exists() and not (O/'build').exists()
 orig=read(old/'change.json')
 assert all(sha(T/f)==sha(old/'src'/f)==h for f,h in orig['after'].items())
 after={};diff=[];delta=[];before=dict(orig['before'])

 for name in before:
  p=O/'src'/name;p.parent.mkdir(parents=True,exist_ok=True)
  x=(T/name).read_text();y=x
  if name.endswith('/registry.rs'):
   y=one(y,'pub(crate) const SENSOR_BATCH: usize = 7;', '''pub(crate) const SENSOR_BATCH: usize = 15;
pub(crate) static PF_LARGE: AtomicU64 = AtomicU64::new(0);''')
   y=one(y,'pub(crate) fn sensor_write_fault(tid: u64, page: usize) -> bool {','pub(crate) fn sensor_write_fault(tid: u64, page: usize) -> Option<usize> {')
   first=y.index('pub(crate) fn sensor_write_fault');end=y.index('pub(crate) fn sensor_map_result')
   part=y[first:end].replace('return false;','return None;')
   part=one(part,'''    if !(adjacent || continued) || entry.remaining_pages < SENSOR_BATCH {''','''    if !(adjacent || continued) || entry.remaining_pages == 0 {''')
   part=one(part,'    entry.remaining_pages-=SENSOR_BATCH;', '''    // Keep the original short run for a new stream. Only grow the
    // window after it crossed a full mapped region. Bound each reservation.
    let count = entry.remaining_pages.min(if continued { SENSOR_BATCH } else { 7 });
    entry.remaining_pages -= count;''')
   part=one(part,'    ax_alloc::global_allocator().available_bytes()>ax_runtime::hal::mem::total_ram_size()/4','    (ax_alloc::global_allocator().available_bytes()>ax_runtime::hal::mem::total_ram_size()/4).then_some(count)')
   y=y[:first]+part+y[end:]
   y=one(y,'        PF_MAPS.fetch_add(1,Ordering::Relaxed);','''        if pages > 7 {
            PF_LARGE.fetch_add(1, Ordering::Relaxed);
        }
        PF_MAPS.fetch_add(1,Ordering::Relaxed);''')
   y=one(y,'[[AtomicU64; 14]; 4]', '[[AtomicU64; 16]; 4]')
   y=one(y,'AtomicU64::new(0)}; 14]', 'AtomicU64::new(0)}; 16]')
   y=one(y,'        PF_THROTTLES.fetch_add(b.cbs_exhaustions.saturating_sub(overruns), Ordering::Relaxed);','''        let waits = b.cbs_exhaustions.saturating_sub(overruns);
        PF_THROTTLES.fetch_add(waits, Ordering::Relaxed);
        DIAG[i][14].fetch_add(waits, Ordering::Relaxed);
        DIAG[i][15].fetch_max(wall, Ordering::Relaxed);''')
  if name.endswith('/task/user.rs'):
   y=one(y,'&& crate::embodied::sched::registry::sensor_write_fault(', '&& let Some(count) = crate::embodied::sched::registry::sensor_write_fault(')
   y=one(y,'aspace.lock().prepare_sensor_neighbors(address);','aspace.lock().prepare_sensor_neighbors(address, count);')
  if name.endswith('/mm/aspace/mod.rs'):
   y=one(y,'fn prepare_sensor_neighbors(&mut self, address: VirtAddr) -> usize {','fn prepare_sensor_neighbors(&mut self, address: VirtAddr, count: usize) -> usize {')
   y=one(y,'        let Some(limit) = start.checked_add(SENSOR_BATCH * PAGE_SIZE_4K) else {','        let Some(limit) = start.checked_add(count.min(SENSOR_BATCH) * PAGE_SIZE_4K) else {')
  if name.endswith('/embodied.rs'):
   y=one(y,r'sc_pf_throttles {}\n"',r'sc_pf_throttles {}\nsc_pf_large {}\n"')
   marker='            registry::PF_THROTTLES.load(Ordering::Relaxed),'
   y=one(y,marker,marker+'\n            registry::PF_LARGE.load(Ordering::Relaxed),')
   y=one(y,'"fut_cpu","pf_gate"]','"fut_cpu","pf_gate","pf_waits","pf_max_ns"]')
  p.write_text(y)
  if y!=x:
   cmd=['rustfmt','--edition','2024','--config','skip_children=true','--emit','stdout',str(p)]
   z=sp.run(cmd,cwd=T,stdout=sp.PIPE,stderr=sp.PIPE)
   assert z.returncode==0,z.stderr.decode()[:300]
  for source,l in [((A/name).read_text(),diff),(x,delta)]:
   l.extend(difflib.unified_diff(source.splitlines(True),y.splitlines(True),fromfile='a/'+name,tofile='b/'+name))
  after[name]=sha(p)
 patch=O/'starry236.patch';patch.write_text(''.join(diff));(O/'from234.patch').write_text(''.join(delta))
 assert len([f for f in after if after[f]!=orig['after'].get(f)])==4
 build=(old/'build234.py').read_text().replace("old=C/'kernel231';O=C/'kernel234'","old=C/'kernel234';O=C/'kernel236'").replace("starry234.patch","starry236.patch").replace("b'sc_pf_continued'","b'sc_pf_large'")
 compile(build,'build236.py','exec');(O/'build236.py').write_text(build)
 for name in after:shutil.copyfile(O/'src'/name,T/name)
 save(O/'change.json',dict(before=before,after=after,patch=sha(patch),time=now(),source_tree=str(T),restored={},delta=sha(O/'from234.patch'),previous=orig['after']))
 print('diagnostic',O.name,len(delta),sha(patch)[:16])
