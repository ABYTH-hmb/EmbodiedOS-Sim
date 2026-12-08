# EmbodiedOS 三人协作与 12 月 20 日交付实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 三人团队在 2026 年 12 月 20 日前，基于固定版本 TGOSKits/StarryOS 完成 EmbodiedOS 的三项内核机制、QEMU 测试、Semantic 场景联调、实验报告和区域赛提交材料。

**Architecture:** Linux/WSL2 宿主机运行 Semantic、桥接器、QEMU 与分析工具；QEMU RISC-V64 guest 运行 StarryOS、Edge Agent、感知/控制负载和新增的 Embodied Manager。内核以 `/dev/embodied` 提供版本化 UAPI，统一管理混合关键性调度、实时共享缓冲和 AI job 队列；性能结论只来自固定输入的 guest 本地实验，Semantic 用于端到端场景验证。

**Tech Stack:** Rust `no_std`、TGOSKits/StarryOS、RISC-V64、QEMU、C11 guest 测试程序、Rust Edge Agent、Go/Python host bridge、Semantic-Framework、Git/GitHub。

**Spec:** `E:\比赛\os\EmbodiedOS_操作系统内核赛道完整实施方案(1).md`

## Global Constraints

- 技术内容严格以指定方案为准，不另起一套简化架构。
- TGOSKits 固定到 `dev@3686ff71f00072fdf13edc3785c06a790899d47b`。
- Semantic-Framework 固定到 `main@6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7`。
- Rust 工具链使用仓库指定的 `nightly-2026-09-04`。
- 主线只使用普通 QEMU RISC-V64 virt；K230、真实 NPU、真实机器人和硬实时认证不进入区域赛必做范围。
- 三人每天每人约投入 3 小时，合计约 9 人时/日。
- 12 月 10 日功能冻结，12 月 14 日实验数据冻结，12 月 18 日提交包冻结，12 月 19 日完成上传，12 月 20 日只处理平台异常。
- 所有项目资料、代码和比赛材料统一保存在 `E:\比赛\os`；不建立复杂的日志归档体系，只保留复现所需的版本说明、原始 CSV、汇总表和最终图表。
- 性能实验必须比较 A/Fair、B/原生 Deadline、C/完整候选和 C-S/C-M/C-A 三项消融。
- QEMU 结果只表述为固定环境下的相对行为，不声称真实硬件硬实时或真实 NPU 加速。

## Review Focus

1. UAPI 的版本、结构体长度、未知 flag、保留字段、用户地址和权限校验必须在改变内核状态之前完成。
2. 线程退出、地址空间退出、重复注销、取消/完成竞态和迟到设备事件不能造成资源泄漏、重复完成或 UAF。
3. LO/HI 模式切换不能绕过现有 Deadline 准入，恢复不能导致局部 CPU 超售。
4. 共享缓冲必须明确所有者、映射引用和在途 job 引用；慢消费者时不能覆盖仍在使用的槽。
5. 实验失败、QEMU 超时或数据不完整时必须在结果表中标记无效，不能混入成功样本。

---

## 1. 团队分工总览

### 1.1 分支与负责人

| GitHub 分支 | 负责人 | 主责模块 | 第二职责 | 禁止擅自修改 |
| --- | --- | --- | --- | --- |
| `hmb` | hmb | 核心框架、UAPI、混合关键性调度、主分支集成 | 构建基线、回归、技术答辩主线 | 不替代 lcr 重写 buffer，不替代 xmj 重写 accel/bridge |
| `lcr` | lcr | 实时共享缓冲、内存配额、Sensor/Perception 用户态负载 | Buffer 实验、数据正确性、内存章节 | 不直接修改 UAPI 编号和 manager 公共数据结构 |
| `xmj` | xmj | AI job 管理、软件后端、Semantic bridge、自动实验 | 数据分析、视频/PPT、许可证和贡献地图 | 不直接修改调度准入和 buffer 生命周期 |

### 1.2 共享文件所有权

以下文件容易产生冲突，只由 hmb 合并修改：

