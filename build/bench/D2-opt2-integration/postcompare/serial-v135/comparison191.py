"""Grade only reviewed physical workflows and keep partial results distinct."""
from pathlib import Path
import json,statistics,hashlib,csv,os
R=Path(__file__).resolve().parent.relative_to(Path.cwd());W=R.parent.parent;B=W.parent;P=R.parent;D=R/'nl191'
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def row(r):
 t=B/r['directory'];x=read(r['review']);b,=r['boxes']
 assert r['passed'] and sha(r['review'])==r['review_sha'] and x['terminal']==sha(t/'design-formal.json')
 assert len(set(r['executions']))==4 and read(t/'priority-verdict.json')['released']
 rr=t/'box-01/transport/round-01';v=read(rr/'result.json')['s3_live_ai']
 assert sha(rr/'s3-trajectory.jsonl')==b['trajectory_sha']
 assert len((t/'host-command-receipts.jsonl').read_text().splitlines())==24
 assert 0<v['ttfp_s']<=v['ttfm_s']<b['elapsed_s'] and v['metering']['calls']==b['model_calls']
 return dict(n=r['index'],plan=v['ttfp_s'],first=v['ttfm_s'],after=v['ttfm_s']-v['ttfp_s'],elapsed=b['elapsed_s'],mm=b['final_xy_mm'],calls=b['model_calls'],lift_mm=1000*b['max_lift_m'],dual=b['dual'],settled=b['settled_s'],held=b['held_s'],directory=t.name,sha256=r['review_sha'],executions=r['executions'])
def compare(store=False):
 s=read(P/'state.json');base=[row(x)for x in s['language172']['records']]
 rows=[row(x)for x in s.get('language191',{}).get('records',[])]
 assert len(base)==5 and [x['n']for x in rows]==list(range(1,len(rows)+1))
 cols=['elapsed','first','plan','mm','calls']
 source=next(Path('docs').glob('*对照_v176.csv'))
 assert sha(source)=='896472a427880d4b073893e4015a083fbb81b1f777b46ecfcd81c0dc84e38d01'
 refs={int(x['row']):x for x in csv.DictReader(source.read_text(encoding='utf-8-sig').splitlines())}
 items=[]
 for i,col in enumerate(cols):
  for j,func in enumerate((statistics.median,max)):
   k=286+i*2+j;r=refs[k]
   prior=func(x[col]for x in base)
   assert abs(float(r['candidate'])-prior)<.00001
   current=func(x[col]for x in rows)if rows else None
   items.append(dict(metric=r['metric'],unit=r['unit'],old=prior,new=current,controls={a:float(r[a])for a in ('Fair','Opt1','Opt2','Opt1+Opt2')}))
 matched=[{key:c[key]-base[c['n']-1][key]for key in cols}for c in rows]
 if not store:return len(items),len(base)
 assert rows
 data=dict(n=len(rows),prior=base,actual=rows,matched=matched,metrics=items,full=len(rows)==5)
 name='comparison-%02d'%len(rows)
 datafile=D/(name+'.json')
 if not datafile.exists():
  with datafile.open('x')as h:json.dump(data,h,ensure_ascii=False,indent=2)
 assert read(datafile)==data
 lines=['# 原生自然语言空闲单箱的首方案对照','',f'新候选已严格审核 {len(rows)}/5 轮。仅改变提案工具中的简写说明。首方案和首动从提交时刻计起。后续列为两者之差，含审批和任务规划。逐轮变化使用同序号 v172c 对照，负数表示用时或误差下降。','',
 '|轮|首方案 秒|变化 秒|首动 秒|变化 秒|后续 秒|总计 秒|变化 秒|落点 毫米|变化 毫米|模型调用|',
 '|---|---|---|---|---|---|---|---|---|---|---|']
 for a,b in zip(rows,matched):
  lines.append(f"|{a['n']}|{a['plan']:.3f}|{b['plan']:+.3f}|{a['first']:.3f}|{b['first']:+.3f}|{a['after']:.3f}|{a['elapsed']:.3f}|{b['elapsed']:+.3f}|{a['mm']:.4f}|{b['mm']:+.4f}|{a['calls']}|")
 lines+=['','P50 取中位数，P99 在本样本量取最慢或最大观测。四个历史组沿用 v176 数据，Opt1 求解预算不同，仅作参考。未满 5 轮时新列只描述已审核样本。','',
 '|指标|单位|Fair|Opt1|Opt2|原联合|v172c|本批|','|---|---|---|---|---|---|---|---|']
 for a in items:
  lines.append('|'+a['metric']+'|'+a['unit']+'|'+'|'.join(f'{v:.4f}'for v in [*a['controls'].values(),a['old'],a['new']])+'|')
 lines+=['',f'逐轮证据保存在 `{datafile}`。只有完整五轮通过才比较稳定性，完整平台仍需单独回归。']
 path=Path('docs/StarryOS_自然语言首方案对照_v191.md')
 tmp=path.with_suffix('.writing');tmp.write_text(chr(10).join(lines)+chr(10));tmp.replace(path)
 print('actual',len(rows),{k:round(rows[-1][k],4)for k in cols},'delta',{k:round(v,4)for k,v in matched[-1].items()})
 return data
if __name__=='__main__':print('control checks',compare(False))
