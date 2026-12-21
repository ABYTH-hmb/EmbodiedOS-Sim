"""在本地核查实验资料，使用 Python 3.8 以上版本和标准库。"""
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import median
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent
DATA = ROOT / '04_数据表'
ARCH = ROOT / '05_证据归档'
HIST = ARCH / 'Fair对照与消融'
FORMAL = ARCH / 'formal-241'

def check(ok, where):
    if not ok:
        raise ValueError(str(where))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def records(path):
    with path.open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))

def match(value, expected, label):
    check(math.isclose(float(value), float(expected), rel_tol=1e-8, abs_tol=1e-7), label)

def integrity():
    if '--data-only' not in sys.argv[1:]:
        meta = records(ROOT / '文件清单.csv')
        for r in meta:
            path = ROOT / r['相对路径']
            check(path.is_file() and digest(path) == r['SHA256'], path)
        print('核验清单文件数', len(meta))
    for name, h in load(HIST / '复核结果.json')['交付文件摘要'].items():
        check(digest(HIST / name) == h, name)
    pages = {p.resolve():p.read_text(encoding='utf-8-sig') for p in ROOT.rglob('*.md')}
    nlinks = 0
    for p, t in pages.items():
        for link in re.findall(r'\]\(([^)\n]+)\)', t):
            if re.match('^[a-zA-Z]+:', link):
                continue
            pth, _, anchor = link.partition('#')
            target = (p.parent / unquote(pth)).resolve() if pth else p
            check(ROOT in target.parents and target.is_file(), (p.name, link))
            if anchor:
                ln = re.fullmatch(r'L(\d+)(?:-L?(\d+))?', anchor)
                if ln and target.suffix != '.md':
                    check(1 <= int(ln[1]) <= int(ln[2] or ln[1]) <= len(target.read_text(encoding='utf-8-sig').splitlines()), (p.name, link))
                else:
                    check('id="' + unquote(anchor) + '"' in pages.get(target, ''), (p.name, link))
            nlinks += 1
    print('Markdown 文件及本地链接', len(pages), nlinks)
    for path in list((ROOT / '01_结论与复核').glob('*.md')) + list((ROOT / '03_分组结果').glob('*.md')) + list((ROOT / '02_实验设计与消融').glob('*.md')) + [ROOT / 'README.md']:
        size = None
        body = pages[path.resolve()]
        for line in body.splitlines():
            if not line.startswith('|'):
                size = None
                continue
            count = line.count('|')
            if size is None:
                size = count
            check(size == count, (path.name, line[:55]))
        check(body.count(chr(96)*3)%2 == 0, path)
    return pages

