# EmbodiedOS 详细执行手册（分人分步操作版）

> 版本：2026-11-15 v1 · 配套文档：`EmbodiedOS_区域赛冲刺实施计划_三人分工版.md`（总览）、`EmbodiedOS_操作系统内核赛道完整实施方案(1).md`（技术细节，下称"方案"，章节号 §N 均指它）
> 本手册回答一个问题：**每个人在每个阶段，打开终端后具体敲什么命令、建什么文件、怎么验证做没做对。**
> 参考机：VMware 虚拟机 101（`abyth@192.168.138.128`，Ubuntu 22.04，仓库在 `~/rust/EmbodiedOS-Sim`）。lcr/xmj 在自己机器上按第 0 部分搭环境。

---

# 第 0 部分：环境配置（三人通用，新机器约 40 分钟）

> 已配好的机器（101）跳过 0.1–0.4，直接从 0.5 开始。
> 所有命令在 **bash 终端**里执行。Windows 下用 VMware 终端或 `ssh abyth@192.168.138.128`。

## 0.1 系统依赖（一次，约 2 分钟）

```bash
sudo apt update
sudo apt install -y build-essential cmake ninja-build pkg-config \
     libudev-dev gcc-riscv64-unknown-elf git curl
```

验证：

```bash
cmake --version | head -1            # >= 3.20
riscv64-unknown-elf-gcc --version | head -1   # 10.x
pkg-config --modversion libudev      # 有版本号输出即可
```

## 0.2 Rust 工具链（约 10 分钟）

国内网络先设镜像（写进 `~/.bashrc` 一劳永逸）：

```bash
cat >> ~/.bashrc <<'EOF'
# Rust 镜像（避免 rustup 下载 403）
export RUSTUP_DIST_SERVER="https://rsproxy.cn"
export RUSTUP_UPDATE_ROOT="https://rsproxy.cn/rustup"
EOF
source ~/.bashrc
```

安装 rustup + 稳定版：

```bash
curl --proto '=https' --tlsv1.2 -sSf https://rsproxy.cn/rustup-init.sh | sh -s -- -y
source ~/.cargo/env
rustc --version        # 1.99.x stable
```

装裸机 RISC-V 目标 + 上游固定的 nightly：

```bash
rustup target add riscv64gc-unknown-none-elf
rustup toolchain install nightly-2026-09-04 --profile minimal \
    --component rust-src --no-self-update
rustup target list --installed   # 应看到 x86_64-... 和 riscv64gc-unknown-none-elf
```

> **坑 1（101 机已踩）**：如果 `rustup target add` 报 403，是工具链 manifest 里硬编码了失效镜像。修复：
> ```bash
> M=~/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/lib/rustlib/multirust-channel-manifest.toml
> cp $M $M.bak
> sed -i 's#https://mirrors.tuna.tsinghua.edu.cn/rustup/dist/#https://rsproxy.cn/dist/#g' $M
> # 然后重试 rustup target add
> ```

## 0.3 musl 交叉工具链（约 5 分钟，构建内核必需）

```bash
mkdir -p ~/toolchains && cd ~/toolchains
curl -fL --retry 3 -o musl.tgz \
  https://github.com/arceos-org/setup-musl/releases/download/prebuilt/riscv64-linux-musl-cross.tgz
tar -xzf musl.tgz && rm musl.tgz
echo 'export PATH="$HOME/toolchains/riscv64-linux-musl-cross/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
riscv64-linux-musl-gcc --version | head -1    # 11.2.1
```

> 这个工具链给 `lwprintf-rs` 等 crate 的 build.rs 用（它们内部调 `riscv64-linux-musl-gcc -print-sysroot`）。缺它，rootfs 构建必挂，报错文案是误导性的 `gcc -print-sysroot: NotFound`。

## 0.4 QEMU（约 5 分钟 / 或 40 分钟自编译）

**路线 A（推荐，先试这个）**：

```bash
sudo apt install -y qemu-system-misc
qemu-system-riscv64 --version
```

**路线 B（若 A 版本过旧跑不起上游测试，或需要统一版本）**：给 101 机上已编译的 QEMU 8.2.2 补 slirp 重编：

```bash
sudo apt install -y libslirp-dev
# 找到当初的 QEMU 源码构建目录（101 上 build 目录含 config.status），cd 进去后：
../configure --prefix=$HOME/.local --target-list=riscv64-softmmu --enable-slirp
make -j4 && make install
qemu-system-riscv64 --version    # 确认 8.2.2
```

**验证 slirp 已有**（这是 101 机当前报错的根因）：

```bash
qemu-system-riscv64 -netdev user,id=t0 -display none -S -monitor none &
sleep 1 && kill %1
# 若打印 "network backend 'user' is not compiled into this binary" 说明还是缺 slirp
```