- `os/StarryOS/kernel/src/root.rs`
- `os/StarryOS/kernel/Cargo.toml`
- `os/StarryOS/kernel/src/embodied/mod.rs`
- `os/StarryOS/kernel/src/embodied/abi.rs`
- `os/StarryOS/kernel/src/embodied/manager.rs`
- `os/StarryOS/kernel/src/pseudofs/dev/embodied.rs`
- `os/StarryOS/kernel/src/pseudofs/dev/mod.rs`
- `test-suit/starryos/qemu/build-riscv64gc-unknown-none-elf.toml`

lcr、xmj 若需要增加 UAPI：先在 `docs/embodied/uapi-change-request.md` 写字段、命令、错误码、权限和测试，hmb 在 24 小时内合入公共文件；不得三个人同时编辑 `abi.rs` 或 `embodied.rs`。

### 1.3 每日工作节奏

每人每天 3 小时按以下方式使用：

1. 10 分钟：查看 GitHub Project、CI 和前一天阻塞。
2. 120 分钟：完成当天唯一主任务，禁止同时开启多个半成品。
3. 35 分钟：运行本模块测试，在 PR 中记录命令和通过/失败结果。
4. 35 分钟：评审另一名成员的 PR，或根据评审修复问题。
5. 20 分钟：在 GitHub Project 更新任务状态和第二天目标。

每天 22:30 前必须留下一个可审查提交，或者在 GitHub Project 写明阻塞原因。无需单独建立每日 Markdown 日志。

## 2. GitHub 协作流程

### 2.1 分支模型

```text
upstream 固定提交
        │
      main  ← 仅保存通过测试的集成结果，禁止直接 push
     /  |  \
  hmb  lcr  xmj  ← 三个已有个人开发分支
```

- 三人只向自己的同名分支提交。
- PR 统一从个人分支合入 `main`。
- `main` 开启保护：至少 1 人批准、CI 通过、禁止 force push。
- 每个 PR 只解决一个可验收任务；建议不超过约 500 行有效代码，机械生成文件除外。
- PR 合并后，其他两人当天把 `origin/main` 合并回个人分支，不使用会改写共享历史的强制推送。

同步命令示例：

```bash
git switch hmb                 # lcr/xmj 替换为自己的分支
git fetch origin
git merge --no-ff origin/main
git push origin hmb
```

### 2.2 Commit 规范

```text
build: 固定工具链、配置、rootfs 或构建脚本
feat(sched): 调度与模式管理
feat(buffer): 缓冲区与内存配额
feat(accel): AI job 与后端
feat(runtime): guest 用户态运行时
feat(semantic): Semantic bridge/Skill
test: 单元、QEMU 或回归测试
bench: 性能实验与统计工具
docs: 设计、实验、比赛材料
fix: 已定位问题修复
```

每个 PR 模板必须填写：

```text
目标：
修改文件：
新增/修改接口：
运行命令：
预期结果：
实际结果：
风险与回滚方法：
是否影响其他成员：
```

### 2.3 合并顺序

同一天存在依赖时固定顺序：

1. hmb 合入公共 ABI/manager 接口。
2. lcr 合入 buffer 实现与测试。
3. xmj 合入 accel/bridge 实现与测试。
4. hmb 合入集成适配与完整回归。

## 3. 简化后的最终项目结构

项目仍然是完整的 TGOSKits 仓库，只把你们新增和需要修改的部分保持简单。`[M]` 表示修改上游文件，`[N]` 表示新增。

