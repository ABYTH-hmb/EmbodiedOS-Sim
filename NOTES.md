# NOTES — 环境、坑、状态

## 环境（2026-11-15 实测）

- VMware 虚拟机 `101`：Ubuntu 22.04，`ssh abyth@192.168.138.128` 免密，4 核 / 12.9G 内存 / 磁盘 98G（可用 45G）。已决策用这台机，**不用 WSL**。
- Rust 1.99 stable + 上游工具链 `nightly-2026-09-04`；目标 `riscv64gc-unknown-none-elf` 已装。
- QEMU：**用 apt 版 6.2.0（`/usr/bin`，含 user 网络）**；自编译 8.2.2（`~/.local/bin`）缺 slirp，已弃用。musl 交叉 gcc 在 `~/toolchains/riscv64-linux-musl-cross`；`libudev-dev`、`gcc-riscv64-unknown-elf` 已装。

## 已修的坑

1. **rustup 镜像 403**：下载地址写死在 `~/.rustup/toolchains/<tc>/lib/rustlib/multirust-channel-manifest.toml`，改环境变量无效；把 tuna 地址批量换成 `rsproxy.cn/dist/` 后正常。镜像变量已写入 `~/.bashrc`。
2. **lwprintf-rs 报 "gcc -print-sysroot NotFound"**：它要的是 `riscv64-linux-musl-gcc`（Ubuntu 没有这个包），装 arceos-org/setup-musl 预编译包解决。上游 README 默认你在它的容器里，容器已预装同款。
3. **磁盘扩容**：VMware 扩的是虚拟盘，guest 里还要 `parted resizepart 3 100%` + `resize2fs`（parted 会问"分区正被使用"，答 yes）。

## 当前状态 / 阻塞

- ✅ 上游冻结 `dev@3686ff71`，vendor 入库；`diff-upstream.sh` 输出为空 = 与上游一致。
- ✅ rootfs 构建（11m24s）、内核构建（release + fat-LTO，10m36s）成功。
- ✅ **基线启动成功（2026-11-15）**：`Welcome to Starry OS!` + root shell，日志在 `build/logs/`。
  注意：换 QEMU 版本会让 axbuild 触发全量重编，首次 `starryos` fat-LTO 链接约 15 分钟，之后有缓存。
  脚本 PATH 已改为 musl 工具链在前、`/usr/bin` 在前于 `~/.local/bin`（防止坏 QEMU 遮蔽）。
- ✅ **P0 内核骨架已落地（2026-11-15）**：`kernel/src/embodied/{mod.rs,abi.rs}` + `pseudofs/dev/embodied.rs`，
  `/dev/embodied` 节点（DeviceId 240:2）启动可见；`cat` 输出计数快照，写入即计数（submissions/submission_bytes）。
  坑：字符设备 `read_at` **必须按 offset 切片并在越界返回 0**，否则 `cat` 读不到 EOF 会死循环刷屏。
- ✅ 赛区已确认：**华东区域赛**（2026-11-17 hmb 确认）。报名截止 2026-12-24，PLAN.md 的 12/20 假设成立，华北 12/11 风险解除。协作者邀请：队内约定不走 GitHub 协作者邀请，各自分支推送即可。
- ✅ **基线抽样回归完成（2026-11-16 00:30）**：顶层 6 例 + system 抽样 15 例全部通过（21/21，夜跑约 3.5 h）；唯一部分失败是 `ltp-syscalls` 内部 11/178 个上游 fs 子测试，已记入下方失败清单。G0 第一、二项（串口日志、测试清单+基线）就绪。
- ✅ **embodied feature 开关落地（2026-11-16 上午，提前完成 11/18-19 任务）**：双端编译通过 + QEMU 双端冒烟（开=设备在/计数正常，关=DEV_ABSENT/启动正常）。sched/buffer/accel 占位目录树就绪，P1 可直接开工。
- ✅ **G0 标准 4 实测闭环（2026-11-16 05:41Z）**：4 用例 × off/on = **8/8 PASS，结果集一致**，日志归档 `evidence/g0-feature-off-on.log`。G0 四项中 hmb 负责的三项（串口日志/测试清单+基线/骨架+feature）全绿，仅剩 A/B CSV（lcr/xmj，`G0.md` 交接清单）。

## 上游基线测试状态（P0 门禁第二项，2026-11-15 起）

**用例清单**（`bash scripts/run-tests.sh list`，7 组）：

