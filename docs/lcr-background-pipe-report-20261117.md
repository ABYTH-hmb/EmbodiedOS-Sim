# lcr：Background、pipe复制、有限停止回收与CPU工作量校准报告

日期：2026-11-17（北京时间）。开发目录：`/home/oslab/core_race/EmbodiedOS-Sim`，WSL Ubuntu-20.04-D，本地分支lcr；本次基线5aff0d4。

## 1. 结果与完成边界

已实现受限Background、真实pipe复制路径、2～4进程联合启动与有限停止回收、共享CPU工作函数及严格校准工具。**功能测试通过：host 19项，StarryOS guest 21个场景加3个合同检查；默认1ms CPU目标的全样本10%精度要求仍未达到。** 20ms探针最终复验31/32达标，仍不能保证全样本精度。

本次继续在用户态实现，不修改内核源码、CPU调度策略或配额模块。构建时重新生成StarryOS内核和rootfs不等于修改内核。原projects副本及xmj所有的tools目录保持原状；按此前约定只保留本地lcr提交，不推送。

前几步分别解决可信周期测量、双进程共享/屏障/回收、SPSC边界和CSV v1；本次补上可控的后台干扰、真实复制对照及多工作负载执行环境。Controller现在可以与Sensor、Perception、Background共用epoch联跑，但仍未读取perception摘要，不是机器人完整闭环。

## 2. 做了什么，各有什么用

| 交付 | 实际行为 | 为什么需要 |
| --- | --- | --- |
| wl-background | 固定工作集、周期CPU工作、有限周期/期限、停止标志和信号退出 | 可复现地施加CPU/内存访问干扰，避免无限分配或无限后台进程。 |
| pipe传输模式 | 真实write/read固定packet，处理短IO/EAGAIN/EOF/期限 | 与原生共享payload形成可审计的数据传输对照。 |
| 可选四负载runner | sensor/perception/controller/background同时READY/GO并按共同epoch开始 | 将初始化时差与运行期干扰分开，并统一失败传播。 |
| 正常/异常停止回收 | 前台完成后请求Background停止，异常TERM→KILL，有界waitpid回收 | 不把后台遗留和下一轮实验混在一起。 |
| 共用CPU工作函数 | 按线程CPU时钟执行，小块检查并有独立墙钟watchdog | Controller和Background使用同一测量规则，不用sleep代替CPU。 |
| CPU校准与严格门禁 | 验证真实CSV，计算目标误差、分位数、超差数；严格模式非零 | 明确参数目标和实际消耗之间的差距，防止把超差当达标。 |

## 3. Background的CPU/内存上限到底是什么

### 3.1 内存工作集

程序只申请一次指定大小的工作集，允许0..33554432字节（32MiB），默认1MiB。calloc初始化全部字节，通过volatile逐页写入及末字节触碰，放在READY前；周期工作中用受控索引访问这块内存，不再扩容，退出free。

这限制的是本程序申请的工作集，不是整个进程的RSS、地址空间或内核全局配额。程序/栈/libc/内核对象仍有额外开销，预触碰也不等于mlock、DMA pin或未来永不缺页。没有引入RLIMIT/cgroup，也没有实现受管buffer的quota。

### 3.2 CPU与运行边界

| 配置 | 默认或上限 |
| --- | --- |
| 单周期CPU目标work_ns | 默认1ms，必须>0且<=10ms、<=period。 |
| period_ns | 默认10ms，最大1s。 |
| 周期数 | 独立运行默认32，允许1..1000；runner模式上限1000并可提前停止。 |
| 运行期限 | 独立运行默认3000ms，可设100..30000ms；runner模式共用父进程deadline。 |
| CPU执行上下文 | 单进程单线程，不主动改变调度策略/亲和性。 |

work=1ms、period=10ms表示名义工作占比10%，不是强制CPU配额或实测固定利用率。线程CPU时钟检查存在粒度，实际工作可能超调；初始化、测量和输出也有额外CPU成本。周期数和墙钟期限保证任务可结束，但不能代替内核预算强制执行。

独立Background的运行期限从工作集准备后开始；runner的共同期限在派生子进程前设置，包含子进程初始化。SIGTERM/SIGINT的handler只设置sig_atomic_t标志；工作块和等待边界检查停止，不在信号handler里打印或释放内存。

