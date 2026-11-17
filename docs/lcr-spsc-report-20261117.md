# lcr：SPSC 空满、回绕、丢新帧与 CSV v1 实现报告

日期：2026-11-17（北京时间）。项目：`/home/oslab/core_race/EmbodiedOS-Sim`；WSL：Ubuntu-20.04-D；分支：lcr；本次基线：aae4857。

## 1. 交付结论与前两步的联系

实现、host定向检查和真实RISC-V64 StarryOS验证已完成。host共14个行为测试方法通过（Controller7、runner5、SPSC/CSV2）；一次guest启动内通过Controller3个场景、runner11个场景和一项确定性ring合同。正常与回绕场景均消费32帧；慢消费者场景消费6帧、因满丢弃26帧，已发布数据全部排空。四份成功guest场景均通过CSV v1导出器独立校验，生成真实frames.csv与manifest。

前两步分别建立了周期Controller测量和runner双进程共享/同步/回收。这一步复用runner、同一memfd、fd白名单、READY/GO和共同deadline，把“一帧一帧等待ACK”的单槽握手变成有限、多槽、满丢新帧的Sensor→Perception数据流。Controller测量程序保留，仍未读取perception摘要；本次不是完整机器人闭环。

本次没有修改内核源码、调度器、配额管理或AI后端；使用的是已有进程、共享映射、管道和时钟能力。cargo xtask会重新构建内核和镜像，不能把重新编译当成修改内核。修改范围为lcr应用、对应system用例和文档，没有改xmj的tools/analyze或向队友发送消息。按用户明确选择，**CSV v1只在lcr侧固定，待xmj确认；不是双方已完成共同冻结。**

## 2. 做了什么，为什么现在做

旧单槽必须等消费者ACK后再生产。它适合证明共享和同步，却无法独立表现生产节奏、队列积压和满队列丢帧。现在增加N个槽，producer按计划采样点尝试发布，consumer按自身处理速度取得并释放；有限容量既允许短时积压，也显式暴露长期速度不匹配。

| 能力 | 具体实现 | 用途 |
| --- | --- | --- |
| 空/满判断 | uint64游标差值表示未释放槽数，范围0..N | 空不能读，满不能写，不读未发布数据。 |
| SPSC槽所有权 | 单producer发布prod，单consumer释放cons | 在读槽仍占位，禁止覆盖半读帧。 |
| 槽位回绕 | index=cursor AND (N-1)，N是2的幂 | 到尾部后安全复用已释放槽。 |
| 64位计数回绕 | 无符号差值和加法，初始游标可接近UINT64_MAX | 不因序号翻回0而把满/空状态搞错。 |
| 满丢新帧 | 只记录本次full drop，不写任何槽、不移动cons | 保留在用数据，资源有上限，丢帧可审计。 |
| 结束排空 | producer_done发布后consumer复查prod，读完再退出 | 不因空队列检查与最后发布交错而漏尾帧。 |
| CSV v1 | 每计划帧恰一行，成功与丢弃分开，NA明确 | xmj可统一计算分母、延迟和服务损失。 |
| CRC与内容检查 | 固定字节规则、CRC32、Python zlib独立核对 | 发现撕裂、损坏和伪造的CRC记录。 |

选择直接扩展已有共享区，避免同时维护另一套单槽运行入口。共享私有协议从WL01变为WL02，三个程序必须一起重建；不宣称它是稳定内核ABI。CSV v1是另一个版本边界，与共享布局版本无关。

## 3. 修改了哪些文件

应用路径：`source/tgoskits/apps/starry/embodied-runtime/`。

