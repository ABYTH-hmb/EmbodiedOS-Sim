# Embodied Runtime：Controller 与双进程共享基线

当前实现为有限运行的 C11 用户态 CPU 负载 `wl-controller`，在 guest 中测量绝对周期释放、实际响应、线程 CPU 消耗和 skipped。它尚未读取感知摘要、计算执行器控制、注册 Embodied 画像或使用受管缓冲，不代表机器人闭环已经完成。

## 构建和 guest 验证

在本机 Ubuntu 中：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --log ../../build/logs/controller-guest.log
```

测试复用 system 的 RISC-V64、4 vCPU、512 MiB 配置和隔离 runner，在一次启动中保留Controller默认周期、过载、非法输入三种情形，并执行下文runner十一种情形及ring合同。CMake 从本应用目录构建生产程序到 `/usr/bin/wl-controller`，测试驱动安装到 `/usr/bin/starry-test-suit`；不修改公共 runner 或内核。测试框架注入的是逐用例 rootfs 副本，不会自动把程序安装进正常启动所用的基础 rootfs。

已有程序被安装到所用 guest 后，可执行：

```sh
wl-controller
wl-controller --jobs 12 --period-ns 1000000 --work-ns 3500000
wl-controller --help
```

默认 planned=100、T=D=10 ms、目标线程 CPU 工作 1 ms；起点延后 100 ms。支持 jobs=1..100000、period-ns=1..60000000000、work-ns=1..1000000000，允许 work>T 以制造过载。所有数字为正十进制整数。程序不主动改变调度策略，在 CONFIG 中记录实际 Linux 策略编号；策略 0 表示 SCHED_OTHER（本项目 Fair 基线）。

## 测量契约

- 计划释放始终为 epoch+k*T，用 CLOCK_MONOTONIC 的 TIMER_ABSTIME 等待，EINTR 重试。
- 以 CLOCK_THREAD_CPUTIME_ID 的真实增量决定工作终止，包含测量循环和调用开销；不以睡眠或墙钟代替 CPU 消耗。
- 每周期保存 release/start/finish/exec/job_seq；执行期间不打印，完成后统一输出。
- 已完成后跳过所有 release<=finish 的后续计划点，统计 skipped，禁止重新设置 epoch 或赶跑未标记积压。
- late 按 finish>release+D 判定；planned=executed+skipped，未按期服务比例=(late+skipped)/planned。
- CPU 时钟失败、倒退或无有界进展时非零退出，不静默降级。进展 watchdog 为 work*100+1 秒的单调时间限额，超限说明本轮无效，不生成成功样本。
- CSV 第一行是 CONFIG，接着表头及样本，最后 SUMMARY。task_class=unmanaged、mode=NA、drop_flag=NA 明确表示这些机制尚未接入，不把未知值伪写成零。
- API 时间单位均为 ns。分辨率输出来自 clock_getres，不等于实测精度或硬实时保证。exec 的目标停止点可能因检查粒度/计账分辨率而超调，需从数据报告实际偏差。

CSV 表头：

```text
release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
```

CONFIG/SUMMARY 是具名元数据行，分析时先分离；样本本身为 CSV。序号有间隔时代表跳过，不能只用相邻输出行号推算释放时刻。纯测量中存在 late/skipped 不自动让进程失败；契约违反、时钟失败、非法输入、内存或输出错误会非零退出。

## 主机快速检查

主机测试验证 CLI 和算法契约，不替代 guest 时钟/运行时证据：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_controller.py --binary build/controller-host/wl-controller -v
```

七项行为检查涵盖完整有限运行、过载跳过、非法参数、libc 调度查询占位兼容、CPU 时钟失败、跨目录源码缓存失效及 guest 入口的身份/退出状态传播。时钟错误通过主机 LD_PRELOAD 测试夹具触发，生产程序没有测试专用开关。guest 驱动独立检查真实输出、策略、计划序列、CPU/墙钟关系和退出状态。

本次已在此基础上增加下文launcher；后续lcr工作是共享ring和感知摘要；不要将本次结果表述为三项内核创新已经实现。