### 3.3 如何停止

正常联跑时，父先确认Sensor/Perception及可选Controller都已成功退出，再Release设置stop_background；Background Acquire观察后停止当前/后续工作，报告完整或部分周期，释放工作集、关闭映射/fd并退出。不会先等待Background自然跑完1000周期再发停止，从而形成循环等待。

等待每次最多到下一个约1ms检查点，不因period=1s就延迟整个周期才观察stop。CPU工作同样每小块检查停止。调度暂停仍可能延长观察时间，因此不承诺硬实时停止时延。

异常路径保留父进程TERM、100ms宽限、必要时KILL，再有界WNOHANG回收；只针对已记录的正PID，不用全局pkill。数据传递失败或共同超时时整轮失败，不把Background自己的失败摘要包装为正常停止。程序只管理受信任的直接child，外层system PID namespace是额外兜底。

## 4. pipe复制通路如何实现，如何保持对照条件

### 4.1 传了什么

每个成功帧传送一个固定272字节packet：frame_seq 8字节、CRC32 4字节、payload_bytes 4字节、payload 256字节。C中static_assert大小；这是同次构建的私有本地协议，不是通用跨机器网络ABI。

shm模式直接在共享槽生成payload；pipe模式在局部packet生成payload，实际write到O_NONBLOCK pipe，消费者实际read到局部packet，再核验序号/长度/CRC/全部字节。pipe模式不把payload写进共享槽，因此无法靠共享payload冒充复制通路。

双方仍使用相同N的SPSC作为准入、顺序和描述信息，保存相同逐帧记录，执行相同满丢新帧策略。这个对照是“pipe数据复制+共享metadata”，不是完全去掉共享内存的纯pipe程序；这样可以固定逻辑容量，避免内核pipe字节容量与ring槽数不同造成混淆。

### 4.2 顺序和失败处理

```text
producer取得空槽
→ 在局部packet生成payload/CRC
→ 完整write packet
→ 保存描述信息与时间
→ Release发布prod

consumer Acquire取得已发布描述
→ 完整read packet
→ 核对header与payload/CRC、完成模拟处理
→ Release释放cons
```

读写循环处理短IO、EINTR、EAGAIN与EOF，每次重试受共同deadline约束。半包未完成不发布描述符；出现错误使整轮失败。父关闭自己持有的数据pipe两端；每个child只对自己的数据端放行CLOEXEC，其他端在exec关闭，避免无用读写引用抑制EOF。

### 4.3 如何计数

对于成功排空的N个已发布帧：

- pipe_write_bytes=272*N；pipe_read_bytes=272*N，包含packet头。
- copied_payload_bytes=2*256*N，分别计算write/read两个用户与pipe边界的payload。
- shm以上三项为0。

它们是边界字节计数，不是跟踪所有内核memcpy得到的实际总复制字节，也不是缓存/物理内存总线流量。shm计数0不代表端到端零拷贝；没有测模型输入准备、DMA或设备路径。

## 5. CPU工作量怎样校准

### 5.1 实际执行机制

Controller与Background共用cpu_work.c。使用CLOCK_THREAD_CPUTIME_ID真实增量决定工作量结束，包含计算、采样和相关系统调用成本；不以墙钟等待或sleep替代CPU消耗。计算采用volatile状态避免被优化删除；Background可在每块访问固定工作集。

从原来每256次计算同时检查CPU和墙钟，改为32次计算的小块CPU检查；墙钟每32次采样轮询以及结束/停止时检查。即使CPU时钟成功返回但完全不前进，轮询次数仍会触发墙钟watchdog，不能无限自旋。CPU时钟失败、倒退或超过墙钟期限都非零传播。

这降低检查粒度，但没有声称消除虚拟化/调度/计账波动。StarryOS的clock_gettime线程CPU分支读取当前线程cpu_time_output的user+system时间；clock_getres返回1ns也不等于本实验达到1ns精度。本次只读核对该路径，没有修改内核计账。

### 5.2 判定规则

校准器读取真实Controller八列CSV，以abs(exec_ns-target_ns)/target_ns计算误差。默认阈值10%=100000ppm；统计min/mean/max、P95/P99误差、阈值内外样本数。分位数采用nearest-rank，样本量和跳过数量保留。

