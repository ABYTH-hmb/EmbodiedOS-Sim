"""Generate a read-only result snapshot. Never starts a trial or a timer."""
from pathlib import Path
from html import escape
import datetime,hashlib,json,fcntl,re
P=Path(__file__).resolve().parent
V=P/'round2'
target=Path('/mnt/d/core/StarryOS-实时进度.html')
def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def num(x):
 if x is None:return '—'
 return f'{x:.3f}'
with (P/'dashboard.lock').open('a')as stream:
 fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
 prior=V/'dashboard-through-v77a.html'
 original='73243e857d826092d7471aa5f0eeb63ce33d006222b91b43215122bfd3939e44'
 if not prior.exists():
  assert digest(target)==original
  with prior.open('xb')as handle:handle.write(target.read_bytes())
 assert digest(prior)==original
 m=V/'dashboard-snapshot-digest.txt'
 assert digest(target)==(m.read_text().strip()if m.exists()else original)
 d=read(P/'state.json')
 assert not d['current_trial']
 assert digest(V/'s4-complete-v83.json')==d['series83']['sha256']
 f=d['fixed87']
 assert digest(Path(f['summary']))==f['summary_sha']
 x=read(Path(f['summary']))
 trials=f['records'][2:]
 assert len(trials)==10 and x['passed']==sum(r['passed']for r in trials)==10
 stats=x['metrics']
 assert stats['185']['value']==stats['186']['value']==100
 old=prior.read_text()
 now=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
 sheet=old[:old.index('<h1>')]+f'<h1>StarryOS 原生搬运实验</h1></div><div id="age">归档快照 · {now}</div></header>'
 sheet+='<section class="bar"><div class="flex">'
 for name,val in [('v87a 满载严格通过','10 / 10'),('全部提交中位数',num(stats['189']['value'])+' 秒'),('严格通过箱落点中位数',num(stats['197']['value'])+' 毫米'),('严格通过箱最远',num(stats['198']['value'])+' 毫米')]:
  sheet+=f'<div><small>{name}</small><br><strong>{val}</strong></div>'
 sheet+='</div><p>十轮物理完成、600 秒内完成和严格通过均为 10/10。第 5 轮旧帧被拒，换帧后通过。其他实验须单独复验。</p></section>'
 sheet+='<section style="overflow:auto"><h2>四类干扰同时运行 · 固定四步</h2><p>各列均为 10 次提交。v87a 沿用 v83 客机。在宿主端保留承载补偿，减少重复的限幅计算和关节索引查询。数据体现整个平台效果，无法单独归因给内核。</p><table><thead><tr><th>指标</th><th>v87a</th><th>v83</th><th>Linux</th><th>基础</th><th>Opt1</th><th>Opt2</th><th>原联合组</th></tr></thead><tbody>'
 for k in (185,186,189,190,191,192,197,198,201,202,212,214,216,217,218):
  a=stats[str(k)]
  sheet+='<tr><td>'+escape(a['metric']+' · '+a['unit'])+'</td><td><strong>'+num(a['value'])+'</strong></td>'+''.join('<td>'+num(a['comparison'][g]['base'])+'</td>' for g in ('v83','Linux','Fair','Opt1','Opt2','Opt1+Opt2'))+'</tr>'
 sheet+='</tbody></table></section>'
 sheet+='<section style="overflow:auto"><h2>十轮逐步耗时 · 秒</h2><p>四步与整箱计时边界不同。首动已在整箱时间内。第 5 轮含安全拒绝与恢复等待。</p><table><thead><tr><th>轮</th><th>空载导航</th><th>抓取</th><th>携物导航</th><th>放置</th><th>整箱</th><th>落点毫米</th><th>超预算 / 周期</th></tr></thead><tbody>'
 for j,r in enumerate(x['extra'],1):
  t=r['traced']
  vals=[str(j)]+[num(i['elapsed'])for i in r['phase']]+[num(t['elapsed']),num(t['xy']),str(t['over'])+' / '+str(t['cycles'])]
  sheet+='<tr>'+''.join('<td>'+escape(k)+'</td>' for k in vals)+'</tr>'
 sheet+='</tbody></table></section>'
 sheet+='<section style="overflow:auto"><h2>最新验证 · 资格与正式分列</h2><p>'+escape(d['next_step'])+'</p><table><thead><tr><th>版本</th><th>负载与用途</th><th>判定</th><th>整轮秒</th><th>首动秒</th><th>抬升毫米</th><th>落点毫米</th></tr></thead><tbody>'
 for tag in sorted((k for k in d if re.fullmatch('fixed[0-9]+b?',k)and int(k[5:].rstrip('b'))>=78),reverse=True):
  for a in d[tag]['records'][::-1]:
   if tag=='fixed83b' and a['load']=='idle':continue
   t=P.parent.parent/a['directory']
   assert digest(t/('v'+tag[5:].rstrip('b')+'-reviewed.json'))==a['review_sha256']
   v=read(t/'fixed-result.json')
   purpose=('正式 '+str(v['group_round']) if v['formal']else '资格')
   vals=[d[tag]['tag'], ('满载' if v['load']=='S4' else '空闲')+' · '+purpose,'通过' if a['passed'] else '休眠中断，不可比' if a.get('reason') else ('物理完成，审计失败' if v.get('physical_pass') else '失败')]+[num(None if a.get('reason') else v.get(k)if k!='final_xy_mm' or v.get('physical_pass')else None)for k in ('elapsed_s','ttfm_s','lift_mm','final_xy_mm')]
   sheet+='<tr>'+''.join('<td>'+escape(i)+'</td>'for i in vals)+'</tr>'
 sheet+='</tbody></table></section><section><h2>已归档 · v77a 空载停车</h2><p>资格 10/10，中位 3.645 毫米，最远 4.881 毫米。以下停车结果仅对应 v77a 和更早的版本。</p></section>'
 sheet+=old[old.index('<section style="overflow:auto"><h2>v77a 携物急停'):]
 assert '<script' not in sheet and sheet.count('<table>')==sheet.count('</table>') and 'v81a' in sheet
 tmp=target.with_suffix('.html.tmp87')
 with tmp.open('x',encoding='utf8')as out:out.write(sheet)
 tmp.replace(target)
 m.write_text(digest(target))
 print(digest(target)[:16],now)