```text
tgoskits/
├── os/StarryOS/kernel/
│   ├── Cargo.toml                         # [M] 增加 embodied feature
│   └── src/
│       ├── root.rs                        # [M] 初始化 embodied
│       ├── embodied/                      # [N] 全部内核创新集中在这里
│       │   ├── mod.rs                     # 总入口、初始化、公共状态
│       │   ├── abi.rs                     # ioctl 命令和 UAPI 结构体
│       │   ├── manager.rs                 # 注册、所有权、统一清理
│       │   ├── sched.rs                   # 画像、准入、LO/HI、计账
│       │   ├── buffer.rs                  # 缓冲池、SPSC ring、配额
│       │   └── accel.rs                   # AI job、队列、软件后端
│       ├── task/
│       │   ├── thread.rs                  # [M] 保存轻量注册句柄
│       │   ├── scheduler_task.rs          # [M] 调度接口适配
│       │   └── ops.rs                     # [M] 退出清理
│       ├── pseudofs/dev/
│       │   ├── mod.rs                     # [M] 注册设备
│       │   └── embodied.rs                # [N] /dev/embodied
│       └── syscall/task/schedule.rs       # [M] 防止绕过准入
├── apps/starry/embodied-runtime/           # [N] guest 用户程序
│   ├── Cargo.toml
│   ├── embodied_uapi.h
│   └── src/
│       ├── main.rs                        # Edge Agent
│       └── bin/                           # sensor/perception/controller/inference
├── tools/embodied/                         # [N] host 端三个简单工具
│   ├── bridge.py                          # Semantic 与 guest 通信
│   ├── replay.py                          # 固定任务回放
│   └── analyze.py                         # CSV 汇总和出图
├── test-suit/starryos/qemu/system/
│   ├── embodied-sched/                    # [N] 调度测试
│   ├── embodied-buffer/                   # [N] 缓冲测试
│   ├── embodied-accel/                    # [N] AI job 测试
│   └── embodied-e2e/                      # [N] 综合测试
├── results/                                # [N] 只保留必要实验结果
│   ├── raw/                               # 每次实验的 CSV
│   ├── summary.csv                        # 汇总数据
│   ├── figures/                           # 最终图表
│   └── report.md                          # 实验说明和结论
└── docs/embodied/
    ├── README.md                           # 架构、构建、运行、Semantic 接入
    ├── design.md                           # 三项内核机制和 UAPI
    └── contribution.md                     # 上游来源、修改文件、三人贡献
```

第一版明确不创建：

- 单独的 `stats.rs`、`profile.rs`、`admission.rs`、`mode.rs`、`accounting.rs` 等过细文件；这些逻辑先合并到 `sched.rs`。
- buffer 和 accel 的多层子目录；第一版分别放在 `buffer.rs` 和 `accel.rs`。
- `artifacts/<experiment-id>/manifest/configs/logs` 等多层归档。
- 每日 Markdown 日志、单独的限制文档、单独的实验协议文档。
- K230、真实设备和第二架构目录。

如果某个 Rust 文件实际超过约 800 行且多人修改冲突明显，再按功能拆分；不能为了目录看起来专业而提前拆出大量空文件。

比赛材料统一简化为：

```text
E:\比赛\os\submission\
├── 源码说明.md
├── 技术报告.pdf
├── 答辩PPT.pdf
├── 演示视频.mp4
├── 实验结果.zip
└── 提交检查表.md
```

## 4. 公共接口冻结方案

### 4.1 UAPI v1

hmb 在 11 月 21 日前冻结第一版：

- `EMB_IOC_REGISTER` / `EMB_IOC_UNREGISTER`
- `EMB_IOC_UPDATE`
- `EMB_IOC_JOB_BEGIN` / `EMB_IOC_JOB_END`
- `EMB_IOC_GET_PROFILE` / `EMB_IOC_GET_STATS`
- `EMB_IOC_ENTER_HI` / `EMB_IOC_EXIT_HI`
- `EMB_IOC_BUF_REGISTER` / `EMB_IOC_BUF_RELEASE`
- `EMB_IOC_ACCEL_SUBMIT` / `EMB_IOC_ACCEL_WAIT` / `EMB_IOC_ACCEL_CANCEL`

全部结构体包含：

- `abi_version = 1`
- `struct_size`
- 固定宽度 `u32/u64`
- `flags` 和保留字段
- 不出现 `usize`、裸指针、Rust `bool` 或未校验枚举

### 4.2 模块间接口

调度模块向 manager 提供：

```text
register_profile(owner, profile) -> handle
update_profile(handle, profile) -> result
job_begin(handle, sequence, release_ns) -> result
job_end(handle, sequence, finish_ns) -> result
on_runtime_event(handle, consumed_ns) -> event?
unregister_owner(owner) -> cleanup_report
```

buffer 模块向 manager 提供：

```text
register_buffer(owner, object, class, quota) -> buffer_handle
acquire_slot(buffer_handle) -> slot_lease
publish_slot(slot_lease, data_len, sequence) -> result
consume_slot(buffer_handle) -> frame_lease
release_slot(frame_lease) -> result
unregister_buffer(owner, buffer_handle) -> deferred_or_done
```

accel 模块向 manager 提供：