在统计前先核对源码身份、合法配置、精确表头、整数范围、计划网格、CPU与墙钟关系、相邻跳过是否合法、末尾计划点确实已到期、late重算和汇总。这防止删到只剩一个好样本、把其余未来工作伪称skipped后报告校准通过。

默认模式表示测量数据有效，不表示全部误差达标；--require-all对任何已执行样本超差返回3，并保留JSON。数据缺失/不合法返回1，不生成通过报告。实际执行成功、数据合法、CPU误差达标是三个不同结论。

### 5.3 为什么增加较大尺度探针

首轮新实现已经功能通过，但1ms正常样本有11/100超出10%，5ms有1/32超差。没有删除这些样本或放宽阈值，原始日志和初次JSON保留。随后增加20ms工作、50ms周期的独立探针，观察相对误差随尺度变化；原Controller默认1ms/10ms及预算语义没有被偷偷改成20ms。

较大尺度若在本轮达标，也只能作为与hmb讨论等比例调整C/D/T的候选，不代表1ms已达标，更不能把本轮最大值当WCET。单轮数据无法区分所有计时、计账、guest调度与host虚拟化因素，不能据此断言唯一根因。

## 6. 实际结果

最终交付源码在真实guest中复验：一个system程序、一次QEMU启动，**21个场景与3个合同检查通过**；`STARRY_SYSTEM_TEST_SUMMARY total=1 passed=1 failed=0`，总构建/执行253.53秒，QEMU阶段18.80秒。超时、坏数据、启动失败等负例的“通过”表示失败被正确识别并回收，不表示这些工作负载正常成功。此前开发验证日志也保留，不混算为同配置独立性能重复。

### 6.1 数据与生命周期

| 场景 | 发布/消费/丢新帧 | 数据pipe写/读 | 两边界payload计数 | 进程回收/停止 |
| --- | --- | --- | --- | --- |
| pipe | 32 / 32 / 0 | 8704 / 8704B | 16384B | 2/2回收 |
| pipe-slow | 6 / 6 / 26 | 1632 / 1632B | 3072B | 2/2回收 |
| loaded-shm | 32 / 32 / 0 | 0 / 0B | 0B | 4/4回收，Background收到stop |
| loaded-pipe | 32 / 32 / 0 | 8704 / 8704B | 16384B | 4/4回收，Background收到stop |
| background-timeout | 0 / 0 / 0 | 0 / 0 | 0 | 整轮按预期失败，3/3回收，无RUNNER_OK |

loaded-shm：Controller摘要为`CONTROLLER_SUMMARY planned=100 executed=100 skipped=0 late=0 cpu_total_ns=103938600 checksum=251724591313199201`；Background工作集1048576B，完成100周期，部分周期0，stop_requested=1，工作段CPU累计102.1565ms（不含初始化/输出总开销）。

loaded-pipe：Controller摘要为`CONTROLLER_SUMMARY planned=100 executed=100 skipped=0 late=0 cpu_total_ns=104381900 checksum=5942830986803755489`；Background工作集1048576B，完成100周期，部分周期0，stop_requested=1，工作段CPU累计103.7167ms（不含初始化/输出总开销）。

强制超时场景中，挂住的Sensor被SIGKILL回收、Perception被SIGTERM终止，Background非零退出；runner报告3个已创建、3个已回收，测试还确认子PID不再存活。最终日志中Background报告result=failed，即使stop_requested=1也不会把期限失败改成正常停止。独立Background在guest执行8个100µs周期、使用1MiB工作集，有限结束合同通过。

这些结果证明实际pipe数据路径与同容量满丢新帧策略可用，四角色可共享起点并正常停止，选定失败路径能传播并回收。不能由一次32帧结果推出pipe必然比shm慢，也不能由四负载late=0推出1ms CPU目标精确。

### 6.2 最终CPU校准（误差阈值10%）

| 场景 | CPU目标 | 执行/跳过 | 平均实测CPU | 最大实测CPU | P95误差 | 超差样本 |
| --- | --- | --- | --- | --- | --- | --- |
| normal | 1ms | 100 / 0 | 1.030632ms | 1.928300ms | 7.7500% | 5 / 100 |
| overload | 3.5ms | 3 / 9 | 3.554233ms | 3.660200ms | 4.5771% | 0 / 3 |
| calibration-5ms | 5ms | 32 / 0 | 5.029431ms | 5.213500ms | 3.5560% | 0 / 32 |
| calibration-20ms | 20ms | 32 / 0 | 20.094044ms | 22.067400ms | 2.7060% | 1 / 32 |
| loaded-shm | 1ms | 100 / 0 | 1.039386ms | 2.354800ms | 7.3100% | 5 / 100 |
| loaded-pipe | 1ms | 100 / 0 | 1.043819ms | 2.259800ms | 10.6500% | 6 / 100 |

