"""Read-only comparison of five cohorts. No guest launch, credential access or changes to formal evidence."""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median
import csv,hashlib,io,json,math
P=Path(__file__).resolve().parent
ROOT=P.parents[3]
W=P.parent
A=ROOT/'docs/evidence/d2-first-three'
SNAP=P/'baseline-ed50f4d'
def read(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path,raw):
    if not path.exists():
        with path.open('xb')as f:f.write(raw)
    assert path.read_bytes()==raw
def verify():
    manifest=read(SNAP/'manifest.json')
    assert all(sha(SNAP/x['snapshot'])==x['sha256'] for x in manifest['sources'].values())
    assert sha(W/'formal-matrix.json')==sha(SNAP/'formal-matrix.json')
    assert sha(A/'SHA256SUMS')==sha(SNAP/'first-three-SHA256SUMS')
    for line in (A/'SHA256SUMS').read_text().splitlines():
        sig,sub=line.split('  ',1)
        assert sha(A/sub)==sig
verify()
M=read(SNAP/'formal-matrix.json')['formal_cells']
H=read(SNAP/'cohort-coverage.json')['cohorts']
N=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
data=[]
from statistics import mean
import sys,random
from functools import lru_cache
B=W.parent
sys.path.insert(0,str(B/'D2-hwaccel-verification'))
import cohort_coverage as cc
for x in M:
    assert x['target']==len(x['trials']) and not x['missing']
    assert x['passed']==sum(bool(t['passed']) for t in x['trials'])
values={}
def key(g,e,l,name):return (g,e,l,name)
def trials(g,label,load):
    c,=[x for x in M if x['group']==g and x['case'].startswith(label) and x['load']==load]
    assert c['attempted']==c['target'] and not c['missing']
    return c['trials']
def series(g,experiment,load,metric,unit,values,source):
    assert values and all(v is not None for v in values)
    for name,f in [('P50',median),('P99',lambda a:sorted(a)[math.ceil(.99*len(a))-1])]:
        globals()['values'][key(g,experiment,load,metric+' '+name)]=list(values)
        data.append(dict(group=g,experiment=experiment,load=load,metric=metric+' '+name,n=len(values),unit=unit,value=f(values),direction='低优',source=source))
def rate(g,experiment,load,metric,flags,source):
    assert flags and all(v in (False,True) for v in flags)
    data.append(dict(group=g,experiment=experiment,load=load,metric=metric,n=len(flags),unit='%',value=100*sum(flags)/len(flags),direction='高优',source=source,success=sum(flags)))
for i,g in enumerate(N):
    if i<3:
        root=A/H[i]['formal_directory']
        ref=root/'exp_f'
        empty=[read(p)['f1_safe_stop'] for p in sorted(ref.glob('round*/result.json'))]
        assert all(t['motion_started_before_stop']for t in empty)
        carry=read(ref/'loaded-stop/result.json')['rounds']
        src=str(ref.relative_to(ROOT))
        es=[t['stopping_distance_mm'] for t in empty]
        cs=[t['stopping_distance_mm'] for t in carry if t['motion_started_before_stop']and t['clock']['request_ns']]
        strict=[t['design_pass'] for t in carry]
    else:
        src='formal-matrix.json#'+g
        empty=trials(g,'空载停止','idle')
        carry=trials(g,'F1','idle')
        es=[t['request_to_settle_mm']for t in empty]
        cs=[t['request_to_settle_mm']for t in carry if t['injected']]
        strict=[t['passed']for t in carry]
    assert len(es)==len(strict)==10 and len(cs)==(9 if i==4 else 10)
    for label,vals in [('空载停止',es),('携物急停',cs)]:
        series(g,'F','idle',label+'请求至静止','mm',vals,src)
        rate(g,'F','idle',label+'实际注入后位移小于5毫米',[d<5 for d in vals],src)
    rate(g,'F','idle','携物急停严格通过（登记分母）',strict,src)
    for load in ('idle','S4'):
        if i<3:
            path=root/'exp_d_resident_direct/result.json'
            block=read(path)['platform'][load.lower()]
            if load=='S4' and not block.get('interference_receipt',{}).get('verified'):
                assert g=='Opt1'
                path=root/'exp_d_resident_direct-r2/result.json'
                block=read(path)['platform']['s4']
            assert load=='idle' or block['interference_receipt']['verified']
            req=block['samples']
            source=str(path.relative_to(ROOT))
        else:
            a=trials(g,'三路并发',load)
            req=[v for t in a for v in t['requests']]
            source=src
            assert sum(t['request_hits'] for t in a)==sum(x['ok']and not x['deadline_miss']for x in req)
        assert len(req)==90
        byround=defaultdict(list)
        for v in req:byround[v['round']].append(v)
        assert len(byround)==30 and all(len(t)==3 and len({x['label']for x in t})==3 for t in byround.values())
        rate(g,'D',load,'三请求均按期',[all(x['ok']and not x['deadline_miss']for x in t)for t in byround.values()],source)
        for name,ms in [('全部请求',None),('PlanRoute',1000),('LocateObject',1000),('GetRobotState',500)]:
            rows=[v for v in req if ms is None or v['label'].split('.')[-1]==name]
            assert len(rows)==(90 if ms is None else 30) and all(ms is None or v['budget_ms']==ms for v in rows)
            rate(g,'D',load,name+'执行成功',[x['ok']for x in rows],source)
            rate(g,'D',load,name+'按期',[x['ok'] and not x['deadline_miss'] for x in rows],source)
            series(g,'D',load,name+'耗时','ms',[x['elapsed_ms']for x in rows],source)
