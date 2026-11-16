# lcr：wl-runner 双进程共享与启动屏障实现报告

日期：2026-11-16；开发环境：WSL Ubuntu-20.04-D；项目目录：`/home/oslab/core_race/EmbodiedOS-Sim`；分支：`lcr`；开发基线：`2c0f383`。

## 1. 这一步解决什么问题

上一阶段的 `wl-controller` 已能独立产生有限周期 CPU 负载。本阶段要解决的是：真正的多个 guest 工作负载如何被启动、如何取得同一个共享缓冲、如何等彼此准备完成、如何在共同起点开始，以及任何一方失败后谁负责结束和回收。

本次增加父进程 `wl-runner` 和两个独立可执行文件 `wl-sensor`、`wl-perception`。sensor 生成确定性数据，perception 按帧序号逐字节核验，完成32次单槽往返。两个业务进程与父进程处于同一 StarryOS 内，总计三个应用进程；它们不是两个虚拟机，也不保证各占一个 CPU。

最终版本在真实RISC-V64 StarryOS中通过：原Controller三场景与新增runner九场景共12场景，装在一个system测试程序/一个聚合组内、一次QEMU启动完成。正常路径两个子进程均exit=0，published=ack=32，spawned=reaped=2；错误路径按预期非零并回收。主机runner五项行为方法与Controller七项回归检查通过。

当前阶段交付的是可验证的多进程运行基础。后续图像帧、感知摘要、环形队列和受管 buffer 都需要这条启动与通信链路。本次没有修改内核、调度策略或原 Controller 工作算法，没有把测试数据包装成真实传感器输出或模型推理。

## 2. 修改了哪些文件，各有什么用

下列路径均相对 `source/tgoskits/`：

| 文件 | 职责与用途 |
| --- | --- |
| `apps/starry/embodied-runtime/workloads/wl-runner.c` | 创建共享对象与管道，fork/exec、fd放行、READY/GO、共同epoch、退出检查及失败回收。 |
| `.../workloads/wl-sensor.c` | 单生产者，取得上一帧ACK后写下一帧，再发布序号。 |
| `.../workloads/wl-perception.c` | 单消费者，观察发布后逐字节核验，核验成功才ACK。 |
| `.../workloads/shared.h`、`shared.c` | 私有共享布局、参数校验、重新映射、原子同步和有限等待；共同维护协议不变量。 |
| `.../CMakeLists.txt` | 构建、静态交叉链接、安装生产程序；把launcher、peer、协议与CMake输入编入组合源码身份。 |
| `.../tests/test_runner.py` | 主机真实多进程行为、故障传播、部分fork失败、截止边界验证。 |
| `.../tests/runner_peer_fixture.c` | 测试专用延迟/早退/卡住/损坏数据程序；故障开关不进入生产工作负载。 |
| `.../tests/runner_contract.c` | guest独立判定：退出状态、PID、实际时间、共享计数、坏帧拒绝及进程已不存在。 |
| `.../tests/run_guest.py`、`test_controller.py` | 扩展缓存指纹与实际输出源码身份核对，保留原Controller检查和子命令失败传播。 |
| `test-suit/starryos/qemu/system/embodied-runtime/CMakeLists.txt`、`src/main.c` | 把新工作负载装配进已有system子用例，在同一次启动内执行。 |
| `.../README.md` | 构建、运行、输出契约、故障与适用范围。 |

根目录另有本报告及 `docs/superpowers/plans/2026-11-16-wl-runner.md`。原 `/home/oslab/projects` 下的项目副本保持原状。

## 3. fork/exec 与 fd 继承具体做了什么

父进程先 `memfd_create(MFD_CLOEXEC)` 创建匿名内存文件，再 `ftruncate` 设置共享结构的长度，随后 `mmap(MAP_SHARED)` 初始化。内存里有协议标识、结构长度、共同截止时间、epoch、两个进程各自的READY/start时间、published/ack原子序号和256字节payload。

