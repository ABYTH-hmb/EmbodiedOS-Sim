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


X=C/'s4-242';F=C/'s4-238'
def put(p,x):
 compile(x,str(p),'exec')
 if p.exists():assert p.read_text()==x
 else:p.write_text(x)
a=(C/'s4-215/register.py').read_text()
a=a.replace('215','242').replace('211','238').replace('203','238').replace('nl195','nl236').replace('failure-r4','failure-r2').replace('armed238.json','armed.json').replace("len(r['records'])==3","len(r['records'])==1").replace('if i<=3:', 'if i<=1:').replace("book['runs'][3]", "book['runs'][1]").replace("ticket['n']==4","ticket['n']==2").replace('r4_failed','r2_failed').replace("pair=4,reason='motion_frame_upper_2182ms'","pair=2,reason='final_safety_age_upper_1501ms_reobserved_extra_commands'").replace("failed_attempts=r['failed_attempts']+","failed_attempts=").replace('  put(D/\'failure-r3.json\',read(P/\'chain-v238a/failure-r3.json\'))\n','').replace("D/'failure-r3.json',",'')
a=a.replace("   text=route(old.read_text())","   text=route(old.read_text()).replace('v242a-reviewed.json','v238a-reviewed.json')").replace("  text=route(old.read_text())\n","  text=route(old.read_text()).replace('v242a-reviewed.json','v238a-reviewed.json')\n")
a=a.replace("  if old.name=='check238.py':",'''  if old.name=='audit_pair.py':
   text=change(text,"exec(compile(wire,'archived-wire-92.py','exec'))", """# An initial frame pass is not a dispatch. Never credit a missing receipt.
assert wire.count("and g['runtime_ack']")==1
wire=wire.replace("and g['runtime_ack']", "and g.get('runtime_ack') is True, 'strict paired motion requires actual dispatch acknowledgement; check final geometry and hold'")
exec(compile(wire,'archived-wire-92.py','exec'))""")
  if old.name=='check238.py':''')
assert 'failure-r3'not in a and a.count('v238a-reviewed.json')==1
put(X/'register.py',a)
b=(F/'run238.py').read_text()
for f in ('chain-v238a','run238.py','observer238.py','check238.py','armed.json','s4-238-%','supplement238',"series='v238a'"):
 b=b.replace(f,('armed242.json' if f=='armed.json' else f.replace('238','242')))
b=b.replace("arm==read(O/'registration.json')","arm==read(C/'s4-242/registration.json')").replace("  for r in st['chain238a']['records']:publish(r)","""  for r in st['chain238a']['records']:
   assert r['passed']and sha(B/r['directory']/'v238a-reviewed.json')==r['review_sha'] and read(O/('S4-pair-%02d.json'%r['pair']))==r""")
put(X/'run242.py',b)
print('compiled')