| 文件 | 职责 |
| --- | --- |
| workloads/ring.c、ring.h | SPSC借槽、发布、读取、释放以及CRC32。 |
| workloads/shared.h、shared.c | 有界槽/逐帧记录布局、配置检查、初始化与绝对等待；保留fd/屏障/关闭流程。 |
| workloads/sensor_stream.c | Sensor有限周期生产，成功发布或full drop，记录计划/实际时间，结束时等待排空。 |
| workloads/wl-sensor.c | 原入口继续启动peer，再调用生产流。 |
| workloads/wl-perception.c | 空队列等待、借槽、延迟处理/全字节和CRC核验、写消费时间、最后释放。 |
| workloads/wl-runner.c | 新CLI、共同epoch、最终计数和逐帧状态核验、测量结束后CSV输出。 |
| telemetry/CSV_V1.md | 本地固定的字段、类型、NA、时钟、CRC和指标契约。 |
| telemetry/csv_v1.py | 验证一次完整成功运行，导出frames.csv和manifest；不是xmj分析工具的替代品。 |
| tests/ring_contract.c | 确定性空满、在读槽保护、槽/计数回绕、排空及CRC已知向量；host和guest复用生产API。 |
| tests/test_spsc.py | 真实多进程normal/slow/wrap和导出/拒绝契约。 |
| tests/runner_contract.c、runner_peer_fixture.c、test_runner.py | 保留原故障行为并适应ring计数，guest增加逐行CSV检查。 |
| CMakeLists.txt、tests/run_guest.py、test_controller.py | 编译装配、源码组合哈希和跨目录缓存输入扩展；Controller本身算法未变。 |
| README.md、对应system用例CMake | 使用说明与同一QEMU批次接入。 |

另有本报告、实施计划和`docs/lcr-xmj-csv-v1-handoff-20261117.md`。原始CSV及运行日志保留在build证据目录与Windows交接ZIP，不提交git。

## 4. 队列如何正确共享

### 4.1 两种序号不能混用

- frame_seq：计划采样序号，从0到planned-1，丢弃也占一个序号。
- prod：成功入队游标，只有发布成功才加1。
- cons：消费并释放的游标，只有读完才加1。

内部字段published/ack保存prod/cons；SUMMARY里的同名数值为相对cursor_start的无符号差值，是本轮数量。不能把接近UINT64_MAX的原始游标当作帧数。

例如计划产生0、1、2、3帧，而2因满丢弃，成功队列仍连续占三个位置，槽里依次保存frame_seq=0、1、3。消费者不会等待一个从未发布的“第2个槽”。

### 4.2 空、满和借用

```text
used = uint64(prod - cons)
used == 0：空
used == N：满
used > N：协议错误
index = cursor & (N - 1)
```

producer Acquire观察cons，取得空槽后写metadata/payload/CRC，最后Release发布prod+1。consumer Acquire观察prod，再读取该槽，完成处理和校验后Release发布cons+1。consumer仍在读时cons不变，所以producer不能合法复用该槽。

N固定选择2/4/8/16，默认4，远小于2^63。无符号差值与N为2的幂配合，能在uint64加法翻回0后保持占用与槽索引一致。边界测试从0和18446744073709551612两种初始游标执行同一协议，还继续反复经过物理槽边界。

只在一个进程里回读自己的字段不足以证明跨进程能力，因此另有真实exec后的producer/consumer运行。C11原子在共享映射上检查lock-free支持，依赖本次目标平台的缓存一致性及工具链实现，不对任意C平台作泛化保证。

### 4.3 满时怎样处理

满返回时不写槽、不改prod、不改cons，只在本次frame_seq的记录里设置dropped/full并加计数。消费者旧帧继续有效，生产者下一计划点再尝试。丢新帧是预期策略，不应直接让整轮失败；它是吞吐不足造成的服务损失，必须与成功帧延迟一起报告。

当前策略可能保留较旧帧、丢弃较新帧；并不宣称它优化数据新鲜度。要“只保留最新帧”，必须另做槽位所有权设计，不能让producer直接跨过正在读的consumer。

### 4.4 完成与记录发布

producer在Release prod之前写完该帧的release/sample/publish/CRC/disposition；发布后不再整体清零或覆盖此record。consumer只写consume_start/finish/verified，双方写不同字段。父进程仅在成功回收双方后校验和输出。

producer最后Release设置producer_done。consumer看见空队列时先Acquire读取done，再重新Acquire检查prod；只有done且再次为空才退出，防止空检查后刚好发布尾帧。producer等待最终cons与prod相等，成功结束时排空。