assert data==read(P/'D-F-first-pass-v1.json')['records']
R={}
for a in data:
    k=a['experiment'],a['load'],a['metric']
    rate0=a['unit']=='%'
    goal='≥99' if k[2]=='PlanRoute按期' else ('100' if rate0 and k[0]=='F' else '<5' if k[0]=='F' and 'P99' in k[2] else '')
    info='历史并发身份核验不足，仅比较接口；限时规划与定位1000、状态500毫秒' if k[0]=='D' else '实际注入与登记分开；停止距离从请求到静止'
    R.setdefault(k,dict(unit=a['unit'],direct=a['direction'],goal=goal,info=info,obs={} ))['obs'][a['group']]=(a['value'],a['n'],a.get('success'),a['source'],values.get((a['group'],*k)))
assert len(R)==41
def clean(xs):return [x for x in xs if x is not None and math.isfinite(x)]
def insert(name,u,dr,v,n,goal='',flags=None,raw=None,note=''):
    z=R.setdefault((e,l,name),dict(unit=u,direct=dr,goal=goal,info=note or info,obs={}))
    assert z['unit']==u and z['goal']==goal and z['direct']==dr and g not in z['obs'],(g,e,l,name,z['goal'],goal)
    if n:z['obs'][g]=(v,n,flags,ref,raw)
def rt(name,fl,goal='',lo=False,note=''):
    fl=list(fl)
    assert all(x in [True,False]for x in fl),(name,fl)
    insert(name,'%','低优'if lo else '高优',100*sum(fl)/len(fl) if fl else None,len(fl),goal,sum(fl),note=note)
def stat(name,xs,u='s',dr='低优',goal='',note=''):
    a=clean(xs)
    for tag,f in [('P50',median),('P99',lambda a:sorted(a)[math.ceil(.99*len(a))-1])]:
        insert(name+' '+tag,u,dr,f(a)if a else None,len(a),goal if tag=='P99'else '',raw=a,note=note)
def avg(name,xs,u,dr,goal='',note=''):
    a=clean(xs)
    insert(name,u,dr,mean(a)if a else None,len(a),goal,raw=a,note=note)
def vals(X,k):return [t.get(k) for t in X]
def file(t,fn):return B/t['directory']/fn
def orig(t,fn):return read(file(t,fn))
def local(p):return str(p.relative_to(ROOT))
def oldread(n):return read(branch/n/'result.json')
def it(label):return trials(g,label,l)
def sel(X,k):return [v for v in X if v.get(k)]
def read_ai(p,workflow):
    if not p.exists():return {}
    z=read(p).get('s3_live_ai',{})
    if workflow and z.get('workflow_id'):assert workflow==z['workflow_id'],(p,workflow,z['workflow_id'])
    return z
def sp(x):
    if x is None:return ''
    return format(x,'.10g')if isinstance(x,(float,int))else str(x)
