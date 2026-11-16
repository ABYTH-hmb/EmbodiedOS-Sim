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

测试复用 system 的 RISC-V64、4 vCPU、512 MiB 配置和隔离 runner，在一次启动中保留Controller默认周期、过载、非法输入三种情形，并执行下文runner九种情形。CMake 从本应用目录构建生产程序到 `/usr/bin/wl-controller`，测试驱动安装到 `/usr/bin/starry-test-suit`；不修改公共 runner 或内核。测试框架注入的是逐用例 rootfs 副本，不会自动把程序安装进正常启动所用的基础 rootfs。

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

## wl-runner：先连通两个 guest 进程

`wl-runner` 是父进程，`wl-sensor` 和 `wl-perception` 是两个 fork 后 exec 的独立子程序；同一 StarryOS、总计三个应用进程。当前 sensor 生成确定性字节，perception 按序号验证每个字节，尚未接传感器、图像或模型。

父进程创建 memfd 并定长；创建两组独立 READY/GO 管道；fork 后对所有 fd>=3 设置 CLOEXEC，再只放行 shared/READY-write/GO-read 三个 fd，传实际号码给 exec。标准输入/输出/错误（0/1/2）保留。子程序重新 MAP_SHARED 映射，校验长度、版本和原子 lock-free 支持，才报告 READY。父收到两次 READY 后发布未来50ms的共同 epoch，再逐个发送 GO；子进程以 CLOCK_MONOTONIC 绝对等待该起点，记录实际 start，不重置 epoch。共同起点不保证同一 CPU 时刻执行。

单槽协议传32帧，每帧256字节。sensor Acquire 观察上次 ack 后写 payload，Release 发布 published；perception Acquire 观察发布，核验全部字节后 Release ack。没有 ACK 就不能覆盖单槽。这是有限的单生产者/单消费者握手，还没有 ring、帧丢弃策略、真实感知计算或内核受管 buffer。

父等待子退出并核验计数、时间和状态。错误时先 TERM，100ms 后必要时 KILL，有界 WNOHANG 回收（KILL 后上限1s）；进程不可回收时明确输出 cleanup incomplete、非零退出。只管理直接子进程，假设这些受信任的工作负载不另起后代；system 测试的 PID namespace 是外层清理保护。父忽略 SIGPIPE，使 GO 的 EPIPE 进入清理；子 exec 前恢复默认 SIGPIPE。

在已安装这些程序的 guest 中：

```sh
wl-runner
wl-runner --timeout-ms 3000
wl-runner --help
```

默认两个子程序位于 `/usr/bin`，`--sensor PATH`、`--perception PATH` 可显式指定路径；超时100..30000ms，默认3000ms，从共享区初始化起覆盖启动与传递，不包括失败清理的额外宽限。成功必须有 `RUNNER_SUMMARY result=ok spawned=2 reaped=2 published=32 ack=32` 和 `RUNNER_OK`，仅凭出现 CONFIG 不能判通过。子进程时间与 PID 在 `RUNNER_CHILD` 中记录。stdout 输出错误同样返回非零。

主机新增定向检查：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host --target all runner-peer-fixture
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_runner.py --build build/controller-host -v
build/controller-host/wl-runner --sensor "$PWD/build/controller-host/wl-sensor" --perception "$PWD/build/controller-host/wl-perception"
```

`runner-peer-fixture` 是测试专用故障程序，不随正常应用 install 安装；system 测试会显式安装它。场景包括正常、延迟 READY、缺失 exec、早退、GO 无读端、READY 卡住、GO 后卡住、错误数据和非法输入。host另有第二次fork失败注入，证明只启动一个子进程时也能回收。

前述 `run_guest.py` 入口现在同时核对 Controller 的单文件 SHA-256 和 runner/peer/shared/CMake 的组合源码身份；缓存指纹涵盖 workloads 和 tests 外部源码。复用同一次 QEMU 启动保留原 Controller 三场景，再执行 runner 九场景。共享协议只供同一次构建的程序使用；不能混用旧版本 peer，也不承诺外部 ABI 稳定。

本机 Ubuntu20.04/固定musl头文件缺少 `SYS_close_range` 宏，程序对 x86_64/RISC-V64 使用 Linux v6.12 UAPI 中的436及 CLOEXEC=1<<2，优先采用已有系统头宏；不对其他缺宏架构猜编号。StarryOS 已有对应入口，本次不改内核；不支持此系统调用时明确失败，不静默退化为泄漏fd。