```text
submit_job(owner, request) -> job_handle
wait_job(owner, job_handle, timeout) -> job_result
cancel_job(owner, job_handle) -> cancel_result
on_backend_completion(epoch, job_handle, result) -> transition_result
cleanup_owner(owner) -> cleanup_report
```

具体 Rust 类型根据上游风格实现，但函数语义、所有权和错误码不得由各分支自行改变。

## 5. 六阶段总路线

| 阶段 | 日期 | 目标 | 结束门禁 |
| --- | --- | --- | --- |
| P0 基线 | 11/15-11/17 | 固定源码、容器、工具、启动与上游测试 | G0：两名成员可从干净环境启动 StarryOS |
| P1 契约与负载 | 11/18-11/21 | 源码走读、UAPI v1、四类负载、测试骨架 | G1：接口冻结，A/Fair 基线可采集 |
| P2 三模块并行开发 | 11/22-12/02 | 调度、缓冲、AI job 分别形成独立闭环 | G2：三个专项测试各自通过 |
| P3 集成与 Semantic | 12/03-12/10 | 三模块联动、离线回放、在线 task/result、回归 | G3：完整 e2e 通过并功能冻结 |
| P4 实验与归因 | 12/11-12/14 | A/B/C、消融、故障和统计审计 | G4：数据冻结，关键结论可追溯 |
| P5 材料与提交 | 12/15-12/20 | 报告、PPT、视频、冷启动复现、上传 | G5：12/19 获得提交回执 |

## 6. 分阶段具体任务

### P0：基线建立（11 月 15 日-11 月 17 日）

#### hmb

- [ ] 固定 TGOSKits 提交并创建 `embodiedos-base` tag。
- [ ] 保存 `rustc/cargo/qemu/uname` 版本和容器 digest。
- [ ] 执行 `cargo xtask starry defconfig qemu-riscv64`、rootfs、build、qemu。
- [ ] 在 `docs/embodied/README.md` 记录 base SHA、工具版本、唯一构建命令和启动结果。

#### lcr

- [ ] 从空缓存独立复现构建和启动。
- [ ] 运行原有 mmap、memfd、futex 相关测试并记录基线失败。
- [ ] 核对 shared/memfd/mmap/DMA-BUF 生命周期路径。

#### xmj

- [ ] 独立运行测试列表与 `qemu/system` 冒烟测试。
- [ ] 固定 Semantic 提交，执行 `go test ./...` 或记录依赖阻塞。
- [ ] 建立 GitHub Project 看板、PR 模板和每日记录模板。

#### G0 验收

- [ ] 至少 hmb+lcr 两个环境可以启动相同 SHA 的 StarryOS。
- [ ] 保存上游已有失败/跳过列表，不能把它们算作新增回归。
- [ ] 三个个人分支均已合并相同的 `main` 基线。

### P1：接口契约与基线负载（11 月 18 日-11 月 21 日）

#### hmb

- [ ] 创建 `embodied/{mod,abi,manager,sched,buffer,accel}.rs` 最小骨架并受 feature 控制。
- [ ] 定义 UAPI v1、错误码、权限、owner/handle/generation 语义。
- [ ] 为版本错误、结构体尺寸、未知 flag、越权 HC 注册编写失败测试。
- [ ] 11 月 21 日合入公共接口冻结 PR。

#### lcr

- [ ] 创建 Sensor、Perception、Controller、Background C11 负载骨架。
- [ ] 使用绝对时间释放、真实 CPU 时间工作量和结构化 CSV。
- [ ] 建立 `embodied-buffer` CMake 子项目和 copy/shared 基线接口。

#### xmj

- [ ] 创建 `embodied-accel`、`embodied-e2e` 测试骨架。
- [ ] 定义一个固定任务 JSON 示例和 host/guest 相对期限规则。
- [ ] 建立简单实验运行脚本，失败时在 CSV 的 `status` 列标记无效。

#### G1 验收

- [ ] feature 关闭时行为与上游基线一致。
- [ ] `/dev/embodied` ABI 头文件和 Rust 布局断言一致。
- [ ] A/Fair 基线能产生包含 release/start/finish、CPU 时间和 status 的 CSV。

### P2：三模块并行开发（11 月 22 日-12 月 2 日）

#### hmb：混合关键性调度

