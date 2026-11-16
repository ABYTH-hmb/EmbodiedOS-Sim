# Embodied Runtime：周期 Controller 基线

当前实现为有限运行的 C11 用户态 CPU 负载 `wl-controller`，在 guest 中测量绝对周期释放、实际响应、线程 CPU 消耗和 skipped。它尚未读取感知摘要、计算执行器控制、注册 Embodied 画像或使用受管缓冲，不代表机器人闭环已经完成。

## 构建和 guest 验证

在本机 Ubuntu 中：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
python3 apps/starry/embodied-runtime/tests/run_guest.py --log ../../build/logs/controller-guest.log
```

测试复用 system 的 RISC-V64、4 vCPU、512 MiB 配置和隔离 runner，在一次启动中执行默认周期、过载、非法输入三种情形。CMake 从本应用目录构建生产程序到 `/usr/bin/wl-controller`，测试驱动安装到 `/usr/bin/starry-test-suit`；不修改公共 runner 或内核。测试框架注入的是逐用例 rootfs 副本，不会自动把程序安装进正常启动所用的基础 rootfs。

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

后续 lcr 工作是在此基础上增加 launcher、共享 ring 和感知摘要；不要将本次结果表述为三项内核创新已经实现。

本机交叉工具链的 sched_getscheduler() libc 封装反汇编为直接返回 ENOSYS，未发出 ecall。生产程序使用系统头中的 SYS_sched_getscheduler 直接查询当前线程，失败仍非零退出；不伪填 Fair，也不修改内核。主机夹具保留该占位情形的失败/修复证明。

## 缓存与源码身份

上游 system rootfs 缓存扫描 test-suit 下的 case 树，生产程序位于 apps 中。run_guest.py 先将应用 CMake/C/头文件内容指纹写入 case 内的本地忽略文件，再调用标准 cargo xtask；最后核对 guest CONFIG 的 source_sha256 与当前生产 C 文件一致，避免把旧二进制当新结果。该文件不进 git，无需改公共运行器。

若需要直接使用 cargo xtask 或运行完整 system 组，先执行 `python3 apps/starry/embodied-runtime/tests/run_guest.py --prepare-only`。CONFIG 的源码哈希是构建身份，不是任务数据校验值。