所有等待和成功观察都受共同deadline限制；超时、内容损坏、非法状态或子进程失败沿原runner统一清理，不把未完成尾帧伪装成正常full drop。

## 5. 参数、时间和可观察性

| 参数 | 默认 | 范围/含义 |
| --- | --- | --- |
| frames | 32 | 1..256，逐帧记录有固定上限。 |
| slots | 4 | 2/4/8/16。 |
| payload_bytes | 256 | 本次固定，尚未做真实图像大小矩阵。 |
| period_ns | 1000000 | 1..1000000000，默认1ms。 |
| consumer_delay_ns | 0 | 0..1000000000，模拟处理的墙钟等待。 |
| cursor_start | 0 | uint64，用于可复现回绕。 |
| timeout_ms | 3000 | 100..30000，共同期限；guest用1000ms，host样本用1500ms。 |

sensor按epoch+k*T绝对等待，每个计划点尝试一次；晚到保留实际sample，不重置epoch。它不同于Controller跳过已错过周期的规则，也不是硬件摄像头采样模型。consumer_delay_ns通过绝对睡眠模拟慢处理，期间继续持有槽；它不是CPU工作量、模型推理耗时或内核预算。

逐帧记录放在有界共享区，处理期间不打印，避免控制台开销直接进入每帧路径。但记录、CRC和时钟调用仍有成本，本次没有量化它们的开销。

## 6. CSV v1固定了什么，为什么有用

Controller保留原来的八列，不把它改成帧表：

```csv
release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
```

新增独立帧表：

```csv
frame_seq,release_ns,sample_ns,publish_ns,consume_start_ns,consume_finish_ns,payload_bytes,crc32,status,drop_reason
```

每次计划采样一行，按frame_seq排序。consumed行有完整时间与CRC，drop_reason=NA；dropped行保留release/sample/payload_bytes，发布/消费时间与CRC为字面量NA，drop_reason=full。未发生不能填0，更不能删掉丢弃行后声称全部按时处理。

正确的成功计数为planned=published+dropped_full、published=consumed。丢帧率分母是planned。Controller的未服务比例仍是(late+skipped)/planned，与frame drop分别统计。

所有时间单位是ns，时钟为同一运行的CLOCK_MONOTONIC。sample是实际生产尝试；publish时间取在Release存储之前，consume_finish取在Release释放之前，均不能当作精确硬件事件时间。成功帧排队区间为consume_start-publish，处理区间为finish-start；前者包含少量发布边界开销，后者包含校验和配置墙钟延迟。

数据年龄finish-sample只表示处理结束时的年龄，不是尚未实现的Controller摘要使用时AoI。job表与frame表当前没有真实关联映射，不能按行号强行拼接。

payload规则固定为byte(seq,i)=((seq*17+i*29) XOR (i>>2)) AND 255。无随机seed。CRC-32/ISO-HDLC采用反射多项式0xEDB88320，初值和xorout均为0xFFFFFFFF；“123456789”应为0xCBF43926。生产者计算、消费者重算并检查内容；导出器用Python标准库zlib独立核对CRC。CRC用于完整性，不是密码学认证。

导出器要求指定期望源码身份，核对schema、完整成功标记、两个成功回收的子进程、精确表头/行数、uint范围、序号/时序/CRC/NA/计数，并拒绝重叠消费区间和不足配置的处理延迟。输出frames.csv和manifest.json，记录run_id、环境标签、配置、时钟、计数、分母及原始日志/CSV哈希。实际命令退出状态由调用者/外层xtask检查；日志不是可信执行认证。

完整契约在`telemetry/CSV_V1.md`。固定生产者侧格式后，xmj可以适配一次解析规则，而不是每轮人工猜列或从缺失行推断丢帧。

## 7. 实际运行结果与测试证据

### 7.1 实际环境与测试组织