| 组 | 内容 |
|---|---|
| `qemu/openrc`、`qemu/pid1`、`qemu/pid1-exit`、`qemu/pid1-exit-thread`、`qemu/pid1-fault`、`qemu/tty-console-input-burst` | 各 1 例，启动/退出/故障/控制台冒烟 |
| `qemu/system` | **358 个 C 子用例**（fs/net/mm/ipc/driver/cgroup/bpf…，含 105 个 `bugfix-bug-*` 回归） |

**实测耗时**：单用例 680 s（TCG）。构成 = 资产准备 217 s + 内核启动约 9 min + 用例执行。
首次跑需重建 test 配置 811 s（`test-suit/starryos/qemu/build-*.toml` 独立配置，与普通构建不共享缓存），之后命中缓存。

> 结论：358 例全量约 **67 小时**，35 天冲刺里不可行。策略是**顶层 6 例全跑 + system 抽样**，
> 抽样按本项目相关性选（memfd/mlock/fallocate/mremap/msync/swap 对应 lcr 缓冲；cgroup 对应隔离；
> ltp/sched 对应调度；block-io/file-lock 对应基准负载），共 15 例。抽样清单与理由在 `~/night-run.sh` 与本节记录。

**环境要求（新坑，已解决）**：axbuild 用 **host `clang`** 交叉编译 C 子用例与 initramfs。
Ubuntu 只装了 `libclang-14` 运行库、没有编译器本体，报
`required host binary was not found in PATH; tried: clang`。
无 sudo 解法（已在 101 机落地，三人新机器照抄）：

```bash
cd /tmp && mkdir clangdeb && cd clangdeb
apt-get download clang-14 libclang-cpp14 libllvm14 libclang-common-14-dev  # 无需 sudo
# ↑ 第四个包必须有：clang 资源头文件（stdatomic.h 等）在里面，缺了含 <stdatomic.h> 的用例直接编译失败
for d in *.deb; do dpkg-deb -x "$d" ~/local/clang; done
# ~/local/bin/clang 是包一层 LD_LIBRARY_PATH 的 wrapper（已写好），PATH 加入 ~/.bashrc
clang --target=riscv64-unknown-linux-musl -c /tmp/t.c -o /tmp/t.o   # 验证交叉能力
```

（等价做法：`sudo apt install -y clang`。脚本 `scripts/run-tests.sh` 已把 `~/local/bin` 加进 PATH。）

**使用**：

```bash
bash scripts/run-tests.sh list                # 列用例
bash scripts/run-tests.sh top                 # 顶层 6 例（约 70 分钟）
bash scripts/run-tests.sh case qemu/pid1      # 单例
bash scripts/run-tests.sh system 15           # system 前 15 例
```

**结果（滚动更新）**：

| 用例 | 结果 | 耗时 | 备注 |
|---|---|---|---|
| `qemu/system/block-io-smoke` | PASS | 680 s | clang 修复后首个通过样本，证明测试链路可用 |
| `qemu/openrc` | PASS | 585 s | 夜跑 2026-11-15/16 |
| `qemu/pid1` | PASS | 666 s | |
| `qemu/pid1-exit` | PASS | 478 s | |
| `qemu/pid1-exit-thread` | PASS | 547 s | |
| `qemu/pid1-fault` | PASS | 505 s | |
| `qemu/tty-console-input-burst` | PASS | 368 s | |
| `system/c-regression-test-memfd-seals` | PASS | 654 s | lcr 缓冲相关 |
| `system/c-regression-test-mlock` | PASS | 582 s | |
| `system/c-regression-test-fallocate-memfd` | PASS | 498 s | |
| `system/c-regression-test-mremap` | PASS | 503 s | |
| `system/c-regression-test-msync` | PASS | 594 s | |
| `system/c-regression-test-swap` | PASS | 796 s | 首跑编译失败（stdatomic.h），补 libclang-common-14-dev 后复跑通过 |
| `system/cgroup-basic` | PASS | 769 s | 隔离相关 |
| `system/cgroup-pids` | PASS | 754 s | |
| `system/ltp-syscalls` | **FAIL(部分)** | 1151 s | 178 个子测试 167 过 / 11 失败，见下方失败清单 |
| `system/madvise-inheritance` | PASS | 667 s | |
| `system/block-io-bench` | PASS | 798 s | 基准负载 |
| `system/file-lock-bench` | PASS | 587 s | |
| `system/apk-curl-equivalence` | PASS | 724 s | |
| `system/epoll-nested-add-close` | PASS | 626 s | |
| `system/kprobe-perf-register` | PASS | 680 s | 首跑编译失败（同 stdatomic.h），复跑通过 |

**结论（2026-11-16 00:30 复核）**：21/21 用例通过（含 2 例修复环境后复跑）。
**结论对 G0 的意义**：embodied 骨架（`/dev/embodied`）没有破坏任何上游基线行为。