> **101 机特别提醒**：`~/.local/bin/qemu-system-riscv64`（8.2.2 无 slirp）在 PATH 里优先于 apt 版。若走路线 A，先改名让路：
> ```bash
> mv ~/.local/bin/qemu-system-riscv64 ~/.local/bin/qemu-system-riscv64.bak-noslirp
> hash -r && which qemu-system-riscv64   # 应指向 /usr/bin
> ```

## 0.5 克隆仓库、选分支

```bash
# 首先确认你的 GitHub 账号已被邀请为仓库 Collaborator（hmb 在网页 Settings → Collaborators 添加）
ssh-keygen -t ed25519 -C "你的机器名" -f ~/.ssh/id_ed25519 -N ""
cat ~/.ssh/id_ed25519.pub
# → 把公钥贴到 GitHub 网页：Settings → SSH and GPG keys → Add SSH key

git clone git@github.com:ABYTH-hmb/EmbodiedOS-Sim.git ~/rust/EmbodiedOS-Sim
cd ~/rust/EmbodiedOS-Sim
git checkout lcr     # 或 xmj；hmb 用 main 或 hmb
git log --oneline -3 # 应看到 49e6de2 docs: add sprint plan ...
```

## 0.6 首次基线构建与启动验证（全员 G0 的第一步）

```bash
cd ~/rust/EmbodiedOS-Sim
source ~/.cargo/env
export PATH="$HOME/.local/bin:$HOME/toolchains/riscv64-linux-musl-cross/bin:$PATH"

# ① 构建（首次 10~15 分钟，整个 workspace + rootfs）
bash scripts/build-baseline.sh

# ② 启动 QEMU 采串口日志（参数是秒数超时）
bash scripts/run-baseline.sh 600

# ③ 查看结果
ls build/logs/
tail -40 build/logs/baseline-run-*.log
```

**成功的标志**：串口日志里出现内核启动横幅与 shell 提示符（或测试 runner 输出）。把日志路径记下来，这是 G0 验收物之一。

**原有回归测试**（基线必有失败清单，方案 §4.2）：

```bash
cargo xtask starry test qemu --arch riscv64 --list
cargo xtask starry test qemu --arch riscv64 -c qemu/system 2>&1 | tee build/logs/system-baseline.log
```

> 失败/跳过的用例**原样保留记录**，写入 `NOTES.md` 的"上游已有失败"清单——这些不是我们的锅，但要先知道有哪些。

## 0.7 常用命令速查

| 用途 | 命令 |
|---|---|
| 构建 rootfs+内核 | `bash scripts/build-baseline.sh` |
| 启动 QEMU | `bash scripts/run-baseline.sh 600` |
| 列出全部测试 | `cargo xtask starry test qemu --arch riscv64 --list` |
| 跑某组测试 | `cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-sched` |
| 看上游差异（贡献地图） | `bash scripts/diff-upstream.sh` |
| 同步上游（需先提交本地改动） | `bash scripts/sync-upstream.sh` |
| 快速起 QEMU 调试 | `cd source/tgoskits && cargo xtask starry qemu --arch riscv64` |

---

# 第 1 部分：hmb 操作手册（调度 + 集成）

> 你的产出贯穿全程：先建共享骨架，再做调度创新，同时管合并。

## P0（11/15–11/21）：修阻塞 + 建骨架

### 步骤 1：解决 QEMU slirp（今天，30 分钟）

```bash
# 101 机上，你自己输 sudo 密码
sudo apt install -y qemu-system-misc
mv ~/.local/bin/qemu-system-riscv64 ~/.local/bin/qemu-system-riscv64.bak-noslirp
hash -r
cd ~/rust/EmbodiedOS-Sim && bash scripts/run-baseline.sh 600
tail -40 build/logs/baseline-run-*.log    # 确认启动横幅出现
```

完成标准：串口日志出现启动输出 → 立即把日志提交：

```bash
git add NOTES.md && git commit -m "docs: baseline boot log captured, slirp blocker resolved" && git push origin hmb
```

### 步骤 2：跑全量基线测试，建"上游已有失败"清单（11/16）

```bash
source ~/.cargo/env
cargo xtask starry test qemu --arch riscv64 --list > build/logs/test-list.log
cargo xtask starry test qemu --arch riscv64 -c qemu/system 2>&1 | tee build/logs/system-baseline.log
```

人工过一遍输出：每个 PASS/FAIL/SKIP 记入 `NOTES.md` 新章节 `## 上游基线测试状态`。有 FAIL 的先判断是环境问题（缺资产/超时）还是上游 bug，只修阻碍我们后续工作的。

### 步骤 3：建 `embodied/` 骨架 + feature 开关（11/18–19，约半天）

3.1 加 feature。编辑 `source/tgoskits/os/StarryOS/kernel/Cargo.toml`：

```toml
[features]
embodied = []
```