环境：QEMU8.2.2、RISC-V64、4vCPU、512MiB、scheduler tick=10ms，riscv64-linux-musl GCC11.2.1，C11及-Wall -Wextra -Werror。guest程序静态链接；只验证本次RISC-V64目标，不用host通过替代guest。标准入口为cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-runtime，实际由run_guest.py调用并核对源码身份。

保留原Controller3场景和runner9场景，增加slow、wrap两场景及ring合同；仍是一个system测试程序/一个聚合组/一次QEMU启动。本任务实际guest启动次数为1，不按帧或场景重复启动。

ring合同在host和guest调用同一生产API，确定性验证：空不读；填满后拒绝写入；借用首槽时满队列不会修改槽或游标；释放后可复用；排空后为空；从0与UINT64_MAX-3出发跨过物理槽和64位回绕；CRC已知向量正确。它不用“刚好某次调度很慢”来证明full边界。

### 7.2 真实样本计数

| 环境/场景 | planned | 发布并消费 | full drop | drop/planned |
| --- | ---: | ---: | ---: | ---: |
| host 正常 | 32 | 32 | 0 | 0.00% |
| host 慢消费10ms | 32 | 6 | 26 | 81.25% |
| host 回绕 | 32 | 32 | 0 | 0.00% |
| guest 正常 | 32 | 32 | 0 | 0.00% |
| guest 延迟READY | 32 | 32 | 0 | 0.00% |
| guest 慢消费10ms | 32 | 6 | 26 | 81.25% |
| guest 回绕 | 32 | 32 | 0 | 0.00% |

所有成功场景均满足published=consumed、planned=published+dropped_full，并保留全部32条计划帧记录。满丢新帧是预期策略，出现26帧drop并不让成功的协议运行变成失败；它说明当前生产/消费设置下服务损失很高，不能只展示6个成功帧并宣称处理良好。

本轮guest慢消费实际消费的frame_seq为：`0,1,2,3,13,25`。间隔来自full drop；它们没有被重新编号为0..5。该场景末尾仍排空所有已发布帧，没有把尾部积压偷偷删掉。

### 7.3 guest成功帧的单轮时序观察

| 场景 | 成功样本数 | 平均排队区间 | 最大排队区间 | 最大处理结束数据年龄 |
| --- | ---: | ---: | ---: | ---: |
| 正常 | 32 | 1.009437 ms | 3.056700 ms | 3.070400 ms |
| 慢消费 | 6 | 22.104883 ms | 32.504800 ms | 43.308700 ms |
| 回绕 | 32 | 0.693762 ms | 1.606600 ms | 1.618100 ms |

慢消费让槽持续被占用，排队和数据年龄上升，同时发生大量full drop。这与有界队列/满丢新帧设计一致，不是性能改进结论。normal与wrap的时延差异只是单轮调度波动，不说明回绕更快。没有>=10次独立重复，不报告统计显著性或硬实时上界。

### 7.4 实际CSV摘录

慢消费样本的前若干行如下，完整32行在交接包中：

```csv
frame_seq,release_ns,sample_ns,publish_ns,consume_start_ns,consume_finish_ns,payload_bytes,crc32,status,drop_reason
0,13164520800,13165540200,13165547100,13167122300,13179352000,256,876129791,consumed,NA
1,13165520800,13165552200,13165557400,13179357400,13189651000,256,2948679224,consumed,NA
2,13166520800,13167348100,13167355300,13189655600,13200396300,256,870552869,consumed,NA
3,13167520800,13167888700,13167895900,13200400700,13211197400,256,100356233,consumed,NA
4,13168520800,13168710500,NA,NA,NA,256,NA,dropped,full
5,13169520800,13169967800,NA,NA,NA,256,NA,dropped,full
6,13170520800,13170810200,NA,NA,NA,256,NA,dropped,full
7,13171520800,13172041900,NA,NA,NA,256,NA,dropped,full
```

原始控制台汇总：