**整份日志的严格校准退出码为3，未通过“所有样本误差<=10%”门禁。** 最终20ms隔离探针也返回3：31/32在阈值内，最大误差10.337%。第二轮20ms曾32/32达标、最大误差2.237%，但最终封包复验出现超差，直接说明不能用一轮好结果承诺稳定精度。初轮5ms也曾有1/32超差。各轮完整日志和JSON均保留，没有挑选最好的轮次充当最终结论。

下一步应先确定实验尺度和误差接受标准，并增加独立重复；若项目要求每样本10%，还要继续定位guest CPU计账/时钟采样/虚拟化因素。默认1ms基线保持原值，没有用20ms替换、放宽阈值或删掉超差样本；当前结果不足以宣称完成严格精度要求。没有把超差归咎于唯一未经证实的根因。

## 7. 测试覆盖及剩余限制

host保留Controller7项、runner5项、SPSC/CSV2项，新增负载5项，共19个行为方法。新增方法覆盖Background非法边界/有限运行/SIGTERM停止、pipe真实payload及字节计数、短读/EOF/EAGAIN超时、CPU停止/停滞watchdog、四负载及失败回收、校准严格门禁和伪造跳过拒绝。合成时钟与20%误差样本只用于host故障/分析契约，不当作guest测量数据。

guest保留旧场景，加入pipe、pipe-slow、loaded-shm、loaded-pipe、background-timeout，增加5ms和20ms校准探针；ring合同、pipe边界合同和独立Background有限运行也在同一个system测试程序执行。依然复用一个聚合批次，没有每个场景单独启动QEMU。

独立只读审查指出校准器最初漏检非法尾部skipped，已先取得红灯再修正；另将复制计数明确为两边界payload合计512*N，runner、validator和测试一致。审查者没有运行测试，源码审查不替代运行证据。

变异测试在临时目录让pipe消费者错误读取共享槽而不是packet、移除Background内存cap；对应行为测试均失败。生产源码没有被变异覆盖。完整原始日志、红灯和失败结果保留。

本次不证明内核资源隔离、Deadline调度效果、HI/LO保护、完整感知闭环、真实NPU性能或统计显著的共享内存收益。只进行了有限功能场景，没有完整535项system回归，没有>=10次同配置独立性能重复。4vCPU和当前轻量Background不等于已制造所有争用工况；有CPU预算参数也不等于硬实时强制预算。

## 8. 代码改动与对前几步的复用

路径均相对source/tgoskits/apps/starry/embodied-runtime：

| 文件 | 作用 |
| --- | --- |
| workloads/wl-background.c | 固定工作集、周期工作、有限停止与摘要。 |
| workloads/cpu_work.c、cpu_work.h | 共享CPU工作、停止和时钟watchdog。 |
| workloads/transport.c、transport.h | 固定packet及有界实际pipe IO。 |
| workloads/wl-runner.c | 2..4角色、额外fd白名单、前台完成后stop、统一回收和复制计数。 |
| workloads/shared.c/h | 私有WL03布局、角色时间、stop/copy计数和配置校验。 |
| workloads/sensor_stream.c、wl-perception.c | 同容量SPSC准入下选择shm或pipe payload。 |
| workloads/wl-controller.c | 复用CPU函数，可作为peer共享epoch，原CSV列和skip策略保留。 |
| telemetry/cpu_calibration.py | 实际目标误差与严格门禁。 |
| telemetry/csv_v1.py、CSV_V1.md | v1列不变，扩展transport/可选角色/Background和copy元数据核验。 |
| tests/loads_contract.c、test_loads.py | 新边界和集成测试；原runner_contract等增强新场景。 |
| CMakeLists.txt、tests/run_guest.py | 统一构建身份和缓存输入，装配新程序。 |