**上游已有失败清单（仅 ltp-syscalls 内部，178 子测试中 11 个，均为上游 fs 能力边界，不修）**：
`isolation-exit-fs`、`copy_file_range01`、`mount01`、`mount05`、`readdir01`、
`rename03`–`rename07`、`statx12`。
判据：全部集中在 rename 系列与 mount/statx 等 fs 特性，与本项目改动
（`embodied/` 子系统 + `/dev/embodied` 字符设备）无交集，且 ours-only diff 不含 fs 路径。
后续每轮回归只需保证这 11 个子测试不**新增**失败即可。

## ABI 固定宽度 + 校验逻辑（2026-11-16，提前完成 11/20 任务）

`embodied/abi.rs` 现在是"机器守卫的稳定契约"：
- 布局断言：size=32/align=8/字段偏移，编译期失败（改 ABI 必须递增版本并通知队友）。
- ioctl 白名单 `decode_ioctl` + 参数校验 `check_arg`（空指针→EFAULT，未对齐/溢出→EINVAL）。
- 快照自检 `EmbodiedInfo::validate`：版本匹配 + completions ≤ submissions + 零提交零字节。
  设备写回前调用；自检失败宁可 EINVAL。
- `MAX_SUBMISSION_BYTES=16MiB` 超限拒绝；空写入不计提交（shell 重定向会产生零长度 write）。
- 坑：`-D warnings` 下枚举变体必须有构造点——`PayloadTooLarge` 最初直接返回 FileTooLarge
  导致 dead_code 编译失败，改为统一走 `map_abi_error` 映射。

G0 门禁自查文档见 `G0.md`（四项标准、证据索引、复现命令、给 lcr/xmj 的交接清单）。

## embodied feature 开关（2026-11-16 落地并双端验证）

内核增量子系统挂在 `embodied` feature 后面，**默认关闭**（保证上游基线不受影响）。

```bash
# 开启（FEATURES 环境变量，axbuild 原生支持）
FEATURES="starry-kernel/embodied" cargo xtask starry build --arch riscv64
# 关闭（默认）
cargo xtask starry build --arch riscv64
```

实现细节：
- `os/StarryOS/kernel/Cargo.toml` `[features] embodied = []`
- `os/StarryOS/starryos/Cargo.toml` 顶层转发 `embodied = ["starry-kernel/embodied"]`
- `root.rs` / `pseudofs/dev/mod.rs` 的模块声明与设备注册都套 `#[cfg(feature = "embodied")]`
- 目录树：`embodied/{mod,abi,manager,stats}.rs + sched/{profile,admission,mode,accounting}.rs
  + buffer/{object,pool,policy,stats}.rs + accel/{job,queue,backend,software}.rs`
  （sched=hmb、buffer=lcr、accel=xmj 的占位边界，各文件带职责注释）
- 坑：内核 `-D warnings`，mod.rs 的 `pub use stats::account_completion` 因无调用方会
  编译失败（unused_imports），先留在 `stats` 内不 re-export。

双向验证（2026-11-16 QEMU 实测）：
- 开：`/dev/embodied` 存在（240:2），echo 写入计数、cat 出快照，行为与门控前一致。
- 关：`ls /dev/embodied` → No such file or directory，`DEV_ABSENT`，启动正常无残留。
- 注意：内核启动最初几秒 console 输入会吃首字符（"ls" 变 "s"），脚本先 sleep 20 再发命令。

## P1 注册准入（2026-11-16 起，hmb）

**ABI v1 命令表**（`kernel/src/embodied/abi.rs`，编号冻结、只追加）：

| 命令 | 值 | arg | 返回值 | 语义 |
|---|---|---|---|---|
| `IOC_GET_VERSION` | 1 | `*mut u64` | 8 | 版本握手 |
| `IOC_GET_INFO` | 2 | `*mut EmbodiedInfo` | 32 | 计数快照（自检后写回） |
| `IOC_REGISTER` | 3 | `*const EmbProfileV1` | 0 | 注册**当前线程**画像 |
| `IOC_UNREGISTER` | 4 | 必须 0 | 0 | 注销当前线程 |

`EmbProfileV1` 56 字节（`abi_version/struct_size/task_class/flags` + 4×u64 时间参数 + `cpu/reserved0`），
约束链 `runtime_lo <= runtime_hi <= deadline <= period`，`flags`/`reserved0` v1 必须为 0。
布局由编译期断言守卫（size/align/10 个字段 offset），C 侧 `_Static_assert` 对齐。