```text
[normal]
RUNNER_SUMMARY result=ok spawned=2 reaped=2 published=32 ack=32 epoch_ns=10305320500 planned=32 dropped_full=0 deadline_ns=11236843500
[slow]
RUNNER_SUMMARY result=ok spawned=2 reaped=2 published=6 ack=6 epoch_ns=13164520800 planned=32 dropped_full=26 deadline_ns=14097182300
[wrap]
RUNNER_SUMMARY result=ok spawned=2 reaped=2 published=32 ack=32 epoch_ns=13327612100 planned=32 dropped_full=0 deadline_ns=14266793900
SPSC_RING_CONTRACT_PASSED
RUNNER_TEST_PASSED
CONTROLLER_TEST_PASSED
STARRY_SYSTEM_TEST_SUMMARY: total=1 passed=1 failed=0
all starry qemu tests passed
```

runner组合源码SHA-256：`4022587d55400aa695a17752127675b4c0c0612f51d9671cef6aa88ba6256c3e`。原始日志中的10次有效runner CONFIG均与当前组合身份一致（非法参数场景不输出CONFIG），Controller源码身份仍为`1e9a9f6ea102e97a5cbcbda478715c9c25462a226753d4a75bb2cd8decf6d5ab`。导出器对normal、delayed-ready、slow、wrap分别校验，合计保留128条guest帧记录；另附本轮正常Controller的100行原八列样本。

实际QEMU运行约14.425秒，system测试程序约4.56秒，完整构建/镜像/运行链路约273.02秒。大部分时间是构建与镜像准备，不能算作数据处理耗时。

### 7.5 故障、拒绝和测试有效性

保留并通过missing-exec、early-exit、go-closed/EPIPE、no-ready、go-stall、bad-payload、invalid：错误非零传播，已启动子进程回收；忽略TERM的卡住夹具最终由KILL回收。host另验证第二次fork失败只回收已创建的一个child，以及过期deadline即使条件已满足也拒绝成功。

SPSC/CSV测试先在功能缺失时红灯，再实现转绿。CSV契约的负例直接修改真实运行日志，包括源码身份不符、未知版本、删行、计数矛盾、CRC错误、消费区间重叠、处理延迟不足，以及存在drop时把NA改0；均应拒绝，语义校验失败不创建输出目录。

独立只读审查指出CSV原先只检查单行时序，无法拒绝消费区间重叠/配置10ms却finish=start。先取得同一测试的4个确定性红灯，再加相邻消费时间与delay下界，修复后通过。ring核心/记录所有权/终止竞态最终审查未发现重要未解决问题；审查者没有运行测试，不把审查判断当实测。

另在临时目录编译两种错误实现：允许满队列继续取得写槽、破坏uint64游标回绕。两者都被ring合同确定性拒绝，生产源码未被变异覆盖。


## 8. 这些结果能说明什么

本次结果证明的是本次配置和已测范围内的SPSC规则与真实跨进程装配：空不读、满不覆盖在读槽、释放后可复用、两类回绕后仍能保持FIFO和内容一致；慢消费者可以引发可计数的full drop；结束时已发布帧排空，记录与汇总相符，CSV能够由独立的契约校验器导出。

它为后续四类工作负载、Perception→Controller摘要通路和受管buffer提供原生共享内存基线。以后比较“普通共享”与“受管共享”时，可以固定同一数据流和测量方式，避免把共享内存本身的收益全部算成内核管理收益。

本次不证明硬实时保证、吞吐提升、端到端零拷贝、真实模型准确率、NPU加速、内核配额或job lease正确性。仅有功能场景，没有同配置>=10次独立性能重复，也没有完整帧大小/N/FPS矩阵或完整system套件。具体drop数和延迟受调度影响；不把本轮较小的数值当成优化结论。

当前Controller仍未读取perception摘要，不能声称控制闭环已经打通；CRC也不能证明真实传感器数据含义正确。

## 9. 要与xmj交流什么

用户已选择先固定lcr侧，实际还没有向xmj发送消息或取得团队确认。本次提供一份可审阅交接清单、规范、校验器与真实样本，避免只有口头字段约定。

优先请xmj确认以下事项：

