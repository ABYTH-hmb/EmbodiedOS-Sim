from pathlib import Path
import json, os, sys, datetime, hashlib, fcntl, subprocess, traceback, re
from contextlib import ExitStack
WORK=Path('build/bench/D2-opt2-integration').resolve()
Q=WORK/'ce-validation'
SCRIPT=Path('scripts/bench').resolve()
BENCH=WORK.parent
PROTO="matched-motion-v1"
DEST=Q/'reviews'/PROTO
PROFILE='matched-cohort-v1'
def read(p):
    return json.loads(p.read_text())
def save(p,v):
    with p.open("x") as fh:
        json.dump(v,fh,indent=2,ensure_ascii=False)
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def stamp():
    return datetime.datetime.now().astimezone().isoformat()
def files():
    return [SCRIPT/f for f in ('native_matched_motion.py','run_matched_motion.py','native_navigation_measurement.py','native_measurement.py','exp_a_latency.py','exp_e_control_smoothness.py','common.py','audit_trajectory_clock.py','s4_studio_browser.py','s4_buffer_host.py','native_s4_matched_abilities.py','native_s4_design_chain.py','native_s4_route_block.py','audit_full_s4.py','s4_batch_guest.py','s4_cpu_guest.py','s4_buffer_guest.py','studio_host_power.py')]+[WORK/f for f in ('run_camera_clock.py','prepare_formal_live.py','motion_clock_v1.py','motion_prepare_v1.py')]
def render_stage():
    # Use a separate launcher to keep previous experiments reproducible against their pinned runner.
    base=WORK/'run_camera_clock.py'
    prep=WORK/'prepare_formal_live.py'
    assert sha(base)=='087db6f916ca002ddc9de5ee1eef3faf49d0053a6cff35e9c2f2e58c149e48f9'
    assert sha(prep)=='89cd39f999929f0939b54578571ee2c05b88857db0a5abae385847af0a71280f'
    launcher=base.read_text()
    def one(s,old,new):
        assert s.count(old)==1,old
        return s.replace(old,new)
    launcher=one(launcher,'if measurement:\n    assert measurement in',"""assert __debug__ and measurement=="motion" and not formal and not design_s4_chain and not design_idle
if measurement:
    assert measurement=="motion" or measurement in""")
    launcher=one(launcher,'versioned["navigation"]==(measurement in ("navigation",','versioned["navigation"]==(measurement in ("motion","navigation",')
    launcher=one(launcher,"run('prepare_formal_live.py',guest)","run('motion_prepare_v1.py',guest)")
    launcher=one(launcher,'        if formal_carry:\n            from run_matched_s4_carry import check','''        assert spec["protocol"]=="matched-motion-v1" and spec["profile"]=="matched-cohort-v1"
        assert spec["revision"]=="nav-v5" and spec["kind"]=="motion" and not spec["formal"]
        assert spec["load"] in ("idle","S4") and spec["design"] in ("A","E")
        if formal_carry:
            from run_matched_s4_carry import check''')
    prep_text=prep.read_text()
    prep_text=prep_text[:prep_text.index('if out.name.startswith(("D2-qual-expiry-"')]+'''assert out.name.startswith("D2-qual-motion-")
row=json.loads((Path(__file__).resolve().parent/"ce-validation/jobs"/(out.name+".json")).read_text())
assert row["directory"]==out.name and row["protocol"]=="matched-motion-v1" and not row["formal"]
record.pop("model")
record.update(formal=False,scenario=row["scenario"],experiment=row["design"],load=row["load"],strict_s4_requested=row["load"]=="S4",
              protocol=row["protocol"],box_in_chain=None)
with (out/"formal-start.json").open("x") as f:json.dump(record,f,indent=2)
'''
    for name,body in [('motion_clock_v1.py',launcher),('motion_prepare_v1.py',prep_text)]:
        fp=WORK/name
        compile(body,str(fp),'exec')
        if not fp.exists():
            with fp.open('x')as fout:fout.write(body)
        assert fp.read_text()==body