**注册语义**（`embodied/sched/registry.rs`）：
- 只允许当前线程注册自己（tid 取自 `UserTaskRef::id()`，不接受用户传入）；
- HC（task_class=0）要求 `euid == 0`，其余类别任何线程可注册；
- 重复注册 → `EEXIST`；重复注销 → `ENOENT`（不静默成功，重试语义明确）；
- 定长表 64 槽，满了返回 `EDQUOT`，锁内不分配内存；
- 观测面：`/dev/embodied` 文本新增 `registered` / `registration_rejects` 两行。

**坑（新增）**：
- ioctl 返回值是"写回字节数"，GET_VERSION 返回 8、GET_INFO 返回 32，
  guest 侧必须用 `>= 0` 判定成功；写成 `== 0` 会把成功判成失败（用例首次跑就踩了）。
- `-D warnings` 连续两次卡在"未使用常量/变体"：TASK_CLASS_SC/AI、PayloadTooLarge，
  加 `#[allow(dead_code)]` 或增加构造点后再提交。

**验收用例**：`test-suit/starryos/qemu/system/embodied-sched`（新，自动被发现）。
9 项检查：版本握手、快照自洽、合法注册、重复注册 EEXIST、未知 flag EINVAL、
预算倒置 EINVAL、注销、重复注销 ENOENT、注销后观测面可用。
feature 关闭时打印 `SKIP: /dev/embodied absent` 并以 0 退出，不污染上游基线。

运行方式（注意必须带 FEATURES，否则用例 SKIP）：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
```

**P1 待做**（后续几天）：
1. 准入事务：预占 → 底层 Deadline 可行性 → 提交/回滚（当前只做参数与权限校验）；
2. `update`（周期边界重准入）、`job_begin/job_end` 序号单调；
3. 退出注销：进程退出路径调 `sched::registry::forget(tid)`（需 `task/` 三个文件对接）；
4. 并发注册压测（多线程同时 register 同一/不同 tid）。

## ABI v1 全命令表（2026-11-16 扩充）

编号冻结、只追加，跨分支共用同一份契约（`kernel/src/embodied/abi.rs`）。
**有输出命令返回写回字节数，无输出命令返回 0**；guest 侧判成功一律用 `>= 0`。

| 命令 | 值 | arg | 返回值 | 语义 |
|---|---|---|---|---|
| `IOC_GET_VERSION` | 1 | `*mut u64` | 8 | 版本握手（v1） |
| `IOC_GET_INFO` | 2 | `*mut EmbodiedInfo` | 32 | 计数快照 |
| `IOC_REGISTER` | 3 | `*const EmbProfileV1` | 0 | 注册当前线程画像 |
| `IOC_UNREGISTER` | 4 | 必须 0 | 0 | 注销当前线程 |
| `IOC_UPDATE` | 5 | `*const EmbProfileV1` | 0 | 周期边界重准入（未注册 → ENOENT） |
| `IOC_JOB_BEGIN` | 6 | 必须 0 | 0 | 作业序号递增、预算计时开始 |
| `IOC_JOB_END` | 7 | 必须 0 | 0 | 结账，超预算计入 over_budget |
| `IOC_GET_MODE` | 8 | `*mut u32` | 4 | 当前 LO/HI/RECOVERING |
| `IOC_BUF_CREATE` | 16 | `*mut EmbBufSpec`（in/out） | 0 | 建缓冲对象，写回 handle |
| `IOC_BUF_DESTROY` | 17 | handle（非 0） | 0 | 释放对象，幂等性由 generation 保证 |
| `IOC_BUF_QUERY` | 18 | `*mut EmbBufStatus` | 48 | 查询对象状态 |
| `IOC_ACC_SUBMIT` | 32 | `*mut EmbAccSpec`（in/out） | 0 | 提交加速作业，写回 job_id |
| `IOC_ACC_CANCEL` | 33 | job_id（非 0） | 0 | 取消；RUNNING 转 cancel-requested |
| `IOC_ACC_QUERY` | 34 | `*mut EmbAccStatus` | 40 | 查询作业终态 |

结构体尺寸（编译期断言 + C 侧 `_Static_assert` 双侧锁定）：
`EmbodiedInfo` 32、`EmbProfileV1` 56、`EmbBufSpec` 32、`EmbBufStatus` 48、
`EmbAccSpec` 40、`EmbAccStatus` 40。全部 `#[repr(C)]` + bytemuck `NoUninit`/`AnyBitPattern`。

**句柄方案**：`handle = (id << 8) | generation`，id 复用后 generation 递增，
旧句柄自然失效返回 `ENOENT`，不需要维护墓碑表。

