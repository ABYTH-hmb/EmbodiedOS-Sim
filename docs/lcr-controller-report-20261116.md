# lcr guest Controller：实现、测试与结果报告

日期：2026-11-16（北京时间）。工作区：`/home/oslab/core_race/EmbodiedOS-Sim`，分支 `lcr`。
基线：`c8dfad1e9223de0f147dc36a31de6472496bda12`。本次按用户选择保留本地提交，不推送或合并 main。

## 1. 结论与完成边界

已经实现有限周期的 RISC-V guest 用户态 `wl-controller`，完成交叉构建、主机七项契约测试和真实 StarryOS QEMU 定向测试。guest 默认场景 planned=100、executed=100、skipped=0、late=0；过载场景 planned=12、executed=3、skipped=9、late=3，所有执行/跳过/违约计数与原始样本一致。

这完成的是 lcr 第一步“可信周期测量负载”。程序执行固定 CPU 计算，还没有接入感知摘要、执行器输出、共享 ring、受管缓冲或 Embodied 注册；不是完整机器人 Controller 或三个内核创新已经完成。

**校准限制：** guest 的 1 ms CPU 目标平均执行 1.050924 ms，平均超调 5.0924%；但 100 个样本中 12 个超过 +10%，最大为 1.781400 ms。因此功能/计账测试通过，但没有达到“每个样本 CPU 工作量误差均小于 10%”的严格校准目标，不能把该目标写成已完成。正式 A/B/C 前仍需评估计算块、测量扰动、QEMU/宿主噪声，必要时等比例调整 C/D/T 并记录。

## 2. 实现了什么以及为什么

新增内容分为生产程序、定向测试、缓存身份和说明：

| 路径（相对于 source/tgoskits） | 内容 |
| --- | --- |
| apps/starry/embodied-runtime/workloads/wl-controller.c | CLI 校验、时钟探测、绝对释放、真实线程 CPU 工作、跳过/违约统计、缓存 CSV |
| apps/starry/embodied-runtime/CMakeLists.txt | C11、Wall/Wextra/Werror，交叉构建 -static -no-pie，记录生产源码 SHA |
| apps/starry/embodied-runtime/tests/test_controller.py | 七项快速契约：实际程序行为、错误与缓存/运行入口边界 |
| apps/starry/embodied-runtime/tests/run_guest.py | 对外部 app 输入生成指纹，调用标准 cargo xtask，核对 guest 源码身份 |
| test-suit/starryos/qemu/system/embodied-runtime/ | CMake 与 C 驱动，复用 system 聚合运行器；一次启动顺序检查正常、过载、非法参数 |
| apps/starry/embodied-runtime/README.md | 参数、单位、输出语义、构建/运行、缓存约束与实现边界 |

没有修改内核、公共 ABI、EDF/CBS、公共测试运行器、QEMU 配置或队友拥有的共享源码。普通基准 rootfs 也未被手工写入程序；定向测试使用框架准备的隔离副本。

### 2.1 周期和计时规则

- 默认 100 个计划周期，T=D=10 ms，目标线程 CPU 工作 1 ms，统一 epoch 延后 100 ms。
- release=epoch+k*T；使用 CLOCK_MONOTONIC/TIMER_ABSTIME 等待，EINTR 重试，不以“完成后再睡 T”替代绝对周期。
- CPU 工作依据 CLOCK_THREAD_CPUTIME_ID 的增量停止；计算为有副作用的固定整数循环。CPU 计数包含循环和计时调用开销，不等同于纯算法指令时间。
- 每次保存 release/start/finish/exec/job_seq，结束后才统一打印，避免测量期间串口打印扰动。
- 完成后跳过所有 release<=finish 的后续点；保持原 epoch，不把实际开始时间当成新 release，也不无记录赶跑积压。
- late=finish>release+D；planned=executed+skipped；未按期服务率=(late+skipped)/planned。
- 参数、时间接口、内存和输出错误非零退出；CPU 时钟失败不回退墙钟。CPU 时钟进展 watchdog 超时也使本轮失败，不生成成功统计。

### 2.2 输出与术语

```text
CONTROLLER_CONFIG planned=... period_ns=... deadline_ns=... work_ns=... policy=... mono_resolution_ns=... cpu_resolution_ns=... source_sha256=...
release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
...原始样本...
CONTROLLER_SUMMARY planned=... executed=... skipped=... late=... cpu_total_ns=... checksum=...
```

| 名称 | 含义 |
| --- | --- |
| host / guest | WSL Ubuntu 主机 / QEMU 中的 StarryOS |
| T / D | 周期 / 相对截止时间；本次 D=T |
| job | 一次周期工作，不是整个进程 |
| CPU 时间 | 当前线程实际被计账的 CPU 消耗，与被抢占/等待的墙钟时间分开 |
| R / J | 响应 finish-release / 启动延迟 start-release |
| skipped / late | 未执行的过期计划点 / 执行但违约完成的 job |
| ns / ms | 纳秒 / 毫秒；1 ms=1,000,000 ns |
| CSV | 逗号分隔原始样本；CONFIG 和 SUMMARY 另作元数据解析 |
| SHA-256 | 内容指纹，用于核对源码与构建身份，不证明性能或安全认证 |

