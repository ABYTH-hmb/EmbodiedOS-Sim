"""One locked, append-only native stop experiment. Never enters the formal matrix."""
import fcntl,sys,os,json,argparse
from contextlib import ExitStack
from pathlib import Path
import run_matched_empty_stop_v11 as f
from run_formal_motion import read,sha,persist,replace,stamp,full_lock
import stage_stop_writer_time_v73 as variant

W=f.W
P=W/'postcompare'
SNAP=P/'baseline-ed50f4d'
STATE=P/'state.json'
MATRIX=W/'formal-matrix.json'
REF='d3c411d79a85c0e12027a4b9bf1a6b58108b2eb7a5ef7e08adc82e1525163944'
def configure(tag,n):
    assert tag.isalnum() and tag=='v75a' and n==1
    out=P/('stop-'+tag)
    out.mkdir(mode=0o700,exist_ok=True)
    f.OUT=out
    f.STATE=out/'last.json'
    f.ORDER=W/('postcompare-empty-stop-order-'+tag+'.json')
    f.PROTOCOL='postcompare-empty-stop-'+tag
    f.pair_stage=variant
    if f.ORDER.exists():
        return read(f.ORDER)['qualification'][n-1]
    assert n==1
    version=variant.verify(W,'joint',read(f.Q/'stop-atomic-v1/joint/seal.json'))
    src=read(W/'matched-empty-stop-order-v11.json')['qualification'][1]
    assert src['group']=='Opt1+Opt2' and src['side']=='joint' and not src['formal']
    assert all(sha(Path(k))==v for k,v in src['source_sha256'].items())
    def adapt(kind):
        z=(W/('empty_stop_v11_'+kind+'.py')).read_text()
        z=z.replace('emptystop-v11-', 'emptystop-'+tag+'-').replace('matched-empty-stop-v11',f.PROTOCOL)
        if kind=='clock':
            z=f.one(z,'assert 1<=n<=10 if is_formal else n==1','assert not is_formal and 1<=n<=10')
            z=f.one(z,'matched-empty-stop-order-v11.json',f.ORDER.name)
            z=f.one(z,'from stage_stop_wire_v11 import verify as check_pair','from '+variant.__name__+' import verify as check_pair')
            z=f.one(z,'empty_stop_v11_prepare.py','postcompare_'+tag+'_prepare.py')
            z=f.one(z,"str(bench/'D2-hwaccel-verification/run_live.py')","str(w/'postcompare/loaded-v74a/run_live_v74.py')")
        return f.create(W/('postcompare_'+tag+'_'+kind+'.py'),z)
    clock,prep=adapt('clock'),adapt('prepare')
    hashes=dict(src['source_sha256'])
    for p in (clock,prep,Path(variant.__file__).resolve(),Path(__file__).resolve()):
        hashes[str(p)]=sha(p)
    snapshot=P/'loaded-v74a'
    assert sha(snapshot/'audit.json')==read(STATE)['clock_probe']['sha256']
    for z in (snapshot/'run_live_v74.py',snapshot/'democtl-v74.sh',snapshot/'cpuid.json',snapshot/'audit.json',
              P/'validate_v75a.py', Path(__file__).resolve().parent/'stage_invariant_tsc_v74.py'):
        hashes[str(z.resolve())]=sha(z)
    rows=[]
    probe=Path(__file__).resolve().parent/'observe_studio_handoff_v75.py'
    hashes[str(probe)]=sha(probe)
    for j in range(1,2):
        row=dict(src,index=j,group_round=j,directory='D2-qual-emptystop-'+tag+'-opt12-cycles-r'+str(j),
                 registered=stamp(),baseline=REF,protocol=f.PROTOCOL,prior=src['directory'],
                 clock=str(clock),source_sha256=hashes,seed_image=version['top_sha256'],
                 stop_variant=variant.REV,formal=False,qualification_only=True)
        assert not any(p.exists() for p in f.paths(row))
        rows.append(row)
    persist(f.ORDER,dict(qualification=rows,runs=[],formal=False,baseline=REF,version=variant.REV))
    return rows[0]

def main():
    assert __debug__
    ap=argparse.ArgumentParser()
    ap.add_argument('tag')
    ap.add_argument('n',type=int)
    ap.add_argument('--audit',action='store_true')
    a=ap.parse_args()
    os.umask(0o077)
    with ExitStack() as scope:
        fcntl.flock(scope.enter_context((P/'postcompare.lock').open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
        full_lock(scope)
        fcntl.flock(scope.enter_context((f.Q/'reviews/matched-pilot-drop-v1/pilot-drop-section.lock').open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert sha(MATRIX)==REF==sha(SNAP/'formal-matrix.json')
        before=sha(W/'matched-empty-stop-state.json')
        st=read(STATE)
        assert st['candidate']['tag']==a.tag and st['clock_probe']['phase']=='passed_reviewed'
        assert sha(P/'validate_v75a.py')==st['candidate']['validation_sha256']
        row=configure(a.tag,a.n)
        assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
        assert sha(f.ORDER)==st['candidate']['order_sha256']
        assert not row['formal'] and row['baseline']==REF and row['group_round']==a.n
        p,job,receipt,done=f.paths(row)
        assert not done.exists()
        if a.n>1:
            prev=f.OUT/('check-%02d.json'%(a.n-1))
            assert read(prev)['passed'] and read(prev)['paired'] and read(prev)['phase']=='verified'
        if a.audit:
            assert job.exists() and receipt.exists() and not (p/'result.json').exists()
        else:
            assert not st.get('current_trial') and not any(q.exists() for q in (p,job,receipt))
            st.update(stage='first_stop_optimization',updated=stamp(),status='running',current_trial=row['directory'],
                      next_step='等待原生终态与审计，已提交的试次不得重发。')
            replace(STATE,st)
            print('launch',p.name,flush=True)
            f.execute(row)
        rec=f.review(row)
        assert sha(MATRIX)==REF and before==sha(W/'matched-empty-stop-state.json')
        t=read(p/'result.json')
        d=t['ms_from_pilot_entry']
        assert rec['execution']==t['execution'] and not t['formal']
        assert all(t['execution']!=x.get('execution')for c in read(MATRIX)['formal_cells']for x in c['trials'])
        record=dict(directory=p.name,execution=t['execution'],review=rec['review'],sha256=sha(p/'result.json'),
                    paired=rec['paired'],passed=rec['passed'],stop_mm=rec['stop_mm'],hold_mm=rec['hold_mm'],
                    effect_ms=t['request_to_effect_ms'],ack_ms=t['ack_ms'],handoff_ms=d['worker_wake']-d['worker_queued'],
                    transport_ms=d['worker_received']-d['requestWritten'],checks=rec['checks'],
                    time=stamp(),version=variant.REV)
        st['trials'].append(record)
        st.update(status='reviewed',current_trial=None,updated=stamp(),next_step='先读本次轨迹、命令编号、计时与核验项，未达标先定位再单项修改。通过且链路完整才启动同版本下一轮。')
        replace(STATE,st)
        print(json.dumps(record,ensure_ascii=False),flush=True)
if __name__=='__main__':
    main()