3.2 建目录与空实现。`source/tgoskits/os/StarryOS/kernel/src/embodied/` 下：

```bash
cd source/tgoskits/os/StarryOS/kernel/src
mkdir -p embodied/sched embodied/buffer embodied/accel
touch embodied/{mod.rs,abi.rs,manager.rs,stats.rs}
touch embodied/sched/{mod.rs,profile.rs,admission.rs,mode.rs,accounting.rs}
touch embodied/buffer/{mod.rs,object.rs,pool.rs,policy.rs,stats.rs}
touch embodied/accel/{mod.rs,job.rs,queue.rs,backend.rs,software.rs}
```

`mod.rs` 骨架（直接可编译的最小内容）：

```rust
//! EmbodiedOS 内核管理层入口。feature "embodied" 关闭时本模块整体不编译。

pub mod abi;
pub mod manager;
pub mod stats;
pub mod sched;
pub mod buffer;
pub mod accel;

/// 子系统初始化。在 root.rs 的内核初始化尾部调用。
pub fn init() {
    manager::init();
    // sched/buffer/accel 的 init 由各 owner 在 P1/P2/P3 各自添加
}
```

其余文件先放 `//! 模块说明注释` + 空占位（如 `pub struct Placeholder;`），保证编译通过。

3.3 接入 `root.rs`。在 `os/StarryOS/kernel/src/root.rs` 模块声明区加：

```rust
#[cfg(feature = "embodied")]
pub mod embodied;
```

在内核初始化流程尾部（找到现有子系统 init 的调用处）：

```rust
#[cfg(feature = "embodied")]
crate::embodied::init();
```

3.4 注册设备。`pseudofs/dev/embodied.rs` 最小骨架（参考同目录 `kpu.rs` 的 DeviceOps 模式）：

```rust
//! /dev/embodied 控制接口。v1 命令分发：sched(hmb)/buffer(lcr)/accel(xmj)。
use super::{Device, DeviceId, DeviceOps, NodeType};
// ... 按文件顶部已有 import 补全

pub const EMBODIED_DEVICE_ID: DeviceId = DeviceId::new(240, 2);

pub struct EmbodiedDev;
// impl DeviceOps for EmbodiedDev { ... ioctl 先返回 ENOTTY }
```

`pseudofs/dev/mod.rs` 设备注册列表加一行（跟 KPU/DMA Heap 同样写法）：

```rust
#[cfg(feature = "embodied")]
root.add("embodied", Device::new(fs.clone(), NodeType::CharacterDevice,
                                 embodied::EMBODIED_DEVICE_ID, Arc::new(embodied::EmbodiedDev)));
```

3.5 验证 feature 开关双向无回归（这是 G0 硬要求）：

```bash
cd ~/rust/EmbodiedOS-Sim/source/tgoskits
# 开关关（默认）
cargo xtask starry build 2>&1 | tail -3
# 开关开：用 axbuild 的 feature 传参方式；若 CLI 不支持，临时在 defconfig 的 toml 里加
cargo xtask starry defconfig qemu-riscv64
cargo xtask starry rootfs --arch riscv64
cargo xtask starry build 2>&1 | tail -3
```

两个方向都编译通过后：

```bash
cd ~/rust/EmbodiedOS-Sim
git add -A && git commit -m "feat(embodied): add subsystem skeleton behind 'embodied' feature

- embodied/{mod,abi,manager,stats}.rs + sched/buffer/accel placeholders
- /dev/embodied char device (major 240 minor 2), ioctl returns ENOTTY
- root.rs conditional init; feature-off build == baseline"
git push origin hmb
```

### 步骤 4：G0 门禁自查（11/21）

- [ ] 串口启动日志在库（或路径+摘要记入 NOTES.md）
- [ ] `--list` 测试清单与基线测试结果记录在 NOTES.md
- [ ] lcr 的 A/B 基线 CSV ≥1 run（问他要，收进你验收清单）
- [ ] `embodied/` 骨架编译通过，feature 开/关均无回归差异

## P1（11/22–11/28）：注册准入闭环

### 步骤 1：`abi.rs` 固定宽度 UAPI（方案 §9.2 直接抄）

按方案 §9.2 的 `struct emb_profile_v1`（56 字节、`_Static_assert`）在 Rust 侧写 `#[repr(C)]` 对应结构，并在 `embodied/abi.rs` 里实现：

```rust
pub const EMB_ABI_VERSION: u32 = 1;

// 命令字（私有 ABI，与 kpu.rs 现有命令不冲突；编号自行分配并记录在此注释里）
pub const EMB_IOC_REGISTER: u32 = 0xE01;
pub const EMB_IOC_UNREGISTER: u32 = 0xE02;
pub const EMB_IOC_JOB_BEGIN: u32 = 0xE03;
pub const EMB_IOC_JOB_END: u32 = 0xE04;
pub const EMB_IOC_GET_PROFILE: u32 = 0xE05;
pub const EMB_IOC_GET_STATS: u32 = 0xE06;
// EMB_IOC_UPDATE / ENTER_HI / EXIT_HI / BUF_* / ACCEL_* 在 P2/P3 按需追加，编号连续分配

pub fn validate_profile(raw: &[u8]) -> Result<TaskProfile, i32> { /* §9.1 校验表 */ }
```