- [ ] 实现 HC/SC/AI/BE 任务画像及 `0 < C_LO <= C_HI <= D = T` 校验。
- [ ] 实现单受管 CPU 的 HI 预算准入，并继续走上游 Deadline 准入。
- [ ] 对接 `ThreadHandle`、运行时计账和 job begin/end。
- [ ] 实现 LO、HI、RECOVERING 状态机和连续健康窗口恢复。
- [ ] 实现线程退出/更新竞态清理。
- [ ] 完成注册、越权、超额、模式切换、恢复和退出 QEMU 测试。

验收命令：

```bash
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-sched
```

  预期：全部测试进程返回 0，无 panic/死锁；控制台能观察到 LO→HI→RECOVERING→LO 事件。

#### lcr：共享缓冲与实时内存

- [ ] 实现 buffer owner、handle、generation、mapping ref 和 in-flight ref。
- [ ] 实现固定预分配池及 owner/类别双配额。
- [ ] 实现 SPSC ring 的 Free→Writing→Ready→Reading→Free 状态。
- [ ] 实现满/空、慢消费者、回绕、异常退出和延迟回收。
- [ ] 接入现有 memfd/MAP_SHARED/预触碰机制，不重复实现 VM。
- [ ] 实现 CRC/sequence/data_len 校验和 copy/shared/managed 三组测试。

验收命令：

```bash
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-buffer
```

预期：无撕裂、越界和未解释丢帧；释放最后引用后对象计数和配额回到初值。

#### xmj：AI job 与软件后端

- [ ] 实现 job handle、owner generation、epoch 和唯一终态。
- [ ] 实现关键性、absolute deadline、sequence 的稳定有界队列。
- [ ] 实现 `Queued/Running/Completed/CancelRequested/Cancelled/TimedOut/Failed` 转换。
- [ ] 实现定时完成模型和固定种子 CPU worker 后端。
- [ ] 处理满队列、排队过期、运行超时、取消/完成竞争和迟到完成。
- [ ] 实现正常、拥塞、故障、恢复 QEMU 测试。

验收命令：

```bash
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-accel
```

预期：每个 job 只有一个终态；取消不会提前释放仍在使用的 buffer；故障后可继续提交新 job。

#### G2 验收

- [ ] 三个专项测试均能独立运行，失败能传播到外层 runner。
- [ ] 每个模块都有 unit/边界/QEMU 集成三层证据。
- [ ] 12 月 2 日后不再改变 UAPI 字段含义，只允许兼容性修复。

### P3：联动、Semantic 与功能冻结（12 月 3 日-12 月 10 日）

#### 12 月 3 日-12 月 5 日：三模块联动

- hmb：把模式变化与 buffer/accel 策略联动；HI 时保护 HC/SC、限制 AI/BE。
- lcr：保证 accel job 持有输入/输出 buffer lease，完成或终态后释放。
- xmj：补充过载、后端停顿、断网和迟到事件注入。
- 全员：运行 `embodied-e2e` 离线固定 trace。

#### 12 月 6 日-12 月 8 日：Semantic 接入

- xmj：实现 host `embodied-bridge`，连接 Pilot/Skill 执行入口，完成白名单、长度限制、TTL、sequence 去重和记录/回放。
- lcr：实现 guest Edge Agent 的网络收包、任务转换、Sensor/Perception/Controller 启动与结果上报。
- hmb：实现本地授权映射；host 的 `profile_hint` 不能直接授予 HC。
- 三人共同完成三条场景：正常目标移动、过载降级恢复、断网/后端故障保持。

Semantic 接入链：

```text
Semantic Server/Workflow
        ↓
Pilot + EmbodiedOS Skill/Ability
        ↓
host embodied-bridge
        ↓ TCP，长度前缀 + 有限 JSON，地址可配置
guest Edge Agent
        ↓ ioctl
/dev/embodied
        ↓
sched + buffer + accel managers
```

12 月 8 日止损：若完整 Semantic 在线链路不稳定，保留真实 Bridge 与固定 Semantic trace，使用离线 replay 完成确定性演示；不得因此推迟内核冻结。

#### 12 月 9 日-12 月 10 日：回归和冻结

- [ ] feature on/off 两套构建均通过。
- [ ] 运行受影响的 StarryOS 原有调度、mmap、futex、设备测试。
- [ ] 执行至少 10,000 次注册/注销、buffer/job 提交/释放循环。
- [ ] 三人从 README 独立运行一次完整演示。
- [ ] 12 月 10 日创建 `v0.9-feature-freeze` 标签。