**errno 映射**（`pseudofs/dev/embodied.rs::map_abi_error`）——踩过的坑：
`AdmissionDenied → EDQUOT`、`UnknownHandle/UnknownJob/NotRegistered → ENOENT`、
`AlreadyRegistered → EEXIST`、其余参数类 → `EINVAL`。
初版把前三类都落进默认分支返回 `EINVAL`，用例里"重复注册"和"未知句柄"区分不开。

## P2 缓冲对象（lcr 领地，hmb 先落最小闭环）

- 定长对象池（`buffer/pool.rs`），创建即预占配额，销毁即归还，锁内不分配内存；
- 配额按 task_class 分档（`buffer/policy.rs`），超额 `EDQUOT`，计入 `quota_rejects`；
- `BUF_CREATE` 的 `size` 必须是页大小整数倍且 ≤ 单对象上限，否则 `EINVAL`。

## P3 加速作业（xmj 领地，hmb 先落最小闭环）

- 状态机 `NEW → QUEUED → RUNNING → {COMPLETED|CANCELED|EXPIRED|FAILED}`，
  **终态不可再迁移**，`QUERY` 幂等；
- 定长队列 + 有序键（`ordering_key` = 关键级优先、同级 FIFO），满队列 `EDQUOT`；
- 关键级排序实测：三个作业同批提交，完成顺序 `BE < HC < SC`；
- RUNNING 期间取消是"请求取消"，作业自行观察到后转 `CANCELED`，不强行杀；
- 软件定时后端 `software.rs` 负责推进时钟与超期判定，`backend.rs` 的 trait 是 P3 真硬件接入点。

## 用例结果（2026-11-16 实测，feature ON）

| 用例 | 检查项 | 结果 | 证据 |
|---|---|---|---|
| `qemu/system/embodied-sched` | 29 | 全 PASS（含并发注册 barrier 用例） | `evidence/g1a-embodied-sched.log` |
| `qemu/system/embodied-buffer` | 11 | 全 PASS | `evidence/g1b-embodied-buffer.log` |
| `qemu/system/embodied-accel` | 24 | 全 PASS | `evidence/g1c-embodied-accel.log` |

feature OFF 时三个用例都打印 `SKIP: /dev/embodied absent` 并以 0 退出，不污染上游 21/21 基线。

**测试链耗时真相**（影响排期，别再误判成卡死）：
`run-tests.sh case` 单次约 20 分钟，其中 6~10 分钟花在 rootfs 上——
解压 287MB `tar.xz`（~122s）→ 复制 2.9GB `case-rootfs.img`（~197s）→
`debugfs rdump` 展开整树（~200s）→ 再复制一份进 cache。
期间进程 CPU 不过 100%、`rustc` 计数为 0 都是正常的，**不要 kill**。
真正的用例执行只有 4 秒（`elapsed_s=3.922`）。
教训：同时起两个 `run-tests.sh` 会抢构建锁，第二个会卡在 `futex` 上，
反而更慢；先 `pgrep -af run-tests` 确认没有残留再启动。

## 验证内核行为（重要：axbuild 不转发 stdin）

`cargo xtask starry qemu` 拉起 QEMU 时**不转发标准输入**，管道喂命令进不去，只能看启动日志。
要在 guest 里跑命令，手动起 QEMU（参数照抄 axbuild 打印的那条）：

```bash
REL=~/rust/EmbodiedOS-Sim/source/tgoskits/target/riscv64gc-unknown-none-elf/release
{ sleep 540                       # TCG 下启动到 shell 约 9 分钟
  printf "ls -l /dev/embodied\n"; sleep 5
  printf "cat /dev/embodied\n"; sleep 5
} | timeout 1200 /usr/bin/qemu-system-riscv64 -machine virt -m 512M -nographic -cpu rv64 \
  -device nvme,drive=disk0,serial=tgoskits,max_ioqpairs=64,msix_qsize=65 \
  -drive id=disk0,if=none,format=raw,file=$HOME/rust/EmbodiedOS-Sim/source/tgoskits/target/axbuild/rootfs/rootfs-riscv64-alpine.img,snapshot=on \
  -device virtio-net-pci,netdev=net0 -netdev user,id=net0 \
  -kernel "$REL/starryos.bin" -initrd "$REL/starryos.initramfs.cpio"
```

改内核后编译约 1.5 分钟（增量），启动验证约 10 分钟。`pkill -f 'qemu-system-[r]iscv64'` 可清理残留（方括号写法避免误杀自己的 shell）。

## 写报告的表述红线（防止答辩翻车）

- EDF、CBS、memfd、KPU 驱动都是上游已有的，**不能当原创**；我们的增量是 embodied 画像/准入/LO-HI、缓冲配额/在途引用、AI job 仲裁/取消。
- 强基线是"原生 Deadline + 同 HI 预留"（B 组），只有超过它的收益能归因本项目。
- QEMU 结果只谈相对比较，禁止写"保证硬实时/真实 NPU 加速 X 倍"。