校验顺序照方案 §6.3：abi_version/struct_size → task_class 白名单 → flags==0 → `0 < C_LO <= C_HI <= D` 且 `D==T`（v1 限制）→ cpu 受管白名单。

### 步骤 2：准入事务 `admission.rs`

核心逻辑（伪码 → 真 Rust，全程照 §6.2 保守预留语义）：

```text
register(current_task, profile):
  1. 权限：caller 必须是 current_task 本线程；HC 类别需要管理员授权映射（v1: 全局只读表）
  2. 预占：受管 CPU 0 上 Σ(C_HI/T) + C_HI_new/T <= U_cap(0.60)，失败→ EBUSY，不动账本
  3. 底层准入：DeadlinePolicy::new(C_HI, D, T, NONE) + ThreadHandle::lookup(id).set_policy(...)
     （方案 §6.4 代码直接用；任何错误→回滚步骤 2 预占）
  4. 注册表登记：id+generation 入 manager.rs 注册表，挂 TaskProfile
  5. 失败任一步：逆序回滚已做步骤，返回明确 errno
```

### 步骤 3：`task/` 三个文件对接

- `task/thread.rs`：线程结构里加 `Option<Weak<ManagedHandle>>`（弱引用，不塞热路径大对象）；
- `task/ops.rs`：在 `do_exit` 的实际退出路径加注销钩子——**先禁新引用、撤销排队资源、最后清注册表**（方案 §5.3）；
- `syscall/task/schedule.rs`：受管线程直接调 `sched_setattr`/改亲和性时拒绝（返回 EPERM）或重走准入。

### 步骤 4：测试用例 `embodied-sched/`（照方案 §10.1 CMake 模板）

```bash
mkdir -p source/tgoskits/test-suit/starryos/qemu/system/embodied-sched/src
# CMakeLists.txt 照方案 §10.1 模板逐字抄，project 名改 embodied-sched
# src/ 下：main.c（用例选择器）+ 各用例文件
```

P1 必须过的用例（方案 §10.2 场景矩阵前 4 行）：参数校验、越权注册、超额准入、并发注册。每个用例 main 返回非零=失败。

### 步骤 5：验证与验收

```bash
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-sched
# 全过后提交，commit message 格式：
git commit -m "feat(sched): profile registration with admission transaction

- validate: version/size/class/flags/C<=D==T/cpu whitelist
- admission: U_cap precheck -> upstream DeadlinePolicy -> rollback on fail
- task/ops: unregister on do_exit; schedule.rs blocks policy bypass
- tests: embodied-sched 4 cases pass"
git push origin hmb   # 群里喊验收
```

## P2（11/29–12/5）：LO/HI 模式 + 计账

1. `accounting.rs`：job 边界（JOB_BEGIN/END 两个 ioctl，序号单调校验）+ 执行量 = `ThreadHandle::runtime()` 的差值。**墙钟≠执行量**。
2. `mode.rs`：LO/HI/RECOVERING 状态机。触发：HC 单 job 执行量 > C_LO → HI；恢复：连续 K=100 窗口无违约 → RECOVERING → 分档回 LO。模式切换是**事务**：任何一步失败整体回滚（§15 风险表第 5 行）。
3. HI 副作用只做两件：记录事件 + 通知 buffer/accel 预留的联动接口（P3 才接上）；不承诺暂停任意 Fair 线程。
4. 记录两个时延：阈值→检测、检测→降级完成。导出格式与 xmj 的 analyze 对齐（问 xmj 要列名约定）。
5. 用例：过载注入触发 HI、预算越界（CBS 节流）、模式恢复、退出/TID 重用、策略旁路（§10.2 矩阵后 4 行）。

## P3（12/6–12/12）：联动 + e2e + 消融 + 协议契约

0. **bridge 协议契约（你定，12/1 前冻结）**：消息 JSON 字段、长度前缀帧格式、动作白名单初版、guest 端口约定——写在 `tools/bridge/PROTOCOL.md`，lcr（Edge Agent）和 xmj（bridge）照此实现，两人不各自发明字段。

1. 把 HI 事件接到 lcr 的 buffer（拒绝新 Background 分配）和 xmj 的 accel（拒绝新低关键 job）——统一走 `manager.rs` 的事件订阅，不加新全局锁。
2. `embodied-e2e/` 用例：过载→HI→降级→恢复全链路，断言三个模块的事件序一致。
3. 消融开关 C-S：feature 细分为 `embodied-mode`（关掉=永 LO），实验时开关对比。
4. 合并节奏提高：此时 lcr/xmj 的分支每天至少合一次进 main，冲突当天清。