Controller/runner/Background现在统一记录覆盖全部生产源码与CMake的组合SHA，避免抽出公共CPU函数后只记录入口C文件。私有共享布局从WL02升WL03，要求统一重建；CSV v1八列/十列不变，但新角色元数据需要新校验器，不能承诺旧校验器无条件接受四负载日志。

## 9. 如何使用和复现

已安装这些程序的guest可运行：

```sh
wl-background --cycles 8 --memory-bytes 1048576 --work-ns 100000 --period-ns 1000000
wl-runner --transport pipe
wl-runner --transport shm --controller /usr/bin/wl-controller --background /usr/bin/wl-background
wl-runner --transport pipe --controller /usr/bin/wl-controller --background /usr/bin/wl-background --background-memory-bytes 1048576
```

host构建与定向检查：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host --target all runner-peer-fixture ring-contract-test loads-contract-test
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_loads.py --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_controller.py --binary build/controller-host/wl-controller -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_runner.py --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_spsc.py --build build/controller-host -v
```

真实guest：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --log ../../build/logs/loads-guest-20261117.log
```

导出与严格校准（在仓库根目录；输出目录/文件必须尚不存在）：

```bash
APP=source/tgoskits/apps/starry/embodied-runtime
SHA=13ba7f29800f8793562b96d403f5f3fccbe95a9532813fdac2ea233143f3e11e
python3 "$APP/telemetry/csv_v1.py" --log build/logs/loads-guest-20261117.log --case loaded-pipe --out build/recheck-loaded-pipe --run-id recheck-loaded-pipe --environment starry-qemu-riscv64 --expected-source-sha "$SHA"
python3 "$APP/telemetry/cpu_calibration.py" --log build/logs/loads-guest-20261117.log --out build/recheck-cpu-calibration.json --expected-source-sha "$SHA" --require-all
# 本份原始日志的最后一条命令应返回3；JSON中保留超差明细。
```


校准严格状态需单独保存，返回3不应被改成0；功能测试成功也不能代替10%精度门禁。运行旧数据时使用对应旧身份，不与当前源码混算。正常基础rootfs不自动安装测试程序；测试入口使用逐用例镜像。

## 10. 下一步做什么

先根据实际校准结果与hmb对齐控制工作量尺度、C_LO/C_HI和D/T，正常工作必须给预算留裕量，不能work目标恰等于预算并假定永不超调。候选较大尺度要保持组间相同预算和环境，不能只放宽某一组期限。

再做原生sched_setattr/affinity的A/B基线，加入Perception→Controller摘要路径和更系统的Background强度配置；保存transport和新增元数据给xmj更新解析。当前CSV v1仍只是lcr侧约定，xmj尚未确认；本次没有发送消息。

后续quota、代际句柄、VMA/job lease属于受管内核机制，不能用本次固定malloc与用户态周期上限替代。

## 11. 专有名词和缩写

