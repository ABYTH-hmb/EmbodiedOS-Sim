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


D=C/'kernel236';v=read(D/'metrics-5.json')['236'];rows=[];ids=set()
for i in range(1,6):
 x=read(D/('trial-%02d.json'%i));b=B/x['directory']/'box-01/transport/round-01'
 p=read(b/'approved-plan-scope.json');r=read(b/'result.json')['s3_live_ai']
 assert r['model']=='deepseek-flash' and r['status']==r['observed_workflow_status']=='completed' and p['first_payload_matched'] and p['user_messages']==1
 q=r['metering'];runs=q['per_run'];kinds=collections.Counter()
 for a in runs:kinds[a['kind']]+=a['calls']
 assert sum(kinds.values())==x['calls']==q['calls']
 tasks=r['tasks'];acted=[a for j in tasks for a in j['subtasks']if a.get('execution_id')]
 assert len(acted)==4 and {a['execution_id'] for a in acted}==set(x['executions']) and not ids.intersection(x['executions'])
 ids.update(x['executions'])
 assert all(a['status']=='completed' for j in tasks for a in j['subtasks'])
 rows.append(dict(轮次=i,总耗时秒=round(x['elapsed'],3),末段稳定秒=round(x['settled'],3),总耗时减稳定秒=round(x['elapsed']-x['settled'],3),任务数=len(tasks),物理执行数=len(acted),无执行号子任务=sum(not a.get('execution_id') for j in tasks for a in j['subtasks']),调用次数=q['calls'],对话=kinds['conversation'],规划=kinds['task_planning'],任务执行=kinds['task_execution'],计量词元=q['total_tokens'],落点毫米=round(x['mm'],4)))
assert len(ids)==20
savecsv(D/'空闲原句模型计量.csv',rows)
lines=['# 原句空闲搬运第四轮耗时复核','','五轮均保留。按相同的四次机器人执行核对，另以模型计量记录统计服务调用。词元是模型计量的文本单位。末段稳定秒为物理记录中的稳定时长，和流程收尾可能重叠。','','|轮|总秒数|末段稳定秒|任务数|物理执行数|无执行号子任务|模型调用|对话|规划|任务执行|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for x in rows:lines.append('|'+'|'.join(str(x[k])for k in ['轮次','总耗时秒','末段稳定秒','任务数','物理执行数','无执行号子任务','调用次数','对话','规划','任务执行'])+'|')
lines+=['','第四轮提交一条原句，第一次可用方案与批准内容一致。第一项任务有导航、抓取、导航、放置四个独立执行号。第二项任务有四个已完成子任务，技能名称和物理执行号均为空。运行日志显示约第 218 秒第一项任务已完成，约第 228 秒第二项任务开始运行，直到第 288 秒整个流程才结束。没有第二次实际搬运的证据。','','与前三轮和第五轮相比，第四轮多出的时间主要在放置后的工作流收尾。深度校验仅 33.23 毫秒。任务执行类模型调用升至 30 次，日志不足以将每次调用分别归给两个任务。资格汇总保留这一轮，不剔除慢值，不改物理完成和工作流双重验收。若后续持续出现，应先追踪规划端额外任务来源以及收尾调用的实际时间，不直接跳过批准、任务或终态。','','[模型计量](空闲原句模型计量.csv) · [同轮对照](空闲回归-5.md) · [定位计时](首次定位分段-5.csv)']
(D/'第四轮耗时.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[6:11]))