## P4（12/13–12/19）：冻结与交付

```bash
# 冻结实现：tag
git tag embodiedos-v1 && git push origin embodiedos-v1

# 调度实验（与 xmj 一起跑，你负责解释数据）
bash scripts/run-exp.sh sched A 10   # 示例，具体脚本以 xmj 的为准
```

写报告调度章节（模板问 xmj 要）；按方案 §16 清单逐项打勾；在**另一台干净机器/容器**上按 NOTES.md 从零复现一次构建+一个测试+一条 trace（G5 硬要求）。

## hmb 的合并操作（固定流程，谁喊验收都用这套）

```bash
# 1. 审代码：git checkout lcr && git log --oneline main..lcr && git diff main...lcr
# 2. 本地跑对方的测试用例（embodied-buffer / embodied-accel），全过才收
# 3. 合并：
git checkout main
git merge --ff-only lcr      # 不行就让对方先 rebase main 解决冲突，绝不产生 merge commit
git push origin main
# 4. 同步其他分支基线：
for b in lcr xmj; do git push origin origin/main:refs/heads/$b; done
git checkout hmb && git rebase origin/main
```

---

# 第 2 部分：lcr 操作手册（缓冲 + guest 负载）

> 你前两周的重心是负载程序（全项目的数据来源），后三周做 buffer 创新。

## P0（11/15–11/21）：四类负载骨架

### 步骤 1：环境（0.1–0.6 走完，确认基线启动成功）

### 步骤 2：建 `embodied-runtime/`（11/16）

```bash
cd ~/rust/EmbodiedOS-Sim/source/tgoskits/apps/starry
mkdir -p embodied-runtime/{workloads,edge-agent,libembodied/include}
```

先只做 `workloads/`（C11 静态程序；edge-agent P3 再写）：

```text
workloads/
├── common/metrics.h        # CSV 输出助手：固定列 release_ns,start_ns,finish_ns,exec_ns,...
├── common/spinwork.h       # 按 CLOCK_THREAD_CPUTIME_ID 精确烧 CPU 的 control_work()
├── wl-controller.c         # 周期控制负载：方案 §10.2 的测量骨架逐字落地
├── wl-sensor.c             # 20/30/60 FPS 产生帧 → 写 memfd SPSC ring
├── wl-perception.c         # 从 ring 读帧做固定计算量（校验 CRC），输出摘要
└── wl-background.c         # BE 噪声负载：可调 CPU/内存压力（参数从 argv 进）
```

测量骨架直接用方案 §10.2 那段 C 代码（`sleep_until` + `control_work` + skipped 策略）。**注意**：`control_work` 的循环体频率要实测校准：

```bash
# 在 guest shell 里跑 wl-controller，对照输出的 exec_ns 与参数设定值，
# 调整内层循环次数直到 1ms 误差 <10%，把校准系数写死进 spinwork.h 注释
```

### 步骤 3：memfd SPSC ring（11/17–18）

用户态最小版（`common/shm_ring.h`），同步核心照方案 §7.4 的 `Cursor/can_produce/publish/release`：

```c
// 创建：memfd_create("ring", MFD_CLOEXEC|MFD_ALLOW_SEALING)
// → ftruncate(fd, HEADER + N*(META+PAYLOAD))
// → mmap MAP_SHARED → F_SEAL_SHRINK|F_SEAL_GROW
// 状态机：EMPTY->WRITING->READY->READING->EMPTY；只丢新帧；N 取 2 的幂
```

### 步骤 4：接入 rootfs 并跑通（11/19–20）

负载以普通 C 程序进 rootfs（参照 `test-concurrent-mmap` 的安装方式：`install(TARGETS ... RUNTIME DESTINATION usr/bin/starry-test-suit)`，或单独 app 目录按上游 app 模式）。在 guest 里手工跑：

```bash
# guest shell（run-baseline.sh 进去后）
wl-controller &
wl-sensor 30 &          # 30 FPS
wl-perception &
wl-background --cpu 20 --mem 32 &
```

### 步骤 5：冻结 CSV 格式（11/21，通知 xmj）

```text
release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
```

提交：

```bash
git add -A && git commit -m "feat(runtime): four guest workload skeletons with calibrated spinwork"
git push origin lcr
```

## P1（11/22–11/28）：接注册接口 + A/B 基线