1. 是否按Controller job表、sensor frame表分别解析，保留原八列与新十列及uint64范围。
2. NA如何进入分析工具；drop行不能以0时间参与分位数，不能被删掉导致分母改变。
3. frame drop与Controller skipped分别记账；消费延迟与服务损失同时报告，不只画成功帧漂亮曲线。
4. run_id、源码SHA、环境、配置、原始日志、CSV与summary怎样对应；外层实验manifest补完整QEMU参数与工具版本。
5. 时间是guest单调ns，host与guest不直接相减；处理结束数据年龄不冒充Controller AoI。
6. 用normal/slow/wrap真实样本试解析，确认CRC和计数；明确analyze工具的输入路径与输出字段。
7. 若需更改字段或语义，先约定版本，保留旧数据身份；记录双方确认日期与对应提交之后，才标团队共同冻结。

详细文件：`docs/lcr-xmj-csv-v1-handoff-20261117.md`，其中附可转发说明。此对齐是因为xmj负责采集/分析工具和报告主线，lcr负责guest数据生产；不代表把lcr实现交给xmj重写，也不代替后续buffer/job租约协议。

## 10. 如何复现

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host --target all runner-peer-fixture ring-contract-test
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_runner.py --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_spsc.py --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_controller.py --binary build/controller-host/wl-controller -v
```

真实guest：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --log ../../build/logs/spsc-guest-20261117.log
```

标准入口继续调用cargo xtask，扩展跨目录源码指纹，并核对runner组合源码身份与Controller源码身份。测试使用逐用例rootfs副本，正常启动的基础rootfs不会自动装入这些程序；已安装到所用guest后可直接运行wl-runner。

导出某个成功guest场景，例如slow，输出目录需尚不存在，以免覆盖旧证据：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 source/tgoskits/apps/starry/embodied-runtime/telemetry/csv_v1.py \
  --log build/logs/spsc-guest-20261117.log --case slow \
  --out build/spsc-reexport-slow-001 --run-id guest-slow-001 \
  --environment starry-qemu-riscv64 \
  --expected-source-sha 4022587d55400aa695a17752127675b4c0c0612f51d9671cef6aa88ba6256c3e