### P4：正式实验与归因（12 月 11 日-12 月 14 日）

#### 统一实验矩阵

| 组 | 调度 | 内存 | AI 队列 |
| --- | --- | --- | --- |
| A | Fair | pipe/copy | FIFO |
| B | 原生 Deadline，同 C_HI | 原生 memfd ring，同等预触碰 | 同容量 FIFO |
| C | Embodied 模式管理 | 受管 pool/ring | 关键性+deadline |
| C-S | 关闭模式/降级 | 同 C | 同 C |
| C-M | 同 C | 原生共享，无关键性配额 | 同 C |
| C-A | 同 C | 同 C | 改 FIFO |

#### 分工

- hmb：调度、模式切换、恢复和 manager 开销实验。
- lcr：复制字节、吞吐、AoI、内存压力、配额和生命周期实验。
- xmj：AI queue wait/service/turnaround、超时取消、统计脚本和图表。

#### 运行规范

- [ ] 先跑每组 3 次试验，检查单位、CSV 完整性和超时。
- [ ] 固定参数后，每个核心配置至少 10 次独立运行；时间允许优先扩展为 30 次。
- [ ] 每次调度长测约 10,000 个控制周期，短 smoke 与长测分开。
- [ ] 保存 base/candidate SHA、容器 digest、QEMU 参数、seed 和原始样本。
- [ ] 报告 P50/P95/P99/最大观测值、违约、吞吐、AoI 和低关键服务损失。
- [ ] 12 月 14 日后不修改实验参数或删除不利样本。

#### G4 验收

- [ ] 每个结论能追溯到原始 CSV、运行参数和 commit。
- [ ] B 强基线与 C 使用相同预算、内存额度、队列容量和 worker 数。
- [ ] 若某项没有显著收益，如实写成机制边界，不制造提升百分比。

### P5：比赛材料与提交（12 月 15 日-12 月 20 日）

#### hmb

- [ ] 完成总体架构、调度实现、内核贡献和答辩技术主线。
- [ ] 输出 `git diff --stat`、修改文件清单和上游/自主代码边界。
- [ ] 负责最终源码标签与发布包。

#### lcr

- [ ] 完成内存机制、数据通路、正确性和性能实验章节。
- [ ] 核对所有图表的单位、样本数和原始数据路径。
- [ ] 准备共享缓冲与过载场景的现场讲解。

#### xmj

- [ ] 完成 AI job、Semantic 接入、实验方法、风险限制和复现章节。
- [ ] 制作 12-15 页 PPT、8-10 分钟视频和 3 分钟备用视频。
- [ ] 核对许可证、NOTICE、引用、视频权限和比赛平台字段。

#### 最终时间点

- **12 月 15 日：** 技术报告、README、PPT 初稿齐全。
- **12 月 16 日：** 第一次模拟答辩，完成主视频录制。
- **12 月 17 日：** 干净环境按 README 完整构建和演示。
- **12 月 18 日：** `v1.0-submission` 标签、压缩包和 SHA-256 冻结。
- **12 月 19 日：** 正式上传，下载回验并保存平台回执。
- **12 月 20 日：** 只处理平台异常，不再新增功能或重跑整套实验。

## 7. 逐日任务表

