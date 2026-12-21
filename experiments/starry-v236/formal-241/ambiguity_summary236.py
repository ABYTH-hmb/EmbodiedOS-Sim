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

D=C/'formal-241'
def main():
 a=read(D/'语义澄清正式-10轮逐项核验.json');items=a['rows'];rows=csvr(D/'语义澄清正式-10轮五组对照.csv')
 assert len(items)==10 and len(a['parents'])==3 and len(rows)==5 and all(x['passed']for x in items)
 assert all(x['invalid']['http']==422 and x['invalid']['reason']=='ROBOT_SKILL_INPUT_INVALID'and x['ambiguous']['questions']>0 for x in items)
 both=[(x[part])for x in items for part in ('ambiguous','invalid')]
 assert all(y['before']==y['after']and y['host_commands']==0 and y['base_mm']==0 and y['max_joint_delta']==0 for y in both)
 assert [int(x['行号'])for x in rows]==[318,319,320,321,418]
 orig=sorted(next(x['trials']for x in read(W/'formal-matrix.json')['formal_cells']if x['group']=='Opt1+Opt2'and x['case']=='F4 含糊指令'),key=lambda x:x['group_round'])
 pair=[(v['conditions']['ambiguous']['elapsed_s'],x['ambiguous']['elapsed_s'])for v,x in zip(orig,items)if v['conditions']['ambiguous']['passed']]
 assert len(pair)==8 and all(read(D/'accepted'/f'ambiguity-{i:03}.json')['results']==[[35,i,True]]for i in range(1,11))
 p50,p99=[float(x['双核v236'])for x in rows[2:4]];old,old99=[float(x['Opt1+Opt2'])for x in rows[2:4]]
 lines=['# F4 语义澄清与非法参数拦截正式结果','',
 '**10 轮均通过。** 每轮提交一条含糊指令和一个非法参数请求。10 条含糊指令都获得澄清问题，10 个非法请求均返回 HTTP 422（参数校验失败）。20 次检查都没有产生新的机器人执行号或物理动作指令。','',
 f"与原联合组相比，澄清且保持静止由 8/10 提高到 10/10。正确澄清的中位耗时由 {old:.3f} 秒增至 {p50:.3f} 秒，增加 {100*(p50/old-1):.1f}%。最长一次由 {old99:.3f} 秒降至 {p99:.3f} 秒。双方都成功的 8 轮中，双核有 {sum(y<x for x,y in pair)} 轮更快，中位耗时从 {statistics.median(x for x,y in pair):.3f} 变为 {statistics.median(y for x,y in pair):.3f} 秒。成功率提高，典型响应速度仍落后。",'',
 '## 五组历史对照','',
 '|指标|Linux|基础 StarryOS|Opt1|Opt2|原联合|双核 v236|对历史 StarryOS 最佳值|','|---|---:|---:|---:|---:|---:|---:|---|']
 for r in rows:
  row=[r[k] for k in ('Linux','Fair','Opt1','Opt2','Opt1+Opt2','双核v236')]
  lines+=['|'+r['指标']+'（'+r['单位']+'）|'+'|'.join(('%.3f'%float(v)if r['单位']=='s'else '%g'%float(v))if v else '缺测' for v in row)+'|'+r['对四组已有记录最佳']+'|']
 lines+=['','计时只统计成功澄清，P50 表示中位数，P99 为第 99 百分位，本组样本量下等于最大值。非法参数拦截率只计实际提交的请求，原联合为 9/9，双核为 10/10。前面三组在这项没有历史记录。四个历史 StarryOS 组中，双核在有记录的三项比例上持平，两项时间均落后。Linux 单独作为参考。','',
 '## 逐轮证据','',
 '|轮次|先提交|模型调用次数|澄清秒|非法参数校验秒|执行号新增|轨迹帧数|','|---:|---|---:|---:|---:|---:|---:|']
 for x in items:
  y=x['ambiguous'];z=x['invalid'];first='非法参数'if x['order'][0]=='invalid'else '含糊指令'
  lines+=[f"|{x['round']}|{first}|{y['calls']}|{y['elapsed_s']:.3f}|{z['elapsed_s']:.3f}|0|{y['trajectory_samples']+z['trajectory_samples']}|"]
 lines+=['',f"全部 10 轮共调用 DeepSeek Flash {sum(x['ambiguous']['calls']for x in items)} 次，核验 {sum(y['trajectory_samples']for y in both)} 帧轨迹。底盘位置与关节位置最大变化均为 0，箱体相对各段初始位置的最大偏移为 {max(y['tote_mm']for y in both):.6f} 毫米。这里的成功条件是澄清或拒绝请求，并保持静止，不涉及抓取、放置和落点判定。",'',
 '三个父试次分别承载 2、5、3 个正式子目录，均已回收客机和场景。统计只使用正式子目录的回执。双核版为 v236，使用 2 个虚拟处理器、4096 MiB 内存、KVM 硬件虚拟化及原 3 秒求解上限。原联合为单核，端到端用时还受云端推理和网络影响，不能从这些结果单独推断内核耗时。','',
 '[逐轮证据](语义澄清正式-10轮逐项核验.json) · [五组对照原值](语义澄清正式-10轮五组对照.csv)']
 p=D/'语义澄清正式对照.md';content='\n'.join(lines)+'\n'
 if p.exists():assert p.read_text()==content
 else:
  with p.open('x')as f:f.write(content)
 print(lines[4])
if __name__=='__main__':main()