本机交叉工具链的 sched_getscheduler() libc 封装反汇编为直接返回 ENOSYS，未发出 ecall。生产程序使用系统头中的 SYS_sched_getscheduler 直接查询当前线程，失败仍非零退出；不伪填 Fair，也不修改内核。主机夹具保留该占位情形的失败/修复证明。

## 缓存与源码身份

上游 system rootfs 缓存扫描 test-suit 下的 case 树，生产程序位于 apps 中。run_guest.py 先将应用 CMake/C/头文件内容指纹写入 case 内的本地忽略文件，再调用标准 cargo xtask；最后核对 guest CONFIG 的 source_sha256 与当前生产 C 文件一致，避免把旧二进制当新结果。该文件不进 git，无需改公共运行器。

若需要直接使用 cargo xtask 或运行完整 system 组，先执行 `python3 apps/starry/embodied-runtime/tests/run_guest.py --prepare-only`。CONFIG 的源码哈希是构建身份，不是任务数据校验值。

## wl-runner：有界SPSC与帧CSV v1

`wl-runner` 是父进程，`wl-sensor` 和 `wl-perception` 是两个fork后exec的独立子程序，同一StarryOS、总计三个应用进程。复用memfd、fd白名单、READY/GO、共同CLOCK_MONOTONIC epoch和有限退出回收；本次不改内核。sensor生成确定性字节，perception逐字节与CRC校验，不接真实传感器/模型，Controller尚未消费摘要。

共享协议已由WL01单槽升级WL02多槽，必须统一重建三程序。`published`/`ack`内部是64位成功入队/释放游标；占用按无符号差值计算，支持回绕。生产者Acquire观察ack后借用空槽，写完再Release发布；消费者Acquire观察发布，读完、处理和校验后才Release释放。满时只丢本次新帧并计数，不写槽、不推进消费位置。frame_seq每个计划采样点递增，成功入队游标只在成功发布时递增。结束时排空，不把尾帧当丢帧。

父进程在全部回收后输出FRAME_CSV_V1_BEGIN/END中的逐帧CSV，期间无逐帧控制台输出。`RUNNER_SUMMARY result=ok`和`RUNNER_OK`还要求planned=published+dropped_full、published=ack、每个计划点恰一行且时间/状态有效。错误场景保持非零、先TERM后必要时KILL、有界WNOHANG回收；仅管理直接子进程，不是通用容器管理器。

### 参数与运行

| 参数 | 默认与范围 |
| --- | --- |
| --frames | 32，1..256；记录空间有固定上限。 |
| --slots | 4，只允许2/4/8/16。 |
| --period-ns | 1000000（1ms），1..1000000000。 |
| --consumer-delay-ns | 0，0..1000000000；墙钟等待模拟慢处理，不是CPU工作量。 |
| --cursor-start | 0，uint64；可用接近UINT64_MAX的值验证回绕。 |
| --timeout-ms | 3000，100..30000；覆盖初始化后的启动与传递，清理另有宽限。 |
| --sensor / --perception | /usr/bin/wl-sensor、/usr/bin/wl-perception；可显式指定。 |

sensor按epoch+k*T绝对等待，每个计划点尝试一次；晚到保留实际sample，不重设epoch。这与Controller的skip模型不同。满丢新帧是正常策略，不应因为出现drop就判程序失败；损坏、时序非法、超时或回收失败必须失败。

在已安装程序的guest中：

```sh
wl-runner
wl-runner --consumer-delay-ns 10000000
wl-runner --cursor-start 18446744073709551612
wl-runner --help
```