| 日期 | hmb | lcr | xmj | 当日验收 |
| --- | --- | --- | --- | --- |
| 11/15 | 固定 TGOSKits SHA/tag | 建环境并拉取依赖 | 建看板和 PR 模板 | 三分支同一基线 |
| 11/16 | StarryOS build/qemu | 冷缓存复现 | system 测试列表 | 两人成功启动 |
| 11/17 | 保存基线产物 | MM/mmap 基线测试 | Semantic 探针 | G0 通过 |
| 11/18 | embodied 骨架 | 四类负载骨架 | accel/e2e 测试骨架 | feature off 不变 |
| 11/19 | ABI/错误码 | 绝对时间与 CSV | trace/schema | 接口评审 |
| 11/20 | manager/owner 设计 | buffer 基线 | 实验脚本 | 失败测试可运行 |
| 11/21 | UAPI 冻结 PR | Fair 基线 | CSV 有效性检查 | G1 通过 |
| 11/22 | profile 校验 | object/handle | job 状态机 | 单元测试红→绿 |
| 11/23 | admission | mapping/in-flight ref | queue 排序 | 边界测试通过 |
| 11/24 | scheduler adapter | pool/配额 | software backend | 三模块可编译 |
| 11/25 | accounting | SPSC ring | submit/wait | 正常路径通过 |
| 11/26 | LO/HI | 满空/回绕 | cancel/timeout | 状态机测试通过 |
| 11/27 | RECOVERING | 异常退出回收 | 迟到完成/epoch | 故障测试通过 |
| 11/28 | 线程退出清理 | memfd/mmap 接入 | CPU worker | 无明显泄漏 |
| 11/29 | sched QEMU | buffer QEMU | accel QEMU | 三专项首次通过 |
| 11/30 | 调度修复 | CRC/sequence | 队列修复 | 压力测试通过 |
| 12/01 | 调度文档 | copy/shared 对照 | accel 文档 | 独立复现 |
| 12/02 | 公共接口复核 | buffer 冻结 | accel 冻结 | G2 通过 |
| 12/03 | 模式联动 | buffer lease 联动 | 故障注入 | e2e 编译 |
| 12/04 | manager 集成 | controller 数据流 | replay | e2e 正常路径 |
| 12/05 | 过载降级 | 慢消费者联动 | 后端停顿 | 离线闭环 |
| 12/06 | 授权映射 | Edge Agent 网络 | host bridge | TCP 连通 |
| 12/07 | ioctl 联调 | guest 任务协调 | Pilot/Skill 适配 | 在线任务闭环 |
| 12/08 | 过载场景 | 断网保持 | Semantic 降级决策 | 场景模式冻结 |
| 12/09 | 回归/10k 循环 | 回归/冷启动 | 回归/结果审计 | 无新增 panic |
| 12/10 | 打冻结标签 | 独立复现 | 独立复现 | G3 通过 |
| 12/11 | 调度试验 3 轮 | 内存试验 3 轮 | accel 试验 3 轮 | 参数锁定 |
| 12/12 | 正式调度实验 | 正式内存实验 | 正式 accel 实验 | 样本数正确 |
| 12/13 | 消融 C-S | 消融 C-M | 消融 C-A | 消融完成 |
| 12/14 | 调度解释 | 内存解释 | 汇总/图表审计 | G4 数据冻结 |
| 12/15 | 报告/README | 内存章节 | PPT/视频脚本 | 材料初稿 |
| 12/16 | 模拟答辩 | 数据复核 | 录制视频 | 主视频完成 |
| 12/17 | 干净构建 | 独立演示 | 材料校验 | 候选包通过 |
| 12/18 | 发布标签/压缩包 | SHA/清单复核 | 链接/权限复核 | 提交包冻结 |
| 12/19 | 正式上传 | 下载回验 | 保存回执 | 提交成功 |
| 12/20 | 平台异常处理 | 备用支持 | 备用支持 | 截止确认 |

## 8. PR 级任务与验收清单

### hmb PR 序列

1. `build: freeze StarryOS baseline`
2. `feat: add embodied feature and UAPI v1`
3. `feat(sched): add profiles and per-cpu admission`
4. `feat(sched): integrate runtime accounting`
5. `feat(sched): add LO-HI recovery state machine`
6. `fix: clean embodied resources on task exit`
7. `feat: integrate sched buffer and accel policies`
8. `test: add full embodied regression matrix`

### lcr PR 序列

1. `test: add embodied guest workload baseline`
2. `feat(buffer): add owned buffer object lifecycle`
3. `feat(buffer): add quota managed pool`
4. `feat(buffer): add SPSC shared ring`
5. `feat(runtime): add sensor perception controller pipeline`
6. `test: add buffer pressure and lifetime tests`
7. `feat(runtime): add Edge Agent guest transport`

### xmj PR 序列

1. `test: add accel and e2e test skeletons`
2. `feat(accel): add job lifecycle and bounded queue`
3. `feat(accel): add deterministic software backend`
4. `fix(accel): handle cancel completion and late events`
5. `feat(semantic): add host bridge and trace replay`
6. `bench: add experiment scripts and analysis`
7. `docs: add submission materials and contribution map`

## 9. 阶段门禁与降级规则