| 名词 | 说明 |
| --- | --- |
| Background | 背景工作负载，用于受控干扰，不是任意无限后台服务。 |
| CPU / RAM / RSS | 中央处理器 / 内存 / 进程驻留集；工作集大小不等于整个RSS。 |
| working set / pre-touch | 工作集 / 预触碰页面；不等于锁页或内核配额。 |
| period / work / duty | 周期 / 每周期CPU目标 / 名义工作占比work/period。 |
| CLOCK_THREAD_CPUTIME_ID | 当前线程累计CPU时钟，区别于墙钟等待。 |
| CLOCK_MONOTONIC | 单调墙钟，用于release、epoch、deadline和watchdog。 |
| watchdog | 无进展或超时保护；CPU计时停滞仍检查独立墙钟。 |
| overshoot / tolerance / ppm | 超调 / 容许误差 / 百万分比；100000ppm=10%。 |
| P95 / P99 / nearest-rank | 95/99分位数 / 本报告所用的向上取整秩选择。 |
| WCET | Worst-Case Execution Time，最坏执行时间上界；观测最大值不等于证明上界。 |
| pipe / packet / payload | 管道 / 固定消息包 / 数据内容；本次packet272B，其中payload256B。 |
| O_NONBLOCK / EAGAIN / EINTR / EOF | 非阻塞 / 暂无可读写空间 / 被信号中断 / 流结束。 |
| fd / CLOEXEC | 文件描述符 / exec时关闭；只放行各child所需端点。 |
| SPSC / FIFO | 单生产者单消费者 / 先来先服务；本次控制相同逻辑槽容量。 |
| CRC32 | 32位循环冗余校验，检测数据完整性，不是模型正确率或安全认证。 |
| shared memory / memfd | 共享内存 / 匿名内存文件，承载准入、记录与shm模式payload。 |
| epoch / READY / GO | 共同起点 / 初始化完成 / 开始许可。 |
| fork / exec / PID | 创建子进程 / 替换程序 / 进程编号；runner保留并回收自己的child。 |
| SIGTERM / SIGINT / SIGKILL | 请求终止 / 交互中断 / 强制终止信号。 |
| sig_atomic_t / atomic Release-Acquire | 信号处理标志类型 / 跨执行上下文的发布与观察顺序。 |
| waitpid / WNOHANG / reap | 等待子进程 / 非阻塞等待选项 / 回收退出状态。 |
| CSV / NA / manifest | 逗号分隔数据 / 未发生或不适用 / 运行配置与身份清单。 |
| SHA-256 / ABI | 内容摘要 / 二进制接口；私有WL03不承诺稳定跨版本ABI。 |
| host / guest / QEMU / WSL | Ubuntu承载侧 / StarryOS运行侧 / 模拟器 / Windows Linux环境。 |
| C_LO / C_HI / D / T | 低/高关键级预算 / 相对截止期 / 周期，本次未实施新内核预算。 |
| HI / LO | High / Low criticality，高/低关键级；本次未验证混合关键级保护。 |
| NPU / DMA | 神经网络处理器 / 直接内存访问；本次没有实际设备数据路径。 |
| mlock / pin | 锁住页面避免换出 / 固定页面供设备等使用；本次预触碰不提供这些保证。 |
| RLIMIT / cgroup | 进程资源限制 / Linux控制组；本次未用其强制限制CPU或总内存。 |
| A/B / affinity / sched_setattr | 两种方案对照 / CPU亲和性 / Linux调度属性接口，属于后续调度基线。 |
| executed / skipped / late | 已执行工作 / 按周期网格跳过过期工作 / 完成超过截止期的工作。 |
| B / MiB / ns / µs / ms | 字节 / 2^20字节 / 纳秒 / 微秒 / 毫秒。 |
| quota / VMA / job lease | 资源配额 / 虚拟内存区域 / 在途任务租约，属于后续机制。 |

## 12. 证据与交付

WSL仓库中的实际材料：

- 本报告：`docs/lcr-background-pipe-report-20261117.md`。
- 原始最终guest日志：`build/logs/loads-guest-20261117.log`；初轮日志：`build/logs/loads-guest-initial-20261117.log`；第二轮日志：`build/logs/loads-guest-second-20261117.log`，对应JSON在`build/loads-evidence-20261117-second-run/`。
- host四组成功日志：`build/logs/loads-{host,controller-host,runner-host,spsc-host}-20261117.log`。
- 红灯/变异：`build/logs/loads-{red,io-red,calibration-red,calibration-tail-red,mutations}-20261117.log`。
- 导出帧CSV及manifest：`build/loads-evidence-20261117/guest-{pipe,pipe-slow,loaded-shm,loaded-pipe}/`。
- 每场景Controller原始八列CSV：`build/loads-evidence-20261117/controller-*/`。
- 最终/初轮校准JSON：`build/loads-evidence-20261117/guest-cpu-calibration.json`、`initial-guest-cpu-calibration.json`。
- 20ms隔离块及严格校验JSON：`build/loads-evidence-20261117/guest-calibration-20ms.{log,json}`；完整日志的失败结果仍保留。
- 源码和交付身份：材料包中的`source-manifest.json`、`delivery.json`、`SHA256SUMS.json`。

最终组合源码SHA-256：`13ba7f29800f8793562b96d403f5f3fccbe95a9532813fdac2ea233143f3e11e`。
最终guest原始日志SHA-256：`35d506b57c1708c7ae56ee0c1f836090d3166018bcff53024a61530ff3203a30`。

交付包附报告、完整相关源码快照、guest测试入口、规范/校准工具、原始日志、CSV与校验清单。包内文件校验可发现材料被改动，但不替代重新运行。git不纳入build产物；本地提交包含源码、测试、规范、计划和报告，提交号另记delivery.json。Windows副本位于`D:\core`，未推送远端。