def run(group,design,load,idx):
    from run_live import qemu_pids
    from run_s4_priority import inherited_slot
    assert __debug__ and group in ('independent','joint') and design in ('A','E') and load in ('idle','S4') and idx>=1
    variant,baseline=('opt12-cycles',6) if group=='joint' else ('opt2-feedback',2)
    reference='D2-qual-navigation-'+variant+'-r'+str(baseline)
    prior=read(Q/'jobs'/(reference+'.json'))
    assert read(Q/'runs'/(reference+'.json'))['passed'] and prior['revision']=='nav-v5' and not prior['formal']
    name='D2-qual-motion-'+variant+'-r'+str(idx)
    trial=BENCH/name
    guest=Path('/tmp')/('eos-'+name[3:])
    job=Q/'jobs'/(name+'.json')
    receipt=Q/'runs'/job.name
    log=receipt.with_suffix('.log')
    state=DEST/job.name
    seed=read(Q/prior['revision']/group/'seal.json')
    pair=read(BENCH/read(WORK/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[group][3:])
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[group]
    assert seed['verified'] and seed['navigation'] and seed['kernel']==prior['kernel'] and seed['top_sha256']==prior['seed_image']
    assert (prior['solver_seconds'],prior['vcpu'],prior['mib'],prior['batch_size'])==(3,1,4096,24)
    hist=read(Q/'reviews'/'matched-navigation-control-history-v1.json')
    assert hist['target_per_group'][load][design]==10
    assert all(sha(Path(k))==v for k,v in hist['sources'].items())
    older=[t for t in hist['history'] if t['project']=='exp_'+design.lower() and t['load']==load]
    assert len(older)==3 and all(t['n']==10 and sha(BENCH/t['source'])==t['sha256'] for t in older)
    with ExitStack() as handles:
        for key in ('design-s4-chain-dispatch','s4-dispatch','formal-live-series','formal-live'):
            fcntl.flock(handles.enter_context((WORK/(key+'.lock')).open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert inherited_slot()==os.getpid() and not list(qemu_pids()) and not (Q/'priority.active').exists()
        assert all(not x.exists()for x in (guest,trial,job,receipt,log,state))
        matrix=read(WORK/'formal-matrix.json')
        assert matrix['profile']==PROFILE and all(c['missing']==0 for c in matrix['formal_cells'] if c['case']=='同客机连续两箱' and c['load']=='S4')
        cell,=[c for c in matrix['formal_cells'] if c['group']==prior['group'] and c['load']==load and c['case']==('单段导航' if design=='A' else '运动控制')]
        assert cell['target']==10 and cell['missing']==10 and not cell['trials']
        if load=='S4':
            archive=read(DEST/'idle-v1/index.json')
            assert len(archive['qualification'])==4
            for trial_id,digest in archive['qualification'].items():
                proof=DEST/(trial_id+'-reviewed.json')
                assert sha(proof)==digest and read(proof)['verified'] and not read(proof)['formal']
        render_stage()
        DEST.mkdir(exist_ok=True)
        sources={str(x.relative_to(Path.cwd())):sha(x)for x in files()}
        record=dict(prior,directory=name,protocol=PROTO,profile=PROFILE,index=idx,registered=stamp(),kind='motion',pair=idx,
                    design=design,load=load,scenario=cell['scenario'],strict_s4_requested=load=='S4',controls=hist[design],
                    source_sha256=sources,prior_qualification=reference,formal=False,calls=1,case=cell['case'])
        save(job,record)
        def status(phase,**fields):
            tmp=state.with_suffix('.partial')
            save(tmp,dict(directory=name,group=prior['group'],design=design,load=load,phase=phase,pid=os.getpid(),formal=False,updated=stamp(),**fields))
            tmp.replace(state)
        cmd=[sys.executable,'-Bu',str(WORK/'motion_clock_v1.py'),str(idx),'--measure=motion','--gate','--feedback','--reuse='+str(donor)]
        if group=='joint':cmd+=['--combined','--cycles']
        with log.open('x')as out:
            started=stamp()
            process=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
            status('running',started=started,runner_pid=process.pid)
            rc=process.wait()
        release=trial/'exp_a/scene-release.json'
        measured=trial/'measurement.json'
        ok=bool(rc==0 and measured.is_file() and read(measured)['passed'] and release.is_file() and
                read(release)['guest_released'] and read(release)['scene_released'] and not list(qemu_pids()))
        status('verified' if ok else 'needs_review',started=started,ended=stamp(),runner_pid=process.pid,returncode=rc,passed=ok)
        save(receipt,read(state))
        return ok
if __name__=='__main__':
    os.umask(0o077)
    sys.path[:0]=[str(WORK),str(BENCH/'D2-hwaccel-verification')]
    group,experiment,load,idx=sys.argv[1:]
    raise SystemExit(0 if run(group,experiment,load,int(idx))else 1)