| 门禁 | 日期 | 必须证据 | 未通过时立即降级 |
| --- | --- | --- | --- |
| G0 | 11/17 | 固定 SHA、工具版本、启动成功、基线测试 | 不改内核，集中修环境 |
| G1 | 11/21 | UAPI/权限/布局测试，Fair 基线 | 暂停并行编码，先冻结契约 |
| G2 | 12/02 | sched/buffer/accel 三专项通过 | 删除非必要高级功能，保留最小闭环 |
| G3 | 12/10 | e2e、回归、10k 循环、冷启动复现 | Semantic 改固定 trace，停止新功能 |
| G4 | 12/14 | A/B/C+消融、原始数据和图表 | 缩减次要场景，不降低核心对照质量 |
| G5 | 12/18 | 源码/报告/PPT/视频/清单齐全 | 只修提交阻断，不再改内核机制 |

绝对优先级：

1. P0 调度机制完整且可解释。
2. P1 缓冲机制正确且有生命周期证据。
3. P2 AI job 使用软件后端形成完整状态机。
4. Semantic 在线联调。
5. MuJoCo、K230、第二架构等增强项。

任何低优先级工作不得拖延更高优先级门禁。

## 10. 测试与实验命令

基线：

```bash
cargo xtask starry config ls
cargo xtask starry defconfig qemu-riscv64
cargo xtask starry rootfs --arch riscv64
cargo xtask starry build
cargo xtask starry qemu
```

专项测试：

```bash
cargo xtask starry test qemu --arch riscv64 --list
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-sched
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-buffer
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-accel
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-e2e
```

正式实验需要在 `results/raw/` 的 CSV 中写入：

- 组别、Git SHA、QEMU vCPU/RAM、seed 和关键负载参数。
- 每个样本的指标及 `success/timeout/invalid` 状态。
- 不再为每次运行另建目录或单独保存一份控制台日志；遇到关键崩溃时才附加保存对应串口输出。

## 11. 最终交付清单

### 源码与工程

- [ ] 固定 upstream SHA、base tag、三人分支和最终 tag。
- [ ] 三项 manager、feature 开关和稳定 UAPI v1。
- [ ] guest runtime、Edge Agent、host bridge 和固定 replay trace。
- [ ] 四组 QEMU 测试以及 feature-off 回归。
- [ ] 构建、运行、测试、实验和出图脚本。

### 实验与证据

- [ ] A/B/C 与 C-S/C-M/C-A 消融。
- [ ] 调度响应/违约/恢复、Buffer AoI/吞吐/生命周期、AI queue/超时/取消指标。
- [ ] `results/raw/` 原始 CSV、`summary.csv`、最终图表和 `report.md`。
- [ ] 所有失败运行和非预设排除记录。

### 文档与比赛材料

- [ ] README：15 分钟内完成构建、测试和演示。
- [ ] 架构、UAPI、三个内核模块和 Semantic 接入文档。
- [ ] 实验方法、结果、代价、局限和复现说明。
- [ ] 上游许可证、NOTICE、固定 SHA、贡献地图和成员分工。
- [ ] 技术报告、答辩 PPT、8-10 分钟视频和 3 分钟备用视频。
- [ ] 最终压缩包 SHA-256、平台回执和下载回验记录。

## 12. 答辩中的工作量表达

答辩不要说“我们把 Semantic 跑在 QEMU 上”，而要按下面的贡献链表达：

1. 上游已有 EDF/CBS、memfd 和基础设备能力，但缺少具身负载的跨资源策略。
2. hmb 在内核中新增任务画像、双预算准入、LO/HI/恢复和运行时可观测性。
3. lcr 新增受管共享缓冲、关键性配额、完整生命周期和数据新鲜度策略。
4. xmj 新增有界 AI job 队列、取消/超时状态机、确定性软件后端和故障恢复。
5. 三个模块通过统一 UAPI、owner/generation 和事件管理联动。
6. Semantic 只负责生成和编排任务，guest 中的感知、控制和资源竞争真实发生在 StarryOS 上。
7. A/B/C、三项消融和故障实验分别证明新增机制的收益、代价和适用边界。

这份实施计划的完成标准不是“代码量很多”，而是每一项内核修改都有明确上游差距、正确性测试、对照实验、原始证据和可复现命令。