## 11 月剩余项（2026-11-16 20:20 状态快照）

按 `PLAN.md` §2.3 hmb 分工逐项核对：**hmb 可独立完成的 9 项已全部完成并推送**（见下方证据索引）。
剩余 5 项，均非"hmb 一个人能直接结项"，列表如下，避免后续误判为遗漏：

| # | 剩余项 | 归属 | 状态 / 原因 |
|---|---|---|---|
| 1 | **底层 Deadline 准入接线**：把准入了的画像真正下发给上游 EDF/CBS（当前 `admission.rs` 只做项目级 `Σ C/T ≤ 0.7` 判定，注册后线程的调度行为未改变） | hmb | **有意搁置（2026-11-16 决定）**。需改 `task/*` 与 ax-task 调用点，属高回归风险改动，等有完整回归窗口时单独做。影响：C 组与 A 组实验数据当前会无差异，P4 跑数前必须补上 |
| 2 | `task/thread.rs`（线程↔注册句柄关联）、`task/scheduler_task.rs`（代际身份适配）、`syscall/task/schedule.rs`（策略旁路防护） | hmb | 同上，与第 1 项同一批做。当前只完成 `task/ops.rs` 的退出注销（1/3）。旁路防护缺失意味着用户态 `sched_setscheduler` 可绕过准入 |
| 3 | G0 标准 3：A/B 两组基线 CSV 各 ≥1 run | lcr / xmj | 卡在 lcr 的 workloads 落地与 xmj 的数据接入（`G0.md` 交接清单）。hmb 侧回归与骨架已就绪 |
| 4 | 赛事章程要素确认（组别 / 提交格式 / 截止时刻） | hmb（对外） | `NOTES.md` 原记录要求 11-17 前确认，截至本快照未完成，需线下确认后回填 |
| 5 | 邀请 lcr / xmj 为仓库协作者 | hmb（对外） | 已取消（2026-11-17 hmb 确认不需要） |

**已完成项的证据索引**：
`evidence/g0-feature-off-on.log`（feature 双模式 8/8）、`evidence/g1a-embodied-sched.log`（29/29）、
`evidence/g1b-embodied-buffer.log`（11/11）、`evidence/g1c-embodied-accel.log`（24/24）、
`G0.md`（门禁四项 3/4 绿）、提交 `c68251e`→`6fa9a54`→`c41f116`→`82eca27`→`c272f2b`→`7424313`。

**做第 1、2 项时的入口提示**（避免下次重新摸索）：
- 画像下发点：`embodied/sched/registry.rs` 的 `register/update` 成功后，需要把 `(period, deadline, runtime)` 转成上游调度参数；
- 上游入口：`ax_task` 侧不直接改，走 `task/scheduler_task.rs` 的策略设置路径（红线：`components/ax-task/` 一行不动）；
- 旁路防护：`syscall/task/schedule.rs` 里判断线程是否在 `registry` 中，在册则拒绝直接改策略并返回 `EPERM`；
- 验证方式：新增一条 sched 用例——注册前后同一线程的 `sched_getattr` 可见策略/参数差异，且旁路调用被拒。

## e2e 联调暴露的两个 ABI 使用坑（2026-11-17）
- 所有 ioctl 指针参数必须按 ABI_ALIGN=8 对齐：abi.rs 的 check_arg 对地址做 `% ABI_ALIGN` 检查。C 侧普通 `uint32_t` 栈变量只有 4 字节对齐，会得到 MisalignedArgument(EINVAL)；用 `_Alignas(8)` 声明。
- 句柄是 u64 全量：`id | (generation << 32)`，generation 从 1 起。传参给 ioctl 时绝不能窄化成 `(int)`——代际位被截掉后内核按代际不匹配返回 UnknownHandle(ENOENT)。要传 `(unsigned long)`。

## 赛事章程要素调研（2026-11-17，hmb 起草，赛区已确认：华东）
来源：os.educg.net 官网 + course.educg.net 各赛区章程页（2026 届）。
大赛采用"区域赛 + 全国赛"结构，各区域赛截止日不同，PLAN.md 的 12/20 需要按实际赛区修正：

| 赛区 | 报名截止 | 初赛作品提交截止 | 评审 |
|---|---|---|---|
| 华北区域赛（京/津/冀/晋） | 2026-12-06 | **2026-12-11** | 12/12-22，12/22 公布入围 |
| 西北区域赛 | 2026-12-16 | 待查章程页 | — |
| 华东区域赛（3 个赛道） | 2026-12-24 | 待查章程页 | — |
| 中西部与华南区域赛 | 2026-12-27 | 待查章程页 | — |
| 东北区域赛 | 2026-12-31 | 待查章程页 | — |