主机定向检查：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host --target all runner-peer-fixture ring-contract-test
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_runner.py --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_spsc.py --build build/controller-host -v
build/controller-host/wl-runner --sensor "$PWD/build/controller-host/wl-sensor" --perception "$PWD/build/controller-host/wl-perception"
```

真实guest仍使用前述run_guest.py入口。已有Controller三场景和runner九场景保留，增加slow、wrap两种跨进程数据场景及确定性ring合同，复用一个system程序、一个QEMU启动。测试夹具不随正常应用install安装，system测试显式装配。满/在读槽保护与回绕有确定性合同；慢消费者的具体drop数依调度变化，不拿固定数量作性能保证。

### CSV与xmj交接

[CSV v1规范](telemetry/CSV_V1.md)固定Controller八列与独立frame十列、NA、CRC、时钟域和分母。状态是lcr本地冻结，xmj尚未确认；未改xmj所有的tools/analyze。`telemetry/csv_v1.py`严格验证完整成功日志，按指定期望源码身份导出frames.csv和manifest.json；详见规范命令。日志原文、CSV、manifest均应保留，原始实验CSV不进git。

构建身份覆盖runner、peer、共享协议、ring和生产流实现；缓存指纹额外覆盖telemetry Python。旧版WL01不可与WL02混用。当前不包含内核quota、代际句柄、job lease或异步AI。Background与pipe模式见下文。

本机旧头文件缺少SYS_close_range宏，对已使用的x86_64/RISC-V64沿用Linux v6.12编号436及CLOEXEC=1<<2；已有StarryOS入口不变。父忽略SIGPIPE以清理GO/EPIPE，子exec前恢复默认策略。

## Background、pipe与CPU校准（2026-11-17）

私有共享布局已升级WL03，统一重建全部程序。原两进程shm模式保留，增加可选Controller和Background；角色为sensor/perception/controller/background，共2..4个child加父runner。Controller使用共同epoch，继续输出原八列CPU样本；它仍未读取perception摘要。

### 可选参数

- `--transport shm|pipe`：默认shm。pipe把272字节packet（16字节seq/CRC/长度及256字节payload）实际写入/读出O_NONBLOCK管道；共享槽只保留同N的准入/metadata，pipe模式不写共享payload。
- `--controller PATH`：加入周期Controller，默认100次、T=D=10ms、目标CPU1ms，按原skip规则记录。
- `--background PATH`：加入Background，默认固定1MiB工作集、work1ms/period10ms、至多1000周期；前台完成后主动停止。
- `--background-memory-bytes 0..33554432`、`--background-work-ns 1..10000000`、`--background-period-ns 1..1000000000`：仅在启用Background时使用，work必须<=period。

已安装这些程序的guest示例：

```sh
wl-runner --transport pipe
wl-runner --transport shm --controller /usr/bin/wl-controller --background /usr/bin/wl-background
wl-runner --transport pipe --controller /usr/bin/wl-controller --background /usr/bin/wl-background --background-memory-bytes 1048576
wl-background --cycles 8 --memory-bytes 1048576 --work-ns 100000 --period-ns 1000000
```

Background独立运行可选cycles=1..1000及timeout-ms=100..30000，默认32周期/3000ms。SIGTERM/SIGINT只设停止标志，工作和等待边界检查，正常释放固定工作集再退出。peer模式共用runner的stop/deadline；前台结束后stop，异常仍TERM→KILL→WNOHANG回收。单线程周期CPU目标、固定工作集和有限运行属于用户态边界，不是内核强制CPU配额、RSS/地址空间上限或锁页保证。CPU检查有粒度超调；总CPU还包含初始化/打印等额外开销。

shm和pipe沿用同N的SPSC准入、帧内容、CRC、满丢新帧、有限排空和CSV v1列。pipe helper处理短读写/EINTR/EAGAIN/EOF/期限，完整packet写入后才发布槽描述。它是“pipe数据复制+共享metadata”的对照，不是取消全部共享元数据的纯pipe程序。

SUMMARY增加pipe_write_bytes、pipe_read_bytes，各为完整成功帧272*N；copied_payload_bytes按write/read两个用户/pipe边界合计512*N，只计payload，不是内核所有memcpy次数/字节的实测。shm这些计数为0，不据此声称端到端零拷贝。

CPU工作抽到cpu_work.c供Controller与Background复用，按CLOCK_THREAD_CPUTIME_ID控制，小块检查减少末端粒度；独立墙钟watchdog拒绝CPU时钟无进展，不用sleep冒充CPU。CPU采样/系统调用本身算入测得CPU工作；不能将目标参数视为精确WCET。

校准工具telemetry/cpu_calibration.py读取真实Controller CSV，校验配置、seq/skip/尾部到期/late/汇总/源码身份，输出误差分布。误差为abs(exec-target)/target，默认10%（100000ppm），默认测量模式不把超差变成无效数据；--require-all在任何已执行样本超差时返回3并保留报告。缺失/不合法样本返回1，不生成校准通过。

主机新增检查：

```bash
cmake --build build/controller-host --target all runner-peer-fixture ring-contract-test loads-contract-test
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_loads.py --build build/controller-host -v
```

CSV v1列不变；元数据新增transport、可选角色与Background摘要，需使用更新的csv_v1.py。旧校验器可能拒绝新四负载日志；旧v1帧表仍可由新校验器读取。源码身份现统一覆盖全部生产源码与CMake，Controller不再只哈希入口C文件。给xmj的旧列约定保留，新增元数据与计数字段需另行对齐，不声称团队已确认。


## 原生 A/B 与 G0 验证（2026-11-18）

`wl-runner --baseline A|B --cpu 0 --runtime-hi-ns 2000000` 自动启用四角色。A全部Fair、pipe复制；B的Controller与必要Perception使用原生SCHED_DEADLINE，runtime=C_HI、D=T=10ms，其余两角色保持Fair，数据走memfd ring。两组Controller工作仍1ms/10ms、100个计划点，Background与帧配置相同。A中的C_HI是对照画像，不具有Fair预约效果；B也未注册Embodied画像，CSV仍写unmanaged/NA。Perception的2ms/10ms是预约参数，不是其逐帧处理循环的实际周期或WCET。本阶段没有AI作业队列仲裁。

peer在READY前用raw syscall绑定、设置策略、回读sched_attr和完整affinity；任何失败整轮非零退出并回收，不回退Fair。父只在成功后输出四条RUNNER_SCHED。新私有布局WL04要求五个程序统一重建，CSV八/十列保持v1，新增组别/预算/CPU信息在元数据中。

上游ax-task的root-domain准入要求Deadline的亲和性覆盖所有在线CPU。因此原4CPU入口上`--cpu 0`的B组应拒绝；不能通过修改EDF/CBS或偷偷扩大mask来冒充单核实验。正向A/B使用独立、显式的单CPU测试配置，同时令构建max_cpu_num=1和QEMU -smp1；它复用同一测试程序、CMake安装及PID/mount namespace运行器。不同拓扑结果单列。

```bash
# 在仓库根目录，先source build/wsl-env.sh，再进入source/tgoskits。
python3 apps/starry/embodied-runtime/tests/run_guest.py --single-cpu --embodied-feature off --log ../../build/logs/native-g0-off-20261117.log
python3 apps/starry/embodied-runtime/tests/run_guest.py --single-cpu --embodied-feature on --log ../../build/logs/native-g0-on-20261117.log
python3 apps/starry/embodied-runtime/tests/run_guest.py --embodied-feature off --log ../../build/logs/native-g0-smp-20261117.log
cargo xtask starry test qemu --arch riscv64 --list
```

`--embodied-feature`通过项目支持的FEATURES环境传参，`on`启用starryos/embodied并透传到starry-kernel；`off`显式清空额外features，保持基础build配置。默认内核不编译/注册embodied模块和/dev/embodied节点；此前无条件暴露的骨架现在需要显式开启。手动构建也可用`FEATURES=embodied cargo xtask ...`。测试期待值和缓存指纹同步，不能只修改测试期待而不改构建features。

G0用例检查五个程序可执行；feature关闭时节点必须ENOENT，开启时直接调用现有只读GET_VERSION/GET_INFO，分别核验返回8/32字节和ABI版本1，不改变设备协议与计数。没有实现新的内核资源管理或混合关键级调度。

`telemetry/ab_v1.py`从同一启动日志导出baseline-A/B各一轮，严格拒绝预算/画像/策略/亲和性/源码不匹配，保留逐帧与逐job CSV。`tests/check_g0.py`核对off/on、SMP拒绝与测试清单的四项G0证据，另外报告CPU精度。详见两份lcr报告。G0四项形式通过不代表默认1ms已达到每样本10%精度；严格CPU校准和正式每配置>=10独立run仍是单独要求。