父进程为每个子进程分别建立READY、GO管道，避免多个子进程竞争同一个GO令牌。fork创建子进程并继承fd引用；exec把子进程的程序和地址空间替换成sensor/perception，但保留被明确允许的fd。子程序重新mmap，得到同一个memfd对象的共享视图。双方虚拟地址无需相同，fd号码也只在各自进程里有意义；真正共享的是底层对象。

fd默认采用执行时关闭的原则。fork后的子进程用 `close_range(3, UINT_MAX, CLOSE_RANGE_CLOEXEC)` 标记所有非标准fd，包括runner调用者可能带来的fd，再只清除共享memfd、自己的READY写端、自己的GO读端这三个fd的CLOEXEC。它们的实际号码通过argv传入；标准输入/输出/错误0、1、2保留。其余管道端在exec时关闭，父进程也关闭不使用的端点，避免无用引用阻止EOF。

子程序启动后校验参数、fd有效性及CLOEXEC状态、文件长度、协议标识、结构长度与lock-free原子支持，再报告READY。测试额外打开一个无关fd，让延迟启动夹具验证其在exec后已关闭，证明放行范围确实有效。

为什么这样做：只在两个程序中写相同的数字，例如fd=3，不会让它们自动共享；只fork不exec也不能证明未来独立程序的装配。现在已经把程序替换、描述符继承和重新映射串成了真实链路。

## 4. 启动barrier如何工作，为什么需要

```text
runner                         sensor                      perception
创建memfd、两组管道
fork + exec -----------------> 校验fd、重新mmap
fork + exec ---------------------------------------------> 校验fd、重新mmap
        <--------------------- READY
        <------------------------------------------------ READY
收到两次READY
发布 epoch=当前单调时间+50ms
GO --------------------------> 等待共同epoch
GO -----------------------------------------------------> 等待共同epoch
                               记录实际start               记录实际start
                               写帧、发布 ----------------> 读帧、校验
                               <-------------------------- ACK
waitpid回收两个子进程，核对最终计数、时间与退出状态
```

父进程只有收到两次READY后才计算epoch；子程序各自用 `CLOCK_MONOTONIC` 和 `TIMER_ABSTIME` 等待同一时刻。GO只是允许进入这次运行，不代表两个CPU在同一纳秒执行。报告记录每个进程的实际start与epoch之差，调度晚到不会通过重置epoch被隐藏。

这样做可以把加载程序、mmap和初始化开销从共同起点之前移开，减少“某个工作负载晚初始化”对以后对照实验的干扰。固定sleep不能替代READY：较慢的程序仍可能未准备好；延迟READY场景专门在sensor初始化前延迟120ms，再验证epoch是在双方READY之后发布的。

共同deadline覆盖启动和数据阶段。默认3000ms，可设100..30000ms；guest场景用1000ms，host场景用500ms。它是错误退出的应用协议期限，不能保证操作系统一定在期限内调度程序。观察条件已满足时也检查deadline，最终成功判定前再次检查，防止跨过期限恢复后继续报成功；输出打印耗时不作为实时性能指标。

## 5. 单槽共享数据协议如何避免覆盖和半帧

本次每次只允许一帧在途，固定32帧、每帧256字节，共8192字节应用payload。它还不是可缓存多帧的ring。

| 状态 | 唯一写入者 | 观察者 | 同步责任 |
| --- | --- | --- | --- |
| 初始化字段、deadline | 父进程，fork前写入 | 两个子进程 | 发布前初始化，运行中保持不变。 |
| epoch | 父进程 | 两个子进程 | Release发布、Acquire读取。 |
| payload、published | sensor | perception | 写完payload后Release published；消费者Acquire观察同一序号后才读取。 |
| ack | perception | sensor | 完成全部字节读取后Release ack；生产者Acquire确认后才覆盖payload。 |
| ready/start时间 | 各子进程只写自己的槽 | 父进程 | 原子发布/读取；最终在回收后核验。 |