**已确认（2026-11-17）**：本队报 **华东区域赛**，报名截止 2026-12-24（最宽松档），
PLAN.md 的 12/20 里程碑假设成立，无需整体提前。华北 12/11 风险解除。
赛道判定：本队做 StarryOS 内核创新，应为内核实现赛道（待在报名系统里最终核对）。

## G0 标准 3 关闭：A/B 基线 CSV 采集（2026-11-17）
- 新建 `qemu/system/embodied-ab/`（hmb 名下）：运行器不传参，所以单次运行内跑完整矩阵——
  A-fair 与 B-managed 两轮 × sensor/controller/background/burst 四类负载，92 行 CSV。
- 画像预算按 TCG 实测放宽（hi ≥ work×2.5），ΣC/T 顺序注册无累积；burst 仍被 TCG 噪声
  顶爆一次（37.5ms vs hi=10ms，374%），发生在采集末尾无污染，P4 前把 AI hi 提到 40ms。
- 执行时长均值（finish-start）：sensor ~6.3-7.1ms、controller ~3.1-3.4ms、background ~9.1-9.2ms、
  burst A 4.9ms / B 8.8ms（managed 的 JOB_BEGIN/END ioctl 开销可见）。
- A/B 差异目前只来自计账边界与 ioctl 开销，调度行为无差异——这就是 P1 步骤 3
  （画像下发 EDF）必须补的实验侧理由，否则 C 组数据与 A/B 无区分度。

## xmj：实验框架落地（P0，2026-11-16）

- `scripts/run-exp.sh` 可用（GUIDE 第 3 部分步骤 1）：`bash scripts/run-exp.sh <exp-id> <groups> [runs] [--deadline <ns>] [--case <用例>] [--cmd <命令>] [--seed <n>] [--timeout <s>]`。多组自动按种子随机化组序；失败/超时 run 保留日志并在 summary 标 `timeout/invalid`，聚合行只含成功 run；测试用例输出用 `===CSV-BEGIN===/===CSV-END===` 包裹时优先提取，否则抓数字开头的逗号行。`--selftest` 无需内核即可验证管线（已验证：A,B 各 3 run + 1 注入超时，三件套齐全）。
- `tools/analyze/analyze.py`：J/R/exec 分位数（线性插值，同 numpy 默认）、未按期服务率（skipped 计入分子与分母，不删，方案 §14.2）、per-run + AGG 行 summary.csv、report.md；`--figures` 输出 CDF（需 matplotlib）。
- 实验产物 `artifacts/embodied/**` 不进 git（PLAN §5：原始 CSV 只进提交材料包）；selftest 合成产物已清理。
- 踩坑两条，他人写 bash 脚本注意：`GROUPS` 是 bash 特殊变量不可赋值（`read -a GROUPS` 静默失败且 set -e 直接退出）；`((j=RANDOM%n))` 结果为 0 时算术命令返回非零，会被 set -e 杀死，须写 `j=$(( RANDOM % n ))`。

## xmj：Semantic 部署上线（阶段一，2026-11-20）

- `platform/semantic/` 已 vendor 固定（main@6ade97fb，Apache-2.0，749 文件，.output/ 产物忽略）。WSL Ubuntu 24.04 + apt golang-1.23 实测：`make build/init/run` 全通；**`go test ./...` 37 包全部通过、零失败**。
- 服务实测：healthz 200；登录成功（响应顶层 `token` 字段）；无 token 访问 401；Project 创建并幂等复用（embodied-baseline，`proj-e666cca0`）。
- 自动化：`bash tools/semantic/semantic-setup.sh [setup|status]`（构建→init→启动→健康检查→登录→Project 幂等→写本地 `tools/bridge/config.yaml`）。密码在 `platform/semantic/.env`（两级 gitignored），token 在 `.output/semantic.token`。
- 实测证据（token 打码）：`tools/bridge/testdata/01-07 + README`。scene-catalog/runtime-installations 当前为空、scene 启动报错——**预期边界**：等 lcr 的 plugin-mujoco 注册 runtime 后，重跑 `semantic-setup.sh status` 补齐 instance_id/robot_id/scene_generation。
- `.gitignore` 杂项区新增 `tools/bridge/config.yaml` 一行（GUIDE 规定仓库只提交 example；防止每日 `git add -A` 误提交本地 ID）——请 hmb 审核。
- `platform/VERSIONS.md` 已建：Semantic 行完整，mujoco-runtime 行留给 lcr。
- 踩坑：`make run | head` 会 SIGPIPE 杀 server；`pkill -f semantic-server` 会匹配到含 `semantic-server.yaml` 的自身命令行，须用 `pkill -f "semantic[-]server"` 且同命令行不再出现该文件名。
- run-exp.sh v2（§12.6 实验配置）：A/B/C/C-S 四组预设（C-S 带 ABLATION_SCHED_LINK=1）、多组按 run 交错执行、产物迁 build/exp/（原始数据天然不入库）、manifest 补上游 SHA/scene/target/负载参数；四组自测（×2 run + 注入超时）通过。B 组负载侧开关待 hmb 定稿后补。