1. `libembodied/`：把 `emb_profile_v1`（方案 §9.2 的 C 结构逐字用）+ ioctl 封装成小库，负载启动时按 argv 指定 `--class HC --clo 1ms --chi 2ms --period 10ms` 注册；注册失败要**打印 errno 并退出**，绝不静默回落 Fair（方案 §10.2）。
2. 跑 **A 组**（全 Fair，不注册）：`wl-*` 四件套 + 采集。
3. 跑 **B 组**（原生 Deadline）：不走 embodied，直接 `sched_setattr` 设同样 C_HI 预算（确认 101 上 syscall ABI 可用，不行就用 hmb 提供的临时注册路径但关闭模式判断）。
4. 每组先各跑 1 run 冒烟，格式给 xmj 检查后再上 10 run。

## P2（11/29–12/5）：buffer 核心

### 步骤 1：对象导入与配额（`buffer/object.rs` + `policy.rs`）

照方案 §7.2/§7.3 逐条实现：

- 导入校验：来源必须是 memfd、检查 seal（SHRINK/GROW 已封）、长度==manager 记录、owner 配额 `checked_add`；
- 四类额度表做成常量初值（CriticalControl/SensorStream/InferenceInput/Background，数值按方案 §7.2 表）；
- 失败回滚：预占→分配→预填充任一步失败，逆序退还。

### 步骤 2：预分配池 + 预填充（`pool.rs`）

用上游已有的 `mlock`/`MADV_POPULATE_WRITE` 分支（`syscall/mm/mmap.rs` [E]），池初始化时逐页预触碰；**失败不得假装驻留**，返回明确错误。

### 步骤 3：SPSC ring 内核侧租约

用户态 ring（P0 已写）注册进 manager；job 拿槽租约后禁止复用；v1 用"消费完一帧等 job 完成"的简化。

### 步骤 4：用例 `embodied-buffer/`（§10.3 表格逐行落）

P2 必过：配额超额拒绝、失败回滚、满队列丢新帧计数正确、在读槽不被覆盖、CRC 一致性。

## P3（12/6–12/12）：在途引用 + 压力 + Edge Agent

0. **Edge Agent（guest 侧，你写，接 xmj 的 bridge）**：按 hmb 12/1 冻结的契约实现 TCP 客户端（连 host 的 `10.0.2.2:端口`）、任务校验、启动受控执行进程、上报 result。断网进入保持状态、重复 sequence 去重（方案 §11.4）。Rust 写，先验证 libc/线程/网络调用在 guest 的兼容性；不行就降级 C。

1. owner 退出路径：禁新引用 → 等 VMA 映射与在途 job 归零 → 释放 → 退额度（§7.3 不变量 5/6）。与 hmb 的 `task/ops.rs` 钩子联调。
2. 用例补：故障退出（producer/consumer 被 kill）、恶意输入（错 fd/越界/截断 memfd——内核不能 panic）、内存压力（背景进程挤兑，关键池保留）。
3. AoI/丢帧计数导出（与 xmj 对齐列名）。

## P4：缓冲实验（§10.3 三组对照）

| 组 | 数据通路 | 参数扫描 |
|---|---|---|
| A | pipe 复制 | 帧大小 4KiB/64KiB/921600B/4MiB × N=4/8/16 |
| B | 原生 memfd ring（同预填充） | 同上 |
| C | 受管 pool/ring | 同上 |

每配置 ≥10 run，随机化顺序，原始 CSV 归档给 xmj。报告缓冲章节：copy 字节数、缺页计数（预热/稳态分开）、AoI、丢帧率。

---

# 第 3 部分：xmj 操作手册（AI 管理 + 实验/报告）

> 你有两个身份：P0–P3 是 accel 内核开发者；从 P0 第一天起还是实验工程师和报告作者。

## P0（11/15–11/21）：实验框架（先于内核代码！）

### 步骤 1：写 `scripts/run-exp.sh`（11/15–16，约半天）

核心要求（方案 §14.4）：独立 run 编号、随机化组序、每 run 三件套。

```bash
#!/usr/bin/env bash
# 用法: bash scripts/run-exp.sh <exp-id> <group> <runs>
# 产物: artifacts/embodied/<exp-id>/{manifest.json, raw/run-XX.csv, summary.csv}
set -euo pipefail
EXP=$1; GROUP=$2; RUNS=${3:-10}
D=artifacts/embodied/$EXP; mkdir -p $D/raw
# manifest: base SHA、工具版本（rustc -Vv、qemu --version）、组别、种子
{ git rev-parse HEAD; rustc -Vv | head -2; qemu-system-riscv64 --version | head -1; } \
    > $D/manifest.json 2>&1
# 组序随机化：
GROUPS shuffled by shuf --random-source=<(yes)
# 每 run：启动 QEMU（固定 vCPU/RAM/参数）→ 跑负载 → 抓 CSV → 编号保存 → 杀进程
```

写完立刻用 hmb 的基线跑一轮空转验证三件套齐全。

### 步骤 2：`tools/analyze/`（11/17–18）

语言随意（Python 最快）。输入 run-XX.csv，输出：