如果只用普通变量或volatile，不能建立上述可见性和先后关系。现在published防止消费者读半帧，ack防止生产者提前覆盖仍在读取的数据。代码使用C11原子，并在运行时拒绝非lock-free布局；跨进程应用依赖本次Linux/StarryOS目标的共享映射、缓存一致性和工具链原子实现，不宣称对任意C实现普遍成立。原子顺序与GCC11.2的语义见[GCC文档](https://gcc.gnu.org/onlinedocs/gcc-11.2.0/gcc/_005f_005fatomic-Builtins.html)。

数据规则由帧序号和字节位置生成；消费者对预期内容做全字节比较，不只是读取自己刚写入的值。生成公式是同一协议helper，测试没有另做一套生成器，也没有外部真实传感器数据oracle。损坏数据测试会翻转首帧的一个bit，用来证明内容检查能够拒绝数据；它不证明真实图像或模型输出的语义正确性。

## 6. 失败后如何结束，有什么用

runner把exec错误、子进程早退、管道关闭、准备超时、传递超时、坏数据与非法最终状态传播为非零退出。非法CLI输入在启动子进程之前以2退出。父进程只用已记录的正PID管理自己的直接子进程。

失败时关闭剩余管道，先向未回收子进程发送SIGTERM；等待100ms后对仍未结束者发送SIGKILL，再用WNOHANG轮询回收，上限1s。超限会明确报告cleanup incomplete，不伪造reaped数量。生产程序没有无界waitpid；不会用全局pkill误伤其他实验。测试工作负载受信任且不另起后代，system测试的PID namespace提供额外兜底；这不是可管理任意恶意程序及其后代的通用容器管理器。

一个容易漏掉的场景是GO管道已经没有读者。默认SIGPIPE可能直接杀死父进程，导致清理逻辑根本没有机会执行。本次让父进程忽略SIGPIPE，把write返回的EPIPE纳入统一清理；子程序在exec前恢复默认SIGPIPE。夹具关闭GO读端后保持存活，使测试确定经过GO错误路径。

这些处理保证后续批量实验能区分“数据工作负载失败”和“本轮成功”，并减少上一轮遗留进程对下一轮结果的污染。应用检查证明直接子进程都已回收；没有通过物理页计数或长期内存压力证明内核零泄漏。

## 7. 测试与实际运行结果

### 7.1 环境和验收层级

- guest：QEMU8.2.2、RISC-V64、4vCPU、512MiB、scheduler tick=10ms；Linux用户态兼容环境为StarryOS。
- 交叉工具链：riscv64-linux-musl GCC11.2.1；C11，-Wall -Wextra -Werror。四个新生产/夹具可执行文件经readelf检查无INTERP/NEEDED动态依赖。
- host：真实Linux进程与真实memfd/mmap/pipe。LD_PRELOAD仅用于无法稳定自然制造的第二fork失败和截止观察边界。
- 保留原Controller三场景，增加runner九场景，复用已有system批次。本任务开发迭代实际启动guest两次：首轮12场景通过；发现截止边界后修正，最终版本再跑12场景通过。没有为每个场景各启动一个guest。

### 7.2 最终guest逐场景结果

| 场景 | 实际结果与判定 | 说明 |
| --- | --- | --- |
| normal | 两个子进程exit=0；published=ack=32；全部回收 | fork/exec后重新映射，32次全字节核验完成。 |
| delayed-ready | sensor先延迟120ms，随后正常完成32帧 | epoch仍晚于两次READY至少50ms。 |
| missing-exec | 缺失程序引发失败；spawned=reaped=2 | 不能把fork成功当作exec成功。 |
| early-exit | sensor提前退出；runner失败并回收双方 | 不会一直等一个已退出程序的READY。 |
| go-closed | GO写入返回Broken pipe；父仍能清理并退出 | SIGPIPE没有绕过回收。 |
| no-ready | READY超时；忽略TERM的夹具最终以signal=9回收 | 启动等待有界，KILL升级实际发生。 |
| go-stall | GO后停止前进；超时并以signal=9回收夹具 | 数据阶段不会无限等ACK。 |
| bad-payload | published=1、ack=0，perception exit=1/signal=0 | 首帧翻转一bit后被拒绝，没有错误ACK。 |
| invalid | 非法timeout以2退出，没有子进程/成功标记 | 在创建子进程前拒绝输入。 |

host的五项方法另外覆盖：第二次fork返回EAGAIN时，spawned=reaped=1；数据值已满足但deadline已过；父进程已回收两个子进程后才观察到过期时间；非法参数的代表性输入。原Controller七项回归仍通过；guest本轮Controller正常100次执行/零跳过/零late，过载场景保留独立记账验证，未借此声明性能改善。

### 7.3 最终正常路径原始输出

```text
RUNNER_CONFIG frames=32 payload_bytes=256 timeout_ms=1000 source_sha256=094ee0dc826d495f931516aa299b29cbaac47e92762ea42ca46a7aef27205dff
RUNNER_CHILD role=sensor pid=7 reaped=1 exit=0 signal=0 ready_ns=13934371800 start_ns=13989868100
RUNNER_CHILD role=perception pid=8 reaped=1 exit=0 signal=0 ready_ns=13936143500 start_ns=13989901400
RUNNER_SUMMARY result=ok spawned=2 reaped=2 published=32 ack=32 epoch_ns=13988931500
RUNNER_OK
```

最终runner组合源码SHA-256：`094ee0dc826d495f931516aa299b29cbaac47e92762ea42ca46a7aef27205dff`。标准入口核对了guest中可完整读取的runner CONFIG与当前源码一致，同时核对Controller源码身份；非法输入场景不打印CONFIG。随后再次从原始日志抽取8次runner身份，全部匹配。故障时多个进程的stderr与驱动stdout可能在控制台交错，因此诊断应同时参考CASE标记、原始记录及机器可读摘要。

| 单轮观察值 | normal | delayed-ready |
| --- | --- | --- |
| sensor start-epoch | 0.936600 ms | 0.448100 ms |
| perception start-epoch | 0.969900 ms | 0.756300 ms |
| 两个start的差值 | 0.033300 ms | 0.308200 ms |
| 最晚READY到epoch间隔 | 52.788000 ms | 53.653800 ms |

这些是一次功能运行的观测值，说明barrier采用共同时间原点且实际执行存在调度偏差；不提供尾延迟分布或硬实时保证。1ms轮询还会主动引入等待粒度，因此此版本不作低延迟基准。

最终system测试程序耗时约4.464秒，QEMU运行约17.959秒，完整构建/镜像/运行链路约458.2秒；大部分时间用于构建和镜像准备，不能当作工作负载执行耗时。最终汇总为：

```text
RUNNER_TEST_PASSED
CONTROLLER_TEST_PASSED
STARRY_SYSTEM_TEST_SUMMARY: total=1 passed=1 failed=0
result: 1/1 case(s) passed
all starry qemu tests passed
```

### 7.4 测试判定确实能发现错误

先写测试，最初因runner尚不存在而失败，保留runner-red日志。对最终版本的三个临时变异分别运行对应行为测试，全部非零：取消消费者内容校验；把消费者映射改为MAP_PRIVATE；把父SIGPIPE策略恢复为默认。变异只编译在临时目录，不进入生产源码或交付程序。

截止边界先以同一个测试获得两个明确红灯，再修复为绿灯。第一次检查过期deadline与已满足原子值；第二次在父已回收两个子进程后推进观察时钟。它们分别命中helper和父最终验证，避免只改其中一处仍把另一处遗漏。

独立审查只读检查了所有权、fd白名单、屏障、SIGPIPE和截止边界；未把审查者的源码判断写成运行证据。最终没有重要未解决审查问题。


## 8. 这些结果说明什么，有哪些边界

可以得到的结论是：本次工具链、RISC-V64 StarryOS与已选择的运行配置能够支撑这三个程序的完整装配。实际exec后的两个子进程通过继承fd重新取得同一共享对象，能够在共同起点之后按序传递并确认数据；预设故障不会被误报为成功，已启动的直接子进程能被父进程回收。

因此下一步扩展工作负载时可以沿用runner、fd传递和READY/GO协议，减少一开始同时调试内核、进程启动、共享缓冲和业务算法的混淆。普通memfd路径也提供以后受管缓冲的对照基线。

本次结果不能证明硬实时保证、CPU任务预算精度、内核关键级调度效果、受管buffer配额/回收机制、AI加速/NPU作业生命周期、真实传感器输入、模型准确率或机器人闭环已经实现。共享内存减少了此路径通过pipe搬运payload的需要，但没有测量memcpy次数、页分配、吞吐或cache代价，因此不据此声称端到端零拷贝或性能提升。

两次guest启动是开发迭代的功能验证，不是两组独立性能实验；没有运行完整535项system套件，没有验证其他guest架构或实体板卡，也没有人为构造内核无法回收子进程的极端状态。故障注入程序只用于测试，不能充当生产sensor/perception的业务实现证据。

## 9. 如何复现和使用

主机检查：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host --target all runner-peer-fixture
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_runner.py --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_controller.py --binary build/controller-host/wl-controller -v
build/controller-host/wl-runner --sensor "$PWD/build/controller-host/wl-sensor" --perception "$PWD/build/controller-host/wl-perception"
```

真实guest检查：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --log ../../build/logs/runner-guest-20261116.log
```

该入口写外部app输入指纹，再通过 `cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-runtime` 构建和执行。结束时核验guest打印的Controller源码哈希与runner组合源码哈希。指纹包含workloads和tests源码，避免system用例缓存忽略apps改动。这里的源码身份是构建与运行可追溯性检查，不是对子进程二进制的密码学远程认证。

只修改报告或README不需要重跑QEMU；修改生产源码、协议、构建配置或测试判定后，应通过上述入口重新验证。手工使用xtask前可先执行同一路径的 `run_guest.py --prepare-only`。测试使用逐用例rootfs副本；正常启动的基础rootfs不会自动安装这些程序。程序已安装到所用guest后直接运行 `wl-runner`，正常应用安装不包含故障夹具。

## 10. 兼容性核对与本次遇到的问题

本次仅增加用户态应用，不修改任何StarryOS系统调用实现。Ubuntu20.04与固定musl头文件缺少 `SYS_close_range` 宏，但StarryOS已有该入口。程序优先使用头文件；缺宏时只对已明确使用的x86_64/RISC-V64补Linux v6.12编号436，不对未知架构猜测。CLOEXEC标志为1<<2，来源于[固定UAPI头](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/close_range.h)，编号参见[通用表](https://github.com/torvalds/linux/blob/v6.12/scripts/syscall.tbl)与[x86_64表](https://github.com/torvalds/linux/blob/v6.12/arch/x86/entry/syscalls/syscall_64.tbl)。不支持该调用就失败，不能悄悄保留无关fd。

以下表格专门记录本次新增显式syscall适配的受测范围，不能扩张为整个Linux ABI认证。其余既有依赖包括memfd_create/279、ftruncate/46、newfstatat/79、mmap/222、munmap/215、pipe2/59、fcntl/25、clone/220、execve/221、ppoll/73、read/63、write/64、wait4/260、kill/129、clock_gettime/113、clock_nanosleep/115、close/57等（编号为RISC-V64），由实际应用路径组合验证；没有改变它们的内核参数、权限或错误码语义，也未逐入口穷举ABI边界。

| 系统调用/编号 | Linux 基准与稳定链接 | Linux 可观察语义 | StarryOS 入口与调用链 | 实现结论 | 测试与证据 |
| --- | --- | --- | --- | --- | --- |
| close_range / RISC-V64=436、x86_64=436；本次first=3,last=UINT_MAX,flags=CLOEXEC | [Linux v6.12 fs/file.c](https://github.com/torvalds/linux/blob/v6.12/fs/file.c) 的 __close_range、__range_cloexec | 对范围内fd设置执行时关闭标志，不立即关闭；无效标志或倒置范围拒绝。 | syscall::dispatch → sys_close_range → CloseRangeFlags校验 → current_fd_table.write → set_cloexec；状态属于fork后子进程的fd表。execve后通过同一fd表扫描关闭。 | 正确 | 本次有效参数路径：继承无关sentinel fd在exec后已关闭，三个放行fd仍可用于映射和通信；host x86_64与guest RISC-V64实际执行。无效参数、UNSHARE与共享CLONE_FILES未在本次验证。 |

审查还发现并修正了两处测试盲点和一个生产边界：坏帧夹具改为可完成全部协议，防止夹具自己固定失败掩盖缺失校验；GO关闭夹具保持存活，消除提前reap绕过SIGPIPE路径的调度依赖；已满足的数据条件及最终子进程完成条件也必须受共同deadline约束。对应红灯和变异日志保留在build/logs。当前没有需要为了这一步修改内核的证据。

## 11. 下一步做什么

优先把单槽扩展为有界SPSC环形队列：定义N个槽的读写索引、满队列行为、帧序号、丢弃/背压策略以及退出时唤醒，复用本次的进程启动和共同epoch。必须保留错误数据与跨进程可见性的有效判定，不能只把32改成更大数字就称为ring。

随后用可配置帧大小和帧率替换256字节测试数据，在perception中产生摘要，再连接现有Controller；加入背景负载及pipe/copy对照，记录相同条件下的响应和资源数据。与hmb约定受管buffer的生命周期/配额接口，与xmj约定host bridge与实验字段，再接入对应内核能力。

本次并未修正原Controller目标CPU工作量的尾部超调。以后接入C_LO/C_HI预算时，应基于实际分布留出正常工作与预算之间的裕量，不能把1ms工作目标直接当成保证不会越过的1ms预算。

## 12. 专有名词与缩写

| 名词/缩写 | 含义及本次作用 |
| --- | --- |
| WSL — Windows Subsystem for Linux | Windows上的Linux运行环境；用于编辑、编译和启动QEMU。 |
| host / guest | host是承载实验的Ubuntu环境；guest是QEMU中的StarryOS。host测试通过不能替代guest证据。 |
| QEMU | 硬件模拟/虚拟化工具；本次运行RISC-V64 guest。 |
| RISC-V64 | 64位RISC-V指令集目标。 |
| wl — workload | 工作负载；wl-runner负责启动，wl-sensor/perception负责数据路径。 |
| Controller | 控制器；当前已有程序是有限周期CPU负载，尚非真实执行器控制器。 |
| Process / PID — Process Identifier | 进程及其编号；各有独立地址空间，runner只管理自己的正PID子进程。 |
| fork | 创建子进程，复制进程状态并继承打开文件引用；不等于启动另一个虚拟机。 |
| exec / execv | 在原有子进程PID下替换执行程序；旧用户映射需由新程序重新建立。 |
| fd — file descriptor | 文件描述符，进程内引用打开对象的整数。相同号码本身不能证明共享。 |
| memfd — memory file descriptor | 匿名内存文件的描述符，作为本次共享内存后备对象。 |
| ftruncate | 设置文件长度；使memfd足以容纳约定的共享结构。 |
| mmap / MAP_SHARED | 建立内存映射；SHARED使多个进程访问同一后备对象。MAP_PRIVATE会变成私有写入视图。 |
| CLOEXEC — Close On Exec | exec成功时关闭fd的标志；本次只对必要fd放行。 |
| pipe / IPC — Inter-Process Communication | 管道及进程间通信；本次管道承载READY/GO控制令牌，payload在共享内存中。 |
| barrier / READY / GO | 启动屏障、准备完成、开始许可；防止先启动的一方在另一方未初始化时开始实验。 |
| epoch | 一轮运行的共同时间原点；这里是CLOCK_MONOTONIC纳秒值，不是Unix日期。 |
| CLOCK_MONOTONIC / TIMER_ABSTIME | 单调时钟及绝对时刻等待；减少相对sleep累积漂移。 |
| deadline / timeout | 共同截止点/超时限额；用于结束异常运行，不等于硬实时保证。 |
| payload / frame / seq | 数据内容/逻辑帧/帧序号；本次帧只是256字节测试数据，不是摄像头图像。 |
| ACK — acknowledgement | 消费者确认；允许生产者复用单槽。 |
| atomic / Release / Acquire | 原子操作及发布/获取内存顺序；为payload可见性与覆盖顺序建立同步。 |
| lock-free | 不依赖进程私有软件锁的原子实现；本次在共享映射地址上检查支持。 |
| SPSC — Single Producer Single Consumer | 单生产者、单消费者；本次是单槽握手，后续扩展为有界环形队列。 |
| waitpid / WNOHANG / reap | 等待指定子进程/不阻塞选项/回收退出状态；避免僵尸进程和实验残留。 |
| SIGTERM / SIGKILL | 请求终止/不可捕获的强制终止信号，编号15/9。 |
| SIGPIPE / EPIPE | 向无读端管道写入的信号/错误；父进程把它转为可清理失败。 |
| fixture / fault injection / mutation | 测试夹具/故障注入/变异验证；分别提供异常环境、触发故障、故意破坏逻辑以检验断言。 |
| LD_PRELOAD | Linux动态库预加载；仅在host测试中注入第二次fork失败和时间边界，不修改guest内核。 |
| CLI / argv | 命令行接口/参数数组；传子程序路径、期限和实际fd。 |
| SHA-256 | 256位内容摘要；用于构建输入身份核对，不是帧内容的业务正确性证明。 |
| ABI / UAPI | Application Binary Interface / User-space API，应用二进制接口/用户空间接口；涉及系统调用编号、参数和布局。 |
| ELF / static linking | 可执行文件格式/静态链接；guest程序不依赖目标动态加载器。 |
| rootfs / PID namespace | 根文件系统/进程编号命名空间；测试注入独立rootfs，并以namespace隔离与清理用例。 |
| C_LO / C_HI | 低/高关键级执行预算；本阶段没有配置或验证它们。 |
| NPU — Neural Processing Unit | 神经网络处理器；本次没有使用。 |

## 13. 证据与版本管理

证据目录：`build/runner-evidence-20261116/`。`manifest.json`记录基线、环境、14个源码/构建/测试输入哈希和最终guest日志哈希；`guest-cases.json`记录九个场景、子进程状态和时序；`guest-normal.log`是正常路径摘录。原始日志保留在本地build目录，不加入git。

| 日志 | 内容 |
| --- | --- |
| `build/logs/runner-host-20261116.log` | 最终runner五项方法通过。 |
| `build/logs/controller-runner-regression-20261116.log` | 最终原Controller七项回归通过。 |
| `build/logs/runner-guest-20261116.log` | 最终源码版真实QEMU运行原始输出。 |
| `build/logs/runner-guest-pre-deadline-20261116.log` | 截止修正前首轮guest功能通过；不能代替最终源码证据。 |
| `build/logs/runner-red-20261116.log` | 实现前缺少runner的预期失败。 |
| `build/logs/runner-deadline-red-20261116.log` | 修复前同一个截止测试的两个明确失败。 |
| `build/logs/runner-mutations-20261116.log` | 三种错误实现均被拒绝。 |

Windows报告副本：`D:\core\EmbodiedOS-Sim_lcr_wl-runner_实现与测试报告_20261116.md`，与仓库报告字节一致。


代码、测试和报告按此前约定保留在本地lcr提交，不进行GitHub推送。可以用 `git log -1 --oneline` 和 `git status --short --branch` 查看当前交付提交与工作树。回滚本阶段可在保留本地证据后revert本阶段提交；没有数据库、持久协议状态或远端部署需要迁移。