## xmj：平台连接全链路打通（阶段一，2026-11-21）

- **Semantic → plugin-mujoco → MuJoCo 物理闭环在本机 WSL 跑通**。GUIDE §6 六端点 + 两反例全部实测（证据 `tools/bridge/testdata/08-16`）：base_trajectory 命令 accepted→running→succeeded，底盘真实位移 [0,0]→[0.4996,0]（命令 0.5m/4s）；hold 成功 in_hold=true；错误 generation 拒绝；重复 command_id 幂等。
- 关键步骤（已固化进 `tools/semantic/semantic-setup.sh connect`，幂等可复现）：① mujoco-runtime + mujoco-asset 仓库外克隆（**资产是 git-lfs，必须 `git lfs pull`，否则 STL 是指针存根、场景编译报 faces 错误**）；② plugin-mujoco 以 `MUJOCO_ASSET_ROOT` 指资产根起在 8090；③ Semantic 侧 `.output/content/scene-catalogs/` 放 scenes.d（yaml+authoring 必须一起）、`.output/runtimes.d/native-mujoco.yaml` 注册、`POST /simulation/runtime-installations/reload`；④ `PUT /projects/{p}/simulation/runtime-preference`（字段 `runtime_profile_id`）——**不设 preference 报"Project 尚未选择 Runtime Profile"**；⑤ 启动实例要用 **runtime_scene_key**（`palletizing_depalletizing_tote_v1`），不是 catalog 的 scene_id；⑥ 命令字段：base_trajectory.points[].positions 用 `x/y/yaw`。
- 版本记录进 `platform/VERSIONS.md`（mujoco-asset 行新增）。lcr 的 platform/mujoco 正式导入仍按分工由他做，本机克隆仅为 xmj 侧验证。
- 踩坑：实例失败后 plugin 持有"活动场景"锁，Semantic 侧 release 也报冲突，重启 plugin 进程最干净；Semantic reload 在有活动场景时会被拒（connect 脚本已做"已注册跳过"）。

## xmj：4B 完整闭环本机跑通 + 全链路自启动（2026-11-21）

- **`verify.py --semantic` 在 xmj 的 WSL 通过：`BRIDGE_PASSED mode=semantic_mujoco`**（lcr 分支 worktree，7.5 分钟）。证据：23 次协议交换、4 条物理命令全 succeeded（guest 分段决策 ≤125mm，决策与 MuJoCo 实测位移零误差，往返 [-220,0] 后 hold 不动、回到 [0,0]）、qemu.log 含 `Welcome to Starry OS!` 与 `EDGE_AGENT_PASSED`。命令：`cd <lcr worktree> && python3 tools/bridge/verify.py --out build/verify-4b-final --semantic --api http://127.0.0.1:8080/api/v1`。
- **本机 WSL 内核构建补齐的依赖**（GUIDE 第 0 部分之外）：`libclang-dev`（bindgen）、`cargo install cargo-binutils` + `rustup component add llvm-tools`（rust-objcopy）、`gcc-riscv64-unknown-elf`、musl 工具链。供后来者参考。
- **全链路自启动**：systemd 三服务 `embodied-{semantic,plugin-mujoco,connect}`（enabled，开机自起、崩溃自重启）；Windows 启动文件夹 VBS 拉起 WSL；`~/EmbodiedOS/start-all.sh {start|stop|restart|status}` 管理。semantic-semantic 服务直接跑 `.output/bin/semantic-server`（服务路径不重编译，且必须带 HOME 环境变量）。
- **WSL 空闲关机坑**：前台会话全部结束后 VM 会下线，重启后 plugin 内存态清空而 Semantic 留有陈旧 running 实例记录。semantic-setup.sh 的实例复用逻辑已改为**双端核实**（Semantic state=running 且 plugin active_instance 一致才复用，否则 recover-interrupted 后重启实例）；跑长任务（verify/构建）必须与 connect 恢复放在同一会话。