policy=0 是本次实际查询到的 SCHED_OTHER/Fair。task_class=unmanaged、mode=NA、drop_flag=NA 表示尚未实施对应机制，不把未测内容填成零。clock_getres 返回 1 ns 是接口报告的分辨率，不是精度或响应上界。

## 3. 实际执行的验证

### 3.1 主机契约与交叉构建

主机 CMake 使用 GNU C 9.4、Release 和 Wall/Wextra/Werror；七项 unittest 全部通过。主机是 Linux x86_64，提供快速逻辑和错误路径证据，不替代 guest：

1. 有限运行与完整 CSV/计账不变量。
2. work>T 时跳过过期点，不重设释放序列，末尾不跳过未来点。
3. 零值、负数、非数字、溢出、缺参数、未知参数在测量前失败。
4. 模拟 libc 的 sched_getscheduler ENOSYS 占位时仍正确查询。
5. CPU 时钟失败时明确退出，不用墙钟替代。
6. 外部 app 源码变化会改变 case 内的缓存指纹。
7. guest 包装入口拒绝旧源码身份，保留子命令失败状态和日志。

时钟/libc/外部 cargo 夹具只在主机测试使用；生产程序没有测试专用开关。包装入口的第七项使用子命令 fixture 验证；本次真实 QEMU 采用“prepare-only+直接 xtask”，实际日志另行与当前源码 SHA 对照，未声称包装器已整条重新启动第三次 QEMU。

RISC-V 交叉编译使用已有 musl GCC 11.2.1，Controller 和 guest 驱动均为 ELF64 RISC-V 静态可执行文件；readelf 未发现 PT_INTERP 或 DT_NEEDED。

### 3.2 真实 guest 测试