- 分位数 P50/P95/P99/P99.9（R、J、queue wait 等，列名对应 P0 冻结的 CSV）；
- 违约率 = `(违约 job + skipped) / planned`（分母规则照方案 §14.2，**skipped 不能删**）；
- 每组输出的图：响应分布（CDF/箱线）、时间线、AoI。

### 步骤 3：报告骨架（11/19–20，半天）

建 `REPORT.md`（本地 E 盘或仓库外，**不进 git**——按你简化仓库的决定）：按方案 §16 的报告条目建九个空章节，每章先写"要回答什么问题、要哪些数据"。P1 起每次实验后填数据，杜绝最后一周写报告。

### 步骤 4：accel 纯逻辑开工（11/20–21）

`accel/job.rs` 状态机（方案 §8.3 图逐字实现）+ `backend.rs` trait（§8.4）。这部分是**不依赖内核的纯逻辑**，写成 `#![cfg_attr(not(test), no_std)]` 风格，先在 host 上 `cargo test` 跑单测：

```bash
cd ~/rust/EmbodiedOS-Sim/source/tgoskits/os/StarryOS/kernel
# 临时 host 测试法：单独建一个只依赖 core 的测试 crate，或用 #[cfg(test)] 在 std 下测
cargo test -p <你的测试crate>
```

覆盖：排序（受信关键性→类内 deadline→提交序号）、状态迁移合法性（非法迁移 panic）、唯一终态断言。

## P1（11/22–11/28）：job 骨架进内核

1. 把 host 测过的 job.rs/queue.rs/backend.rs 挂进 `embodied/accel/`，接 manager 注册表（owner_generation）。
2. 定时后端 `software.rs`：提交 → 定时器到点发完成事件 → manager 工作线程更新状态并唤醒等待者。**IRQ/定时器回调里只发有界事件**，状态变更在线程上下文。
3. 支持故障注入参数（延迟完成/永不完成/重复完成/迟到完成）——这是 P3 消融的弹药，现在就要留。
4. A 组 accel 基线：同容量 FIFO、无仲裁——用 run-exp.sh 采第一组 AI 指标（submit/start/finish 三点拆开）。

## P2（11/29–12/5）：队列、超时、取消

1. 有界队列：owner + 全局的 job 数/在途字节上限；满返回 EAGAIN。
2. 超时语义：QUEUED 过期 → EXPIRED；RUNNING 超时 → 记 deadline_miss + 发起取消请求（**不是**直接释放资源）。
3. 取消：QUEUED 可取消；RUNNING 返回 `CancelOutcome::NotSupported`（定时后端 v1）；迟到完成用 job generation 去重，保证唯一终态。
4. 用例 `embodied-accel/`：方案 §10.4 那行清单全列（同 deadline 稳定排序、插队、满队列、无权限缓冲、非法输出区间、QUEUED 取消、超时后完成、重复完成、owner 退出、永不完成）。

## P3（12/6–12/12）：CPU 后端 + 联动 + 消融 + **Semantic 部署**

### 步骤 0：Semantic-Framework 最小部署（本阶段新增，xmj 主责）

目标不是完整机器人场景，而是**方案 §11.2 步骤 B 的及格线**：Studio 下发一个任务 → Agent 拆解 → Pilot 路由 → bridge → guest Edge Agent 收到 → 反馈回 Studio。观测数据来自离线 trace（不部署 MuJoCo），这条在报告里如实标注。

前置：12/1 前 hmb 定好 bridge 协议契约（消息 JSON 见下），lcr 的 Edge Agent 按契约实现 guest 端。

```bash
# ① 装 Go（Ubuntu 22.04 apt 只有 1.18，Semantic go.mod 声明 1.23，必须用 tarball）
curl -fLO https://go.dev/dl/go1.23.4.linux-amd64.tar.gz
sudo rm -rf /usr/local/go && sudo tar -C /usr/local -xzf go1.23.4.linux-amd64.tar.gz
echo 'export PATH=$PATH:/usr/local/go/bin' >> ~/.bashrc && source ~/.bashrc
go version    # go1.23.x

# ② 克隆并构建（固定 main@6ade97f，与方案核对基准一致）
cd ~/rust && git clone https://github.com/insightos-community/Semantic-Framework
cd Semantic-Framework && git checkout 6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7
go build ./...
# 代理失败时：go env -w GOPROXY=https://goproxy.cn,direct

# ③ 起服务（按仓库 README/配置；Studio 前端在浏览器，Server 后台在 VM 内）
# 记录启动命令与端口进 NOTES.md

# ④ tools/bridge/（host 侧，Go 或 Python 均可）
#   - TCP listener，guest 主动连（QEMU user 网络里 guest 访问 host = 10.0.2.2）
#   - 消息格式（hmb 契约）：长度前缀(4B) + JSON，字段照方案 §11.3：
#     {"version":1,"task_id":"...","sequence":N,"action":"move_target","arguments":{...},"ttl_ms":500}
#   - 动作白名单、重复 sequence 去重、限流（大帧不挤控制包）

# ⑤ 注册一个最简执行 Ability/Skill（方案 §11.2：不改 Pilot 全协议，
#    在受控 Skill/Ability 适配层把选定动作转发到 bridge）→ 端到端联调
```