```

交付样本已导出，不必为了阅读报告重新运行。旧样本使用其对应源码身份；修改生产代码后重新运行时应使用新的已验证身份。


## 11. 下一步与尚未完成的机制

先把perception的输出摘要交给Controller，加入有上限的Background以及pipe复制对照，继续校准CPU工作量与实验条件。随后接入quota、代际句柄、受管对象及slot/job lease：lcr负责数据资源，xmj负责异步job的持有/完成，hmb负责公共manager和退出/MM钩子。当前SPSC在同步处理结束后释放槽，不能直接把指针交给异步后端后立即释放。

CSV v1应先交xmj用实际工具确认；不在确认之前私改列或声称分析集成完成。

## 12. 专有名词和缩写

| 名词 | 含义与本次用途 |
| --- | --- |
| WSL | Windows Subsystem for Linux，Windows上的Linux开发环境。 |
| host / guest | Ubuntu承载侧 / QEMU中的StarryOS；两者测试证据和时钟不能混用。 |
| QEMU / RISC-V64 | 模拟运行工具 / 本次64位RISC-V目标。 |
| wl / workload | 工作负载；runner管理，sensor生产，perception消费。 |
| SPSC | Single Producer Single Consumer，单生产者、单消费者。 |
| ring buffer / slot | 环形缓冲区 / 固定槽位；有限积压与循环复用。 |
| prod / cons / cursor | 成功发布/释放计数及其游标；不同于计划frame_seq。 |
| wrap-around / UINT64_MAX | 回绕 / 64位无符号最大值18446744073709551615。 |
| FIFO | First In First Out，成功发布的帧按先后消费，不是SCHED_FIFO调度策略。 |
| payload / metadata | 数据字节 / 描述帧序号、CRC、时间等信息。 |
| ACK | acknowledgement，消费完成/释放的确认；本次cons游标承担累计确认。 |
| atomic / Release / Acquire | 原子操作及发布/获取内存序；使写入先于观察、读取先于复用。 |
| lock-free | 无需进程私有软件锁的原子实现；本次检查共享地址上的支持。 |
| memfd / fd / mmap | 匿名内存文件 / 文件描述符 / 内存映射；承载跨进程共享。 |
| fork / exec / PID | 创建子进程 / 替换执行程序 / 进程编号；复用前一步启动链。 |
| barrier / READY / GO | 启动屏障 / 准备好 / 开始许可。 |
| epoch / deadline | 共同起点 / 共同截止点；这里均为单调时间，不是日期。 |
| CLOCK_MONOTONIC / ns | 单调时钟 / 纳秒；1ms=1000000ns。 |
| drop-new / dropped_full | 满时丢新帧策略 / 对应计数；不覆盖在读槽。 |
| CRC32 | Cyclic Redundancy Check，32位循环冗余校验；检测内容损坏。 |
| CSV / schema / v1 | Comma-Separated Values / 字段及语义契约 / 第一版。 |
| NA | Not Applicable/Not Available，本契约中明确未发生/不适用，不等于数值0。 |
| run_id / manifest / SHA-256 | 运行标识 / 元数据清单 / 内容摘要；关联样本、配置和构建身份。 |
| AoI | Age of Information，信息年龄；需说明在哪个观察点计算。 |
| skipped / late | Controller跳过的计划周期 / 已执行但完成超期；不是frame full drop。 |
| fixture / mutation | 测试夹具 / 故意破坏逻辑以核对断言有效性。 |
| quota / generation / lease | 配额 / 对象代次 / 在途使用保留；均为后续受管机制，本次未实现。 |
| UAF | Use After Free，释放后使用；以后异步job租约要避免此问题。 |
| ABI / UAPI | 二进制接口 / 用户空间接口；WL02私有结构不是稳定内核接口。 |

## 13. 证据、交接包与版本管理

证据目录：`build/spsc-evidence-20261117/`。

- `manifest.json`：基线、环境、21个源码/构建/测试/契约输入哈希、guest日志身份和实际场景数。
- `host-normal/slow/wrap`、`guest-normal/delayed-ready/slow/wrap`：每份都有frames.csv与manifest.json，记录具体环境，不混成一组重复实验。
- `guest-controller-jobs.csv`与`guest-controller-manifest.json`：保留本轮正常Controller原八列100行，未虚构帧关联。
- `summary.json`：由已导出CSV计算的计数、成功帧序号、时序均值/最大值。
- 原始host日志同目录；真实guest原始日志为`build/logs/spsc-guest-20261117.log`。

| 日志 | 说明 |
| --- | --- |
| build/logs/spsc-host-20261117.log | SPSC/CSV两项行为方法，包含实际三场景与真实日志负例。 |
| build/logs/spsc-runner-host-20261117.log | 原runner五项回归。 |
| build/logs/spsc-controller-host-20261117.log | 原Controller七项回归。 |
| build/logs/spsc-red-20261117.log | 实现前缺功能/参数的红灯。 |
| build/logs/spsc-csv-order-red-20261117.log | CSV重叠/延迟检查修复前同一测试的红灯。 |
| build/logs/spsc-mutations-20261117.log | 两种错误ring实现被合同拒绝。 |

Windows交付：

- `D:/core/EmbodiedOS-Sim_lcr_SPSC与CSVv1_实现与测试报告_20261117.md`
- `D:/core/EmbodiedOS-Sim_lcr_CSVv1规范_20261117.md`
- `D:/core/EmbodiedOS-Sim_lcr_xmj对齐清单_20261117.md`
- `D:/core/EmbodiedOS-Sim_lcr_CSVv1交接包_20261117.zip`

ZIP包含规范、校验器、报告、对齐清单、真实样本/manifest、原始guest日志与验证日志；包中delivery.json给出实际本地提交号。报告与规范Windows副本和仓库文件字节一致。


按此前约定保留本地lcr提交，不进行GitHub推送。报告与规范在git中，原始实验CSV/日志在本地证据和交接包中；不修改原projects副本，不删除已有构建资产。