def trials():
    cells = records(DATA / '38工况_五组判定.csv')
    rows = records(FORMAL / '正式实验-705项判定索引.csv')
    raw = records(FORMAL / '正式实验-38工况六组对照.csv')
    audit = records(HIST / '归档核查.csv')
    failures = records(DATA / '56项未通过判定.csv')
    sel = {(r['工况索引'],r['轮号']) for r in failures}
    check(len(failures)==56, '失败明细数')
    check(len(rows)==705 and len(cells)==len(raw)==38 and len(audit)==267, '规模')
    check(len(set((r['cell'],r['ordinal']) for r in rows))==705, '判定重复')
    check(sel=={(r['cell'],r['ordinal']) for r in rows if r['passed']=='False'} and len(sel)==56, '失败索引')
    rec = {}
    key = load(ARCH / '已锁版.json')
    for a in audit:
        p = FORMAL / a['回执']
        rr = load(p)
        # 正式索引基于键排序的紧凑 JSON，文件清单另行核验逐字节摘要。
        h = hashlib.sha256(json.dumps(rr, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        check(a['归档摘要']==h, p)
        check(rr['formal'] and rr['verified'] and rr['released'], p)
        check(rr['kernel']==key['kernel'] and rr['resources']==key['resources'], p)
        check(rr['directory']==a['目录'] and rr['dispatch']==a['执行批号'], p)
        rec[a['回执']] = (rr, h)
    check(len(rec)==267 and sum(len(t[0]['results'])for t in rec.values())==705, '归档索引')
    for r in rows:
        a,h = rec[r['receipt']]
        triple = [int(r['cell']),int(r['ordinal']),r['passed']=='True']
        check(h==r['digest'] and triple in a['results'] and r['dispatch']==a['dispatch'], (r['cell'],r['ordinal']))
    for failure in failures:
        p = (DATA / failure['回执相对本表']).resolve()
        check(FORMAL in p.parents, p)
        a,h = rec[p.relative_to(FORMAL).as_posix()]
        check(failure['回执SHA256']==h and failure['归档目录']==a['directory'], p)
        check([int(failure['工况索引']),int(failure['轮号']),False] in a['results'], p)
    for c,r in zip(cells,raw):
        ss = [t for t in rows if t['cell']==c['工况索引']]
        check(len(ss)==int(c['计划数']) and r['cell']==c['工况索引'], c['工况索引'])
        check(sum(t['passed']=='True'for t in ss)==int(c['双核v236通过数']), c['工况索引'])
        failed = sorted(int(t['ordinal']) for t in ss if t['passed']=='False')
        check(failed == sorted(map(int, c['双核v236未通过轮号'].split())) and len(failed)==int(c['双核v236失败数']) and c['双核v236缺测数']=='0', c['工况索引'])
        for g in ['Linux','Fair','Opt1','Opt2','v236']:
            name = '双核v236' if g=='v236' else g
            check(c[name+'通过数']==r[g], (r['cell'],g))
    print('38 工况，267 份回执，705 条判定，649 通过，56 未通过')

def metric_tables(pages):
    rows = records(DATA / '443指标_五组全量实测.csv')
    values = {r['行号']:r for r in rows}
    raw = {r['行号']:r for r in records(FORMAL / '正式实验-443项指标六组明细.csv')}
    labels = {r['行号']:r for r in records(HIST / '四组指标核验.csv')}
    check(len(rows)==443 and set(values)==set(raw)==set(labels), '指标目录')
    subsets = [{r['行号']for r in rows if r[key]=='1'} for key in ('新版设计入选','四组初筛','消融正文入选')]
    check(list(map(len, subsets))==[138,30,15] and subsets[2]<subsets[1]<=subsets[0], '指标集合')
    check(Counter(r['双核对Fair'] for r in rows)=={'领先':138,'持平':44,'落后':70,'仅记录':48,'不可比':44,'不适用':12,'缺测':87}, '结果方向')
    for i, r in values.items():
        for g in ('Linux','Fair','Opt1','Opt2','v236'):
            name = '双核v236' if g=='v236' else g
            check(r[name]==raw[i][g], (g, i))
            if g!='Linux':
                check(r[name+' 样本数']==labels[i][g+' 样本数'], ('分母',i,g))
        check(r['双核对Fair']==labels[i]['判定'], i)
        if i in subsets[1]:
            f,a,b,d = (float(r[k]) for k in ['Fair','Opt1','Opt2','双核v236'])
            check(r['方向']=='低优'and d<min(a,b) and max(a,b)<f, ('初筛',i))
    for n,g in zip([5,6,7,8,9],['Linux','Fair','双核v236','Opt1','Opt2']):
        body = pages[next((ROOT/'03_分组结果').glob(f'{n:02d}_*.md')).resolve()]
        lines=[l.split(' | ') for l in body.splitlines() if l.startswith('| [')]
        ids = set()
        for fields in lines:
            i = re.search(r'\[(\d+)\]',fields[0])[1]
            x = fields[3 if n>7 else 2].split('%')[0]
            check(abs(float(x)-float(values[i][g]))<=0.50001*10**(-len(x.split('.')[-1])), (i,g))
            ids.add(i)
        check(len(lines)==len(ids) and ids==subsets[2 if n>7 else 0],g)
    print('443 行五组原值、五份报告的 444 条展示结果、138 / 30 / 15 项筛选范围')
    return values

def effect(values):
    b2 = records(DATA / 'B2_满载固定搬运_20箱逐轮记录.csv')
    check(len(b2)==20 and all(r['严格通过']=='1' for r in b2),'B2')
    for g in ('Fair','双核v236'):
        obs = [r for r in b2 if r['版本']==g]
        check(len(obs)==10,g)
        for key, col, fun in [(193,'整箱秒',median),(194,'整箱秒',max),(197,'落点误差毫米',median),(198,'落点误差毫米',max),(214,'抓取秒',median),(215,'抓取秒',max),(218,'放置秒',median)]:
            match(fun(float(r[col])for r in obs), values[str(key)][g], (key, g))
    for col, low, high in [('整箱秒',54.77,55.05),('落点误差毫米',36.44,52.40),('抓取秒',57.36,57.60),('放置秒',56.26,57.13)]:
        fair,dual = ([float(r[col]) for r in b2 if r['版本']==g] for g in ('Fair','双核v236'))
        res = [100*(1-median(dual[:j]+dual[j+1:])/median(fair[:i]+fair[i+1:])) for i in range(10) for j in range(10)]
        check((round(min(res),2),round(max(res),2))==(low,high), ('去一箱',col))
    b5 = records(DATA / 'B5_满载自然语言_38箱逐次记录.csv')
    check(len(b5)==38, 'B5')
    for g in ('Fair','Opt1','Opt2','双核v236'):
        obs = [r for r in b5 if r['版本']==g and r['逐箱严格通过']=='1']
        check(len(obs)==int(values['230'][g+' 样本数']),g)
        for key,col,fun in [(226,'整箱秒',median),(227,'整箱秒',max),(228,'首动秒',median),(229,'首动秒',max),(230,'首案秒',median),(231,'首案秒',max)]:
            match(fun(float(r[col]) for r in obs),values[str(key)][g],(key,g))
    r = [r for r in records(FORMAL/'并发正式逐请求.csv') if r['version']=='v237f'and r['load']=='s4']
    check(len(r)==90 and sum(x['hit']=='True' for x in r)==89 and len(set(x['round']for x in r if x['hit']=='False'))==1, 'D2')
    print('B2 固定搬运、B5 自然语言、D2 满载并发抽查通过')

if __name__ == '__main__':
    pages = integrity()
    trials()
    values = metric_tables(pages)
    effect(values)
    print('离线核验通过。核验对象为已归档资料，未启动仿真。')