验收（12/12 前）：Studio 发 `move_target` → guest Edge Agent 日志显示收到 task_id → guest 回 `result` → Studio 显示完成。断网重连、重复命令去重行为正确（方案 §11.4）。

> 时间不够时的降级：跳过 Studio/Agent，只做 Pilot → bridge → Edge Agent 的三段联调，报告标注"Studio 层未接"。**绝对禁止**在演示里用 host 脚本伪装 guest 反馈。

### 步骤 1–4：CPU 后端 + 联动 + 消融（原计划不变）

1. CPU worker 后端：低优先级 worker 执行固定数值块，**块间检查取消**；最大块时间作为测量指标上报。
2. 接 hmb 的 HI 事件：拒绝新低关键 job（EAGAIN）+ 取消尚未运行的低关键 job。
3. 消融开关 C-A：feature `embodied-accel-prio` 关闭=退化为同容量 FIFO。
4. 跑"高关键 job 被当前低关键 job 阻塞时间"实验——**如实报告阻塞**，不写成可抢占。

## P4（12/13–12/19）：报告与交付（你的主战场）

1. 12/13 前：三个模块的实验数据全部归档（跟 hmb/lcr 收）。
2. 12/14–16：报告成文——动机/架构/增量/不变量/实验方法/结果/代价/限制。**每一句性能表述对照 §14.5 红线自查**。
3. 12/17–18：三条演示 trace 定稿（正常闭环/过载降级恢复/故障保持，离线回放版）；图表定稿。
4. 12/19：按方案 §16 交付清单逐项打勾，打包提交材料（源码 diff 即 `scripts/diff-upstream.sh` 输出 + 报告 + 数据 + trace + 复现说明）。

---

# 第 4 部分：协作操作细节

## 4.1 每日个人循环（三人相同）

```bash
cd ~/rust/EmbodiedOS-Sim
git fetch origin
git rebase origin/main          # 冲突当天解决，解决不了升级给 hmb
# ...开发...
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-XXX   # 自己的用例全过
git add -A && git commit -m "模块: 一句话说清改了什么和为什么"
git push origin <你的分支>
# 群里发：今天完成/阻塞项（22:00 站会前）
```

## 4.2 commit message 规范

```text
feat(sched|buffer|accel): <一句话>
feat(runtime): <guest 负载相关>
test(embodied-XXX): <用例>
fix(embodied): <修复>
docs: <文档/NOTES>
build: <脚本/构建>
```

## 4.3 冲突高发点与处理

| 文件 | 高发原因 | 规则 |
|---|---|---|
| `pseudofs/dev/embodied.rs` ioctl 分发 | 三人都要加命令 | P3 前各写各的 handler 文件；P3 由 hmb 一次性接线 |
| `Cargo.toml` features | 都加子 feature | 子 feature 由 owner 自己加，主 feature 只 hmb 动 |
| `NOTES.md` | 都追加记录 | 只**追加自己的小节**，不改别人的段落 |
| `manager.rs` | 都要挂 hook | 通过 hmb 提供的注册接口，不直接改内部 |

## 4.4 101 虚拟机 SSH 速查（Windows 宿主侧）

```powershell
ssh abyth@192.168.138.128          # 免密已配
# 文件传输：scp 本地文件 abyth@192.168.138.128:~/目标
# 长任务跑后台：在 VM 里用 tmux（apt install tmux），防止 SSH 断线杀掉构建
```

## 4.5 每天 22:00 站会模板（群里发 3 行）

```text
@hmb: done: P1 步骤2 准入事务 | next: task/ops 退出钩子 | block: 无
```

block 超半天 → 立即拉群通话；涉及设计分歧 → 当晚定，不拖到第二天。

---

## 附：一页检查表（打印贴墙上）

| 阶段末 | 全员必须同时满足 |
|---|---|
| 11/21 | 启动日志✓ 测试清单✓ A/B 基线✓ 骨架编译✓ feature 开关无回归✓ |
| 11/28 | 注册准入 4 用例✓ A/B 基线各≥1run✓ accel 状态机单测✓ 报告骨架✓ |
| 12/5 | HI 触发+时延日志✓ buffer 配额用例✓ accel 超时取消用例✓ 数据持续归档✓ |
| 12/12 | e2e 闭环✓ 三模块联动✓ C-S/C-A 开关✓ 压力/故障用例✓ |
| 12/19 | ≥10run 实验✓ 报告✓ 3 条 trace✓ 干净环境复现✓ 交付清单打勾✓ |
