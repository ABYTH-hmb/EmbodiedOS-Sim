"""Align the two native cohorts with the archived Opt1 coverage and the 5 separate single boxes.

Run without --apply to preview. Never erase the prior matrix, receipts, or registration order.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import tempfile

PROFILE = 'matched-cohort-v1'
GROUPS = ('Opt2', 'Opt1+Opt2')
SINGLE = 'DeepSeek Flash 单箱'
CHAIN = '同客机连续两箱'
FILES = ('formal-matrix.json', 'design-native-idle-series-order.json',
         's4-priority-order.json', 's4-natural-order.json', 's4-design-supplement-order.json')


def read(path):
    return json.loads(path.read_text())


def save(path, obj):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as tmp:
        json.dump(obj, tmp, ensure_ascii=False, indent=2)
        tmp.write('\n')
    Path(tmp.name).replace(path)


def checks(work, matrix):
    reference = read(work.parent/'D2-hwaccel-verification/cohort-coverage.json')['cohorts']
    ref, = [x for x in reference if x['group']=='StarryOS Opt1']
    goals = {name: r['planned'] for name, r in ref['cells'].items()}
    assert len(goals)==25 and sum(goals.values())==820
    for base in reference:
        assert all(goals[name]==r['planned'] for name,r in base['cells'].items())
    summary = {}
    for group in GROUPS:
        cells = [c for c in matrix['formal_cells'] if c['group']==group]
        counts = Counter()
        for c in cells:
            assert c['attempted']==len(c['trials'])==c['passed']+c['failed']
            assert c['target']==c['attempted']+c['missing'] and c['missing']>=0
            if c['historical_cell']:
                counts[c['historical_cell']] += c['target']*c.get('requests_per_round',1)
        assert dict(counts)==goals, (group, counts-Counter(goals),Counter(goals)-counts)
        assert [(c['case'],c['load'],c['target']) for c in cells if not c['historical_cell']]==[(SINGLE,'idle',5)]
        assert [(c['load'],c['variant'],c['target'],c['requests_per_round']) for c in cells if c['experiment']=='D']==[('idle','parallel',30,3),('S4','parallel',30,3)]
        boxes=sum(c['target']*(2 if c['case']==CHAIN else 1) for c in cells if c['scenario'] in ('S2','S3'))
        assert boxes==45
        summary[group]=dict(conditions=len(counts),legacy_units=sum(counts.values()),extra_single=5,
                            planned_boxes=boxes,formal_transport_ablation_trials=0,
                            registered=sum(c['attempted']*c.get('requests_per_round',1) for c in cells))
    return summary


def build(matrix):
    if matrix.get('profile')==PROFILE:
        return matrix
    old=matrix['formal_cells']
    if any(c['trials'] for c in old if c['experiment'] in ('C','D','E') or
           c['experiment']=='F' and not c['case'].startswith('F4 ')):
        raise ValueError('Nonempty specialist cells require evidence mapping')
    new=[]
    for g in GROUPS:
        def keep(c,label):
            new.append(dict(c,historical_cell=label))

        def empty(label,exp,scenario,case,load,target,unit='独立试次',variant='standard',**extra):
            new.append(dict(historical_cell=label,group=g,experiment=exp,scenario=scenario,case=case,load=load,
                            variant=variant,target=target,unit=unit,design_clause=label or '独立原句单箱另列',
                            attempted=0,passed=0,failed=0,missing=target,trials=[],**extra))

        for load,suffix in [('idle','空载'),('S4','强干扰')]:
            rows=[c for c in old if c['group']==g and c['load']==load]
            for c in rows:
                if c['experiment']=='A/S1':
                    keep(c,'A 七类能力 '+suffix)
            empty('A 单段导航 '+suffix,'A','S1','单段导航',load,10)
            fixed,=[c for c in rows if c['case']=='固定四步']
            keep(fixed,'B 固定搬运 '+suffix)
            empty('B 连续两箱 '+suffix,'B','S3',CHAIN,load,5,'独立双箱链',input_condition='design-verbatim')
            empty('C 取帧与定位 '+suffix,'C','S1','取帧与定位',load,10)
            for gate in ('none','user','kernel'):
                empty('C 过期帧 '+gate+' '+suffix,'C','S5','过期帧',load,10,'视觉故障试次',gate,delay_ms=2200)
            empty('D 三路并发 '+suffix,'D','S1','三路并发',load,30,'并发轮','parallel',
                  requests_per_round=3,requests=['PlanRoute','LocateObject','GetRobotState'],deadline_ms=[1000,1000,500])
            empty('E 运动控制 '+suffix,'E','motion','运动控制',load,10)
        empty('E 强干扰单关节连续定位','E','S1','MoveToPosture 连续定位','S4',30)
        empty('F 空载停止、重复请求及非法参数','F','S5','空载停止、重复请求及非法参数','idle',10)
        empty('F 携物停止','F','S5','F1 携物途中急停','idle',10)
        f4,=[c for c in old if c['group']==g and c['case'].startswith('F4 ')]
        # Only carry forward the ambiguous-input result. Illegal inputs are not a stop trial.
        assert all(r['conditions']['ambiguous']['submitted'] and r['passed']==r['conditions']['ambiguous']['passed']
                   for r in f4['trials'])
        keep(dict(f4,case='F4 含糊指令',design_clause='仅按含糊输入核验，旧非法参数子项另存'),'F 含糊指令')
        empty('F 实际断线重连','F','S5','F2 运行中断线重连','idle',10)
        empty(None,'A','S3',SINGLE,'idle',5,'独立单箱',input_condition='design-verbatim')
    return dict(matrix,formal_cells=new,revision=matrix['revision']+1,profile=PROFILE,
                updated=datetime.now().astimezone().isoformat(),
                comparison_requirements=['与历史 Opt1 的 25 个工况逐项同轮次，另列 5 次空闲原句单箱。',
                                         '旧详细提示及专门消融记录保留在历史目录，不抵正式原句或并发轮数。',
                                         '按实测资源与版本分别报告，不用同轮次推断同规格或机制因果。'])


def update(work, apply):
    backup=work/'pre-matched-cohort-v1'
    raw={name:(work/name).read_bytes() for name in FILES}
    records={k:json.loads(v) for k,v in raw.items()}
    prev=records['formal-matrix.json']
    if prev.get('profile')!=PROFILE:
        exact=read(work/'design-s3-coverage.json')
        if any(c['exact_attempted'] for c in exact):
            raise ValueError('Map the already submitted verbatim trials before converting')
    matrix=build(prev)
    audit=checks(work,matrix)
    changes={}
    for key in FILES[1:]:
        plan=records[key]
        def retained(r):
            if key.startswith('design-native'):
                return r['pair']<=5
            if key=='s4-priority-order.json':
                return r.get('option')!='--s4-natural'
            return not (r.get('formal') and r.get('option')=='--s4-natural' and not (work.parent/r['directory']).exists())
        changes[key]=dict(plan,runs=[r for r in plan['runs'] if retained(r)],profile=PROFILE)
        if key.startswith('design-native'):
            assert Counter((s['group'],s['mode'])for s in changes[key]['runs'])==Counter({(g,m):5 for g in GROUPS for m in ('single','chain')})
            changes[key]['algorithm']='Retain original paired order through pair 5 for single and chain.'
    report=dict(profile=PROFILE,groups=audit,scheduled={n:len(p['runs']) for n,p in changes.items()})
    if apply:
        backup.mkdir(exist_ok=True)
        for name in FILES+('design-s3-coverage.json','formal-coverage-audit.json'):
            src=work/name
            if src.exists() and not (backup/name).exists():
                with (backup/name).open('xb') as out:
                    out.write(src.read_bytes())
        if any((work/k).read_bytes()!=v for k,v in raw.items()):
            raise RuntimeError('Concurrent registration detected')
        for key,plan in changes.items():
            if plan!=records[key]: save(work/key,plan)
        if matrix!=prev: save(work/'formal-matrix.json',matrix)
        report['original_sha256']={name:hashlib.sha256((backup/name).read_bytes()).hexdigest() for name in FILES}
        save(work/'matched-cohort-audit.json',report)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--apply',action='store_true')
    opt=parser.parse_args()
    print(json.dumps(update(opt.work,opt.apply),ensure_ascii=False))