def csvstr(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    return buf.getvalue()
def ai_detail(p,workflow,passed,xy,tm,lift,held,stable):
    z=read_ai(p,workflow)
    meter=z.get('metering') or {}
    tok=meter.get('total_tokens')
    if tok is None and meter.get('per_run') and all(q.get('total_tokens')!=None for q in meter['per_run']):tok=sum(q['total_tokens'] for q in meter['per_run'])
    if tm is not None and z.get('e2e_wct_s') is not None:assert abs(tm-z['e2e_wct_s'])<.001,(p,tm,z['e2e_wct_s'])
    return dict(accepted=passed,xy=xy,tm=tm if tm is not None else z.get('e2e_wct_s'),lift=lift,held=held,stable=stable,first=z.get('ttfp_s'),motion=z.get('ttfm_s'),calls=meter.get('calls'),tokens=tok)
def ai_report(X):
    U=sel(X,'accepted')
    rt('严格通过箱中耗时超过600秒',[x['tm']>600 for x in U if x['tm']is not None],lo=True)
    for k,label,unit in [('tm','端到端','s'),('motion','首动','s'),('first','首个方案','s'),('xy','落点误差','mm'),('calls','模型调用','次'),('tokens','模型计量','词元')]:
        stat('严格通过箱'+label,vals(U,k),unit,'记录'if k in ('tokens','calls')else '低优','≤5' if k=='xy'else '')
    for k,label,unit in [('lift','抬升','mm'),('held','持物时长','s'),('stable','释放稳定时长','s')]:
        stat('严格通过箱'+label,vals(U,k),unit,'记录')
def scale(x,mul=1000):return None if x is None else x*mul
def fac(g,lo,case):
    return next(y['trials'] for y in M if y['group']==g and y['load']==lo and y['case']==case)
def report_e(q,label):
    stream=orig(q,'motion-after.json')['streams']['feedback']
    loop,=[x for x in stream if x.get('loop')=='navigation_feedback']
    rows=loop['samples']
    assert len(rows)==q['feedback']and loop['interval_ns']==20000000
    result=[]
    for x in rows:
        a,b,c=[x[k]for k in ('release_ns','start_ns','finish_ns')]
        cmd,sto=x['io']
        assert a<=b<=cmd['start_ns']<=cmd['finish_ns']<=sto['start_ns']<=sto['finish_ns']<=c
        result.append(dict(wake=(b-a)/1e6,cmd=(cmd['finish_ns']-cmd['start_ns'])/1e6,store=(sto['finish_ns']-sto['start_ns'])/1e6,total=(c-a)/1e6,cpu=(x['thread_cpu_ns']+cmd['cpu_ns']+sto['cpu_ns'])/1e6,skipped=x.get('skipped')))
    assert sum(x['total']>20 for x in result)==q['over_20ms']
    return result
def periodic(Q,title):
    Z=[r for q in Q for r in report_e(q,title)]
    for k,name in [('wake','释放至开跑'),('cmd','命令读取'),('store','状态持久化'),('cpu','三线程处理器用量'),('total','释放至结束')]:
        stat(title+name,vals(Z,k),'ms','记录' if k=='cpu' else '低优',note='仅新组逐反馈计；仅完成周期，跳过的时隙另记')
    rt(title+'响应超过20毫秒',[z['total']>20 for z in Z],lo=True,note='新组实际反馈分母，非计划周期分母')
    for what,num in [('内核完成周期',sum(x['mechanism_counters'].get('jobs_completed',0)for x in Q)),('反馈总数',len(Z)),('跳过时隙',sum(clean(vals(Z,'skipped'))))]:
        insert(title+what,'次','记录',num,len(Q),note='新组总数，样本量为试次，独立组不启用周期记账')
def base_ref():return local(branch)if old else 'formal-matrix.json#'+g
def norm(z):
    assert len(z)==1
    return next(iter(z.values()))
def emit_s2():
    S=[]
    for j in range(1,11):
        if old:
            path=branch/'exp_b'/('%s-%02d'%(low,j))
            t=None
        else:
            t=next(q for q in it('固定四步')if q['group_round']==j)
            path=B/t['directory']
        y,=norm(read(path/'result.json')['loads'])['rounds']
        ph=read(path/'physical-outcome.json')
        if not old:
            assert [x['execution_id']for x in y['steps'] if x.get('execution_id')]==t['executions'],(j,path)
            assert abs(y['wct_s']-t['elapsed_s'])<.00001
            assert t.get('goal_completion',y['gc_stage']/4)==y['gc_stage']/4 or (g=='Opt2' and l=='S4' and j==1 and y['gc_stage']==4 and t['goal_completion']==.75 and not t['physical_pass'])
            assert t['physical_pass']==ph['strict_pass']
        ok=ph['strict_pass']if old else t['passed']
        assert y['gc_stage']==sum(1 for v in y['steps']if v.get('ok')),(g,j)
        S.append(dict(ok=ok,phys=ph['strict_pass'],gc=y['gc_stage']/4 if old else t.get('goal_completion',y['gc_stage']/4),spl=(y.get('spl')if old else t.get('spl',y.get('spl'))) if ok else 0.,time=y['wct_s'],first=y.get('ttfm_s'),nav=y.get('nav_error_mm_max'),xy=ph.get('xy_mm'),jerk=y.get('rms_jerk_mps3'),path=y.get('path_length_m'),lift=y.get('lift_height_mm'),held=ph['physical'].get('lifted_dual_contact_s'),stable=ph['physical'].get('settled_observed_s'),steps=y['steps']))
    U=sel(S,'ok')
    rt('固定四步严格通过',vals(S,'ok'),'≥90')
    rt('固定四步物理通过',vals(S,'phys'))
    avg('子目标达成率 GC',vals(S,'gc'),'比例','高优','≥0.95'if l=='S4'else '',note='达成步骤数÷4，Opt2满载首箱落点失败按登记3/4。联合满载第7轮由原始4条终态补算，正式矩阵保持缺项')
    avg('路径加权成功率 SPL',vals(S,'spl'),'比例','高优',note='严格失败为零，成功取历史原值或新组登记值；联合满载第7轮原值0')
    for k,name,u in [('time','端到端','s'),('first','首动','s')]:stat('所有提交箱'+name,vals(S,k),u)
    for k,name,u in [('time','端到端','s'),('first','首动','s'),('xy','落点误差','mm'),('nav','最大导航误差','mm'),('jerk','轨迹加加速度均方根','m/s³'),('path','实际路径','m'),('lift','抬升','mm'),('held','持物时长','s'),('stable','释放稳定时长','s')]:
        stat('严格通过箱'+name,vals(U,k),u,'记录'if k in ('lift','held','stable')else '低优','≤5' if k=='xy'else '')
    rt('严格通过箱耗时超过600秒',[x['time']>600 for x in U],lo=True)
    for i,k in enumerate(['空载导航','抓取','携物导航','放置']):
        stat('严格通过箱步骤'+str(i+1)+k,[t['steps'][i].get('elapsed_s')for t in U])
    return S

for ix,g in enumerate(N):
    old=ix<3
    if old:
        spec=cc.COHORTS[ix]
        branch=A/spec[1]
        assert branch.name==H[ix]['formal_directory']
    for l in ('idle','S4'):
        low=l.lower()
        suf='_resident' if l=='S4' else ''
        e='A·S1'
        ref=base_ref()+('/exp_a'+suf+' + exp_a_supplement'+suf if old else '')
        info='前三组按探针返回值，新组严格通过须有机制与负载；时延包括全部调用'
        if old:
            doc=oldread('exp_a'+suf)
            standard={n.split('.')[-1]:q['samples']for n,q in norm(doc['s1_abilities'])['cases'].items()}
            extra=norm(oldread('exp_a_supplement'+suf)['loads'])
        Arows=[]
        for n in ['GetRobotState','CaptureRGBD','LocateObject','PlanRoute','SetOpening','GenerateCandidates','MoveToPosture']:
            Y=(standard[n]if n in standard else [t for t in extra if t['task']==n])if old else fac(g,l,n)
            assert len(Y)==30,(g,l,n)
            ok=[t.get('ok',t.get('status')=='succeeded')for t in Y] if old else [x.get('functional_verified',x.get('api_ok')) for x in Y]
            fl=ok if old else vals(Y,'passed')
            rt(n+' 各自验收',fl);stat(n+' 返回',vals(Y,'elapsed_s'));Arows.extend(fl)
            if n=='CaptureRGBD':rt('CaptureRGBD 功能成功',ok)
        rt('七项单能力合计通过',Arows)
        e='A·导航'
        info='单段独立导航，从各自驱动起点计'
        V=norm(doc['s2_skill_nav'])['samples']if old else it('单段导航')
        assert len(V)==10
        rt('单段导航通过',vals(V,'ok'if old else 'passed'))
        for k,n in [('t_local_s','本地耗时'),('ttfm_s','首动')]:
            stat(n,[x[k]if old else x['measured'][k]for x in V])
        if not old:periodic(V,'导航反馈·')
        e='B·S2'
        info='固定四步。成功箱为各自严格通过子集。旧组与新组额外证据不同'
        ref=base_ref()+('/exp_b/'+low+'-*' if old else '/固定四步 + result.json + physical-outcome.json')
        emit_s2()
        e='B·S3双箱'
        info='原句连续搬运。按计划10箱、5对；旧组部分失败后重置续测，不计为连续成功。新组有控制器变更'
        path=A/(spec[2]+'-'+low) if old else None
        ref=local(path) if old else base_ref()+'/同客机连续两箱 + 每箱原始记录'
        pairs=read(path/'result.json')['pairs'] if old else it('同客机')
        strict=[];levels=[];X=[];phys=[]
        for pair in pairs:
            jj=pair['pair' if old else 'group_round']
            rs=pair['rounds'] if old else orig(pair,pair['evidence'])['rounds']
            assert 1<=len(rs)<=2
            flags=[]
            for h,t in enumerate(rs,1):
                if old:
                    aif=path/('pair-%02d'%jj)/('round-%02d'%h)/'result.json'
                    ok=t['strict_success']
                    phy=ok
                else:
                    aif=file(pair,'box-%02d/transport/round-01/result.json'%h)
                    ok=t['passed']and t.get('verified',True)
                    phy=t['physical_success']
                flags.append(ok);phys.append(phy)
                if t.get('submitted'):
                    X.append(ai_detail(aif,t.get('workflow_id'if old else 'workflow'),ok,t.get('xy_mm'if old else 'final_xy_mm'),t.get('e2e_s'if old else 'elapsed_s'),scale(t.get('lift_m'if old else 'max_lift_m')),t.get('held_s'),t.get('settled_s')))
            strict.append((pair['uninterrupted']and pair['load_verified']and all(flags))if old else pair['passed'])
            levels.append(pair['completed_prefix']if old else sum(t.get('completed_prefix')or 0 for t in rs))
        assert len(strict)==5 and len(X)<=10 and sum(phys)<=len(X)
        rt('连续两箱整对通过',strict)
        rt('计划箱位严格通过',vals(X,'accepted')+[False]*(10-len(X)),'≥90')
        rt('计划箱位物理完成',phys+[False]*(10-len(phys)),note='旧组按逐箱严格成功作近似，含失败后的单箱；新组按物理记录。未启动未完成')
        rt('箱位实际提交',[True]*len(X)+[False]*(10-len(X)))
        avg('连续完成前缀长度',levels,'步/8','高优','≥7.5' if l=='S4'else '',note='首个中断前连续完成动作数，含物理完成但缺负载回执的步骤')
        ai_report(X)

        e='C·正常'
        ref=base_ref()+('/exp_c'+('_resident_load'if l=='S4'else '')if old else '/取帧与定位')
        info='历史视觉管线与新组同帧审计边界不同，跨代只列观察值；新组包含拒绝与证据不足'
        if old:
            cv=oldread('exp_c'+('_resident_load'if l=='S4'else ''))
            Q=cv['vision_pipeline']['samples']
            good=passed=vals(Q,'ok')
            latency=[scale(t['p2a_s'])for t in Q]
            age=[scale(t['aoi_s'])for t in Q]
        else:
            Q=it('取帧与定位')
            good=[t['status']=='succeeded'for t in Q]
            passed=vals(Q,'passed')
            latency=vals(Q,'elapsed_ms')
            age=vals(Q,'age_ms')
        assert len(Q)==10
        rt('定位返回成功',good);rt('按各自口径验收',passed)
        stat('感知至定位终态',latency,'ms')
        stat('图像年龄或其上界',age,'ms')
        rt('记录帧龄超过1500毫秒',[t>1500 for t in age if t is not None],lo=True)
        if not old:
            rt('帧龄下界超过1500毫秒',[t['age_lower_ms']>1500 for t in Q],lo=True)
            for field,name in [('buffer_imported_objects','缓冲导入'),('accel_worker_grants','加速授予'),('accel_worker_finishes','加速完成'),('vision_frame_accepts','内核接受'),('vision_frame_rejects','内核拒绝')]:
                insert(name,'次','记录',sum(t['counters'][field]for t in Q),len(Q),note='原试次计数增量之和，满载包括后台作业，非前台独占')
        e='C/F3·过期帧'
        for mode,mt in [('none','无门控'),('user','用户态'),('kernel','内核态')]:
            if old and mode not in cv['freshness_gate']:continue
            if old:Z=cv['freshness_gate'][mode]['samples']
            else:
                Z,=[x['trials'] for x in M if x['case']=='过期帧'and x['variant']==mode and x['load']==l and x['group']==g]
                ref=base_ref()+'/过期帧'
            assert len(Z)==10
            info='同一批复用。历史按门控与轨迹，新组按拒图与保持；无门控可重采，不以位移冒充陈旧帧误动'
            stat(mt+'·观测位移',vals(Z,'stale_drift_mm' if old else 'drift_mm'if mode=='none'else 'max_base_mm'),'mm','记录'if mode=='none'else '低优')
            if mode=='none':
                rt('无门控·导航完成',[t.get('execution_status' if old else 'status')=='completed'for t in Z])
                if not old:stat('无门控·导航时长',vals(Z,'navigation_s'))
            else:
                rt(mt+'·拦截',[t['gate_blocked'] if old else t['stale_rejected'] and t['hold_confirmed'] for t in Z],'100')
                if not old:
                    stat(mt+'·保持响应',vals(Z,'hold_ms'),'ms')
                    insert(mt+'·内核拒绝计数','次','记录',sum(vals(Z,'rejects')),len(Z))
        e='E·底盘'
        ref=base_ref()+('/exp_e'+suf if old else '/运动控制 + motion-raw.json + motion-after.json')
        info='底盘独立控制流程，轨迹采样间隔和闭环反馈周期分列'
        V=norm(oldread('exp_e'+suf)['loads'])['rounds'] if old else it('运动控制')
        Z=V if old else [orig(t,'motion-raw.json') for t in V]
        assert len(V)==len(Z)==10
        rt('底盘流程通过',[all(t[x]for x in ['nav_ok','set_opening_ok','move_posture_ok'])for t in Z]if old else vals(V,'passed'))
        for k,n,u in [('total_s','底盘流程总时长','s'),('ttfm_s','首动','s'),('rms_jerk_mps3','轨迹加加速度均方根','m/s³'),('nav_error_mm','底盘终点误差','mm'),('set_opening_s','夹爪开合','s'),('move_posture_s','调整姿态','s')]:
            stat(n,vals(Z,k),u)
        stat('轨迹逐轮采样间隔P99的分布',[z['sample_interval_ms']['p99'] for z in Z],'ms','记录')
        if not old:periodic(V,'底盘反馈·')
    l='S4';e='E·腕部'
    info='物理到位单列，严格通过另含新组负载及周期核验'
    ref=base_ref()+('/exp_e_single_wrist_s4' if old else '/MoveToPosture 连续定位')
    Q=oldread('exp_e_single_wrist_s4')['rows']if old else it('MoveToPosture 连续')
    Z=Q if old else vals(Q,'raw')
    assert len(Z)==30
    rt('关节物理到位',vals(Z,'physical_success'));rt('腕部各自验收',vals(Z,'physical_success')if old else vals(Q,'passed'))
    for k,n,u in [('elapsed_s','关节用时','s'),('endpoint_absolute_error_rad','终点角误差','rad'),('overshoot_rad','角度超调','rad'),('other_joint_max_abs_rad','其他关节最大偏移','rad'),('worst_sample_interval_ms','最坏采样间隔','ms')]:
        stat(n,vals(Z,k),u)
    e='A·S3单箱';l='idle'
    info='DeepSeek Flash 原句，历史Opt1单箱预算24秒，联合与独立3秒；Opt1不参与同预算排名'
    X=[]
    if old:
        branch_ai=A/['L0-design-short','D2-fair-KVM-design-short','D2-opt1-KVM-design-short'][ix]
        ref=local(branch_ai)
        for t in read(branch_ai/'summary.json')['rows']:
            z=t.get('stability')or {}
            X.append(ai_detail(branch_ai/t['round']/'result.json',t.get('workflow'),t['strict_pass'],t.get('xy_mm'),None,scale(t.get('lift_m')),z.get('lifted_dual_contact_s'),z.get('settled_observed_s')))
    else:
        ref=base_ref()+'/DeepSeek Flash 单箱 + 每箱原始记录'
        for a in it('DeepSeek'):
            t,=orig(a,a['evidence'])['rounds']
            X.append(ai_detail(file(a,'box-01/transport/round-01/result.json'),t.get('workflow'),a['passed'],t.get('final_xy_mm'),t.get('elapsed_s'),scale(t.get('max_lift_m')),t.get('held_s'),t.get('settled_s')))
    assert len(X)==5
    rt('原句单箱严格通过',vals(X,'accepted'),'≥90')
    ai_report(X)
    e='F·停止扩展'
    ref=base_ref()+('/exp_f' if old else '/空载停止')
    info='空载停止附带重复和非法请求。物理阻止与返回码分开看'
    Z=[read(p)for p in sorted((branch/'exp_f').glob('round*/result.json'))]if old else it('空载停止')
    rt('重复请求无重复执行',[t['f2_idempotency']['duplicate_violations']==0 if old else t['checks']['duplicate']for t in Z],'100')
    rt('非法参数被阻止',[t['f3_invalid_contract']['rejected']if old else t['checks']['invalid']for t in Z],'100')
    rt('非法请求返回服务端错误',[500<=int(t['f3_invalid_contract']['http_status']if old else t['invalid_http'])<600 for t in Z],lo=True)
    stat('停止回执',[t['f1_safe_stop']['stop_ack_ms']if old else t['ack_ms']for t in Z],'ms',note='回执时延和真实物理生效时延分开')
    if not old:
        for k,name,u in [('request_to_effect_ms','请求至生效','ms'),('request_to_hold_ms','请求至保持','ms'),('peak_after_hold_mm','保持后最大位移','mm')]:
            stat(name,vals(Z,k),u,goal='<5'if u=='mm'else '')
    e='F2·断线'
    info='注入前失败只计登记，实际断线分母只含已注入。历史补轮保留'
    if old:
        batches=cc.reconnect_batches(A,spec[-1])
        ref=' + '.join(local(p) for p in batches)
        V=[t for p in batches for t in read(p)['rows']]
    else:
        V=it('F2');ref=base_ref()+'/F2'
    Z=sel(V,'disconnected'if old else 'injected')
    assert len(Z)==(9 if g=='Opt2'else 10)
    rt('登记中实际注入',vals(V,'disconnected'if old else 'injected'))
    rt('已注入原执行完成',[t['same_execution_completed']if old else t['checks']['original_grasp'] for t in Z],'100')
    rt('已注入无重复',[t['duplicate_violations']==0 for t in Z],'100')
    stat('重连耗时',vals(Z,'reconnect_s'))
    stat('地图与物理位置误差',vals(Z,'map_to_physics_tote_xyz_mm'if old else 'map_error_mm'),'mm',note='各自检查点记录，地图更新与采样对齐方法不同')
    stat('已完成箱落点误差',[t.get('workflow_xy_mm'if old else 'final_xy_mm')for t in Z if (t.get('workflow_status')=='completed'if old else t['passed'])],'mm',goal='≤5')
    e='F4·语义';l='S5'
    info='澄清通过与物理静止分别判定；附加非法参数未提交不补零'
    if old:
        f4=A/(spec[1]+'-F4-ambiguous')
        if Path(str(f4)+'-r2').exists():f4=Path(str(f4)+'-r2')
        ref=local(f4);Z=read(f4/'result.json')['rows']
    else:
        ref=base_ref()+'/F4'
        V=trials(g,'F4','按设计故障条件')
        Z=[q['conditions']['ambiguous']for q in V]
        bad=[q['conditions']['invalid']for q in V if 'invalid'in q['conditions']and q['conditions']['invalid']['submitted']]
        rt('附加非法参数已提交项正确拦截',vals(bad,'passed'),'100')
    assert len(Z)==10
    rt('澄清并保持静止',vals(Z,'pass'if old else 'passed'),'100')
    rt('未产生新动作',[not t['new_robot_execution_ids']if old else not t['host_commands'] for t in Z],'100')
    stat('正确澄清用时',[t['elapsed_s']for t in Z if t['pass'if old else 'passed']])
