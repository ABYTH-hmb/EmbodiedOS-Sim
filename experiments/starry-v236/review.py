from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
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

def publish():
 a=sorted((read(p)for p in C.glob('boot-*/receipt.json')), key=lambda x:x['time'])
 out=['# 扩核实测与运行记录','','部署沿用原 x86_64 KVM 虚拟机、4 GiB 内存、原系统盘、快照启动。KVM 是 Linux 提供的硬件虚拟化接口。只新增双核候选。原工程只读保留，另建编译树，保留网络及时确认、视觉门控、原始求解器和内核调度特性。构建并行度 6 只影响编译速度。','',
 '第一次构建缺少原交叉编译器所在路径，在依赖的构建阶段中断。第二次先校验原工具及配置哈希，再以相同内核源码和双处理器配置重新构建。内核与配置见 [构建凭据](k2-1219-154013/seal.json)。',
 '','## 原生网页只读验证','',
 '每次重启客机，以三个并行客户端向 Studio 网关共发出 60 次健康请求。表中给出启动至就绪、请求中位数、95% 分位数以及处理器线程累计运行时间增量。未进行搬运。第一轮使用线程名称辨认失败，保留异常记录，后四轮通过虚拟机管理接口返回的真实线程编号核对。','',
 '|时间|核数|成功|启动秒|中位毫秒|95% 分位毫秒|运行毫秒|核数取证|','|---|---|---|---|---|---|---|---|']
 for x in a:
  vals=' / '.join(str(h)for h in x.get('cpu_delta_ms',{}).values())or '缺测'
  out.append('|[{}](boot-{}/receipt.json)|{}|{}/60|{}|{:.2f}|{:.2f}|{}|{}|'.format(x['time'][11:19],x['tag'],x['n'],x['success'],x['ready_s'],x['p50_ms'],x['p95_ms'],vals,'通过'if x['ok']else '未通过'))
 out+=['','按单、双、双、单顺序运行。双核的两个虚拟处理器都在计时窗口内工作，但其中也包含系统开销。双核启动比单核慢，接口尾部耗时波动明显。仅凭此测试不能宣称物理任务会加速。','',
 '## 实际工作流','',
 'v194a 首轮在创建仿真和客机前中止，未提交动作。核验器未区分单核的控制器来源和双核的测量内核。已改为同时校验原控制器、实测内核、镜像、双处理器句柄以及运行参数，保留[原失败](preflight194.json)。v195a 单独编号，维持原始提示词、云端模型、计时、三秒求解预算和物理核验。']
 for p in sorted(C.glob('trial-*.json')):
  x=read(p)
  out+=['',f"第 {x['n']} 轮完成。首方案 {x['plan']:.3f} 秒，提交到首动 {x['first']:.3f} 秒，批准至首动 {x['approval_s']:.3f} 秒，整箱 {x['elapsed']:.3f} 秒，落点误差 {x['mm']:.4f} 毫米，双侧接触 {x['dual']} 帧，抬升 {x['lift_mm']:.1f} 毫米，释放后稳定 {x['settled']:.1f} 秒。[逐轮凭据]({p.name})"]
 out+=['','已完成的扩核样本与历史 705 条分开。运行阶段见 [最近状态](progress.json)。']
 (C/'多核验证.md').write_text('\n'.join(out)+'\n')
if __name__=='__main__':publish()