执行入口：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --prepare-only
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-runtime
```

本轮配置为 QEMU 8.2.2、RISC-V virt、4 vCPU、512 MiB RAM、调度 tick 10 ms，加载 Alpine rootfs，磁盘写入采用框架 snapshot 隔离。没有绑定单受管 CPU、没有加入其他三负载，也没有启用 Deadline；它是运行契约 smoke，不是正式 A/B/C 性能实验。

最终命令退出码 0，关键结果：

```text
CONTROLLER_CASE_PASSED normal
CONTROLLER_CASE_PASSED overload
CONTROLLER_CASE_PASSED invalid_arguments
CONTROLLER_TEST_PASSED
STARRY_SYSTEM_TEST_SUMMARY: total=1 passed=1 failed=0
result: 1/1 case(s) passed
all starry qemu tests passed
```

这里 total=1 是一个 guest 测试驱动程序，内部有三个情形；外层 1/1 是一个聚合组。不是完整 system 中此前 535 个程序全量回归。没有重跑无关全量回归，也没有改变已知 net-events 失败。

成功轮总耗时 424.35 秒；主要为上游内核重新构建及镜像准备，QEMU 本体约 14.16 秒，guest 测试驱动约 1.425 秒。失败轮也完整保留，没有把失败样本当作通过。

## 4. 实测结果和解释

以下来自同一个成功 guest 启动中的各一次有限运行：

| 指标 | 正常场景 | 人工过载场景 |
| --- | ---: | ---: |
| T=D | 10 ms | 1 ms |
| 目标 CPU 工作 | 1 ms | 3.5 ms |
| planned | 100 | 12 |
| executed | 100 | 3 |
| skipped | 0 | 9 |
| late | 0 | 3 |
| 未按期服务率 | 0% | 100% |
| 平均响应 R | 2.469894 ms | 4.248433 ms |
| P50 响应 R | 2.400800 ms | 4.126500 ms |
| P95 响应 R | 4.050600 ms | 4.669800 ms |
| P99 响应 R | 4.626000 ms | 4.669800 ms |
| 观测最大响应 | 4.661900 ms | 4.669800 ms |
| 平均 CPU 消耗 | 1.050924 ms | 3.536300 ms |
| 最大 CPU 消耗 | 1.781400 ms | 3.560200 ms |

过载样本 job_seq 为 0、5、10，跳过点真实留在分母中，没有在完成后把下一周期平移，也没有只报告“3 次都执行完了”来隐藏 9 次未执行。

主机原始正常样本也保留：planned=100、executed=96、skipped=4、late=1。其中最大响应约 47.259522 ms，而 CPU 工作仍约 1 ms，说明墙钟等待不能当 CPU 消耗。主机样本采集期间宿主存在编译等活动，不作 host 与 guest 性能优劣比较。

分位数采用 nearest-rank：排序后取 ceil(p*n) 的样本。过载只有 3 个已执行样本，其 P95/P99 实际等于最大值，统计解释很弱。独立成功 guest 运行数为 1，远低于正式每配置 >=10 run 要求；不能据此声称性能提升、最坏时间、硬实时保证或全部校准已经完成。

## 5. 发现的问题、失败证据和修正

### 5.1 交叉 libc 调度查询占位

首轮 guest 在查询调度策略时失败：`wl-controller: scheduling policy: Function not implemented`。检查显示内核已有对应入口，交叉产物中的 libc sched_getscheduler 反汇编则直接装入 -38 后进入 errno 返回助手，没有 ecall。因此不能将该错误归为 StarryOS 未实现此系统调用。

修正为通过系统头的 SYS_sched_getscheduler 直接查询 pid=0，错误仍使程序失败，不伪填 Fair。新增主机占位夹具复现旧实现失败，修正后通过；同一个 guest 驱动重新执行后通过。不修改内核，也不升级工具链。

本次定位范围的系统调用对照如下；仅对 pid=0 查询路径作结论，不外推任意 PID/权限/所有架构兼容性：

| 系统调用/编号 | Linux 基准与稳定链接 | Linux 可观察语义 | StarryOS 入口与调用链 | 实现结论 | 测试与证据 |
| --- | --- | --- | --- | --- | --- |
| sched_getscheduler(pid=0) / RISC-V64 120 | [Linux v6.12 入口](https://github.com/torvalds/linux/blob/v6.12/kernel/sched/syscalls.c)、[编号](https://github.com/torvalds/linux/blob/v6.12/include/uapi/asm-generic/unistd.h) | 查询当前任务策略，返回策略及 reset-on-fork 标志，不修改策略 | Sysno::sched_getscheduler → sys_sched_getscheduler → scheduler_policy / scheduler_reset_on_fork → 当前代际任务与 ThreadHandle | 正确 | 本次限定 pid=0：raw syscall 在真实 guest 返回 0，与正常 Fair 配置一致；libc 占位故障前后与宿主用例保留。其余 PID/权限不在本次证明范围 |

CLOCK_MONOTONIC、线程 CPU 时钟和绝对睡眠的本次使用路径在真实 guest 执行；本次没有修改这些系统调用，也没有进行它们全部参数、错误码和权限路径的兼容性审计。

### 5.2 测试判定与缓存

- 实现前测试因缺少 Controller 失败；后续把跳过逻辑禁用、把释放网格破坏，行为契约均拒绝。
- 审查发现“首个 job 后跳过所有剩余周期”可逃过原尾部检查。实际变异验证旧断言通过、增强后失败，现有 host/guest validator 已补边界，没有新增重复 guest 启动。
- 交叉构建显式 -static -no-pie，避免默认 PIE/动态解释器依赖的歧义。
- 上游 case 缓存不覆盖 apps 外部源码，新增 lcr 自有指纹入口和输出源码 SHA；实际成功日志中的两条 SHA 均等于当前生产文件。
- 只读审查多次复核实现与修正，未遗留重要问题；审查没有运行额外 QEMU。

## 6. 复现和后续使用

推荐用自动指纹/源码身份检查入口：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --log ../../build/logs/controller-guest.log
```

该入口仍调用标准 cargo xtask，不修改公共框架。直接运行完整 system 或定向 xtask 前，先运行同一脚本的 --prepare-only，确保外部 app 变更进入缓存键。

主机契约：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cmake -S source/tgoskits/apps/starry/embodied-runtime -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_controller.py --binary build/controller-host/wl-controller -v
```

下一步应增加 launcher、Sensor/Perception 和 SPSC ring，校准和固定实验条件后接 B/原生 Deadline；再按 lcr 计划实现受管缓冲。当前初始 Controller 测量完成，不代表 G0 的四负载/A-B/feature-off 全部通过。

## 7. 原始证据与身份

生产 C 文件 SHA-256：`1e9a9f6ea102e97a5cbcbda478715c9c25462a226753d4a75bb2cd8decf6d5ab`。

本机证据目录：`/home/oslab/core_race/EmbodiedOS-Sim/build/controller-evidence-20261116/`，包含 manifest.json、summary.json 和 host/guest normal/overload 四份 CSV。它们与完整日志保存在本机 gitignored build 下，不将原始数据误提交到代码分支。

完整日志位于同项目 build/logs：

- controller-guest-20261116.log：成功的真实 guest 命令及完整 CSV。
- controller-guest-policy-failed-20261116.log：首轮 libc 占位失败。
- controller-final-checks-20261116.log：最终七项主机检查和交叉构建。
- controller-host-red-20261116.log：实现前失败。
- controller-policy-red-20261116.log：占位兼容修正前失败。
- controller-mutations-20261116.log、controller-tail-mutation-20261116.log：缺陷敏感度证据。

仓库保留本报告和使用说明；按用户选择保留本地 lcr 提交。远端未推送，队伍 main 未合并。
