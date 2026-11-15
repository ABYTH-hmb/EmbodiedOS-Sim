# 内核改动工作流

本文回答一个问题：**"在 StarryOS 上改内核、再接入 Semantic-Framework"具体落在哪些文件、按什么顺序改、怎么验证。**

## 1. 三层分工

| 层 | 位置 | 谁提供的 | 我们是否修改 |
|---|---|---|---|
| 控制平面 | 宿主机 Linux 上的 Semantic-Framework（Go + Eino） | 上游开源项目 | **不改**，原样跑，只加一个适配器 |
| 协议桥 | 宿主机 `integration/semantic/bridge/` | 我们写（薄） | 新增，约 200 行 |
| 执行平面 | QEMU 内 StarryOS 内核 + 用户态 | TGOSKits 上游 | **改内核**，新增 `embodied` 子系统 |

关键判断：Semantic-Framework 是"产生任务、下发任务、收结果"的控制面，它不提供内核。所以不存在"把语义框架换成 Rust 内核"这种事——要做的是**让内核能接收并保证它下发的任务**。这就是为什么内核改动全部集中在 StarryOS 内部，而 Semantic 只出现在集成层。

## 2. 内核改动的落点

全部在 `source/tgoskits/os/StarryOS/kernel/src/` 下。

### 新增（自主代码）

```
embodied/
├── mod.rs           子系统入口，对外暴露 register / tick / snapshot
├── profile.rs       任务画像 + 参数校验（整数纳秒，无浮点）
├── admission.rs     准入控制（定点交叉乘法判断 sum(budget/period) <= 1）
├── mode.rs          LO/HI 模式状态机（纯逻辑，先不接调度器）
├── manager.rs       任务登记、运行时间累计、策略协调
├── stats.rs         统计快照
├── buffer.rs        固定槽环形缓冲（Free→Writing→Ready→Reading→Free）
└── accelerator.rs   虚拟加速器任务状态机 + 确定性后端
pseudofs/dev/embodied.rs   /dev/embodied 控制面（ioctl 入口）
```

### 修改（钩子，尽量少）

| 文件 | 改动性质 | 目的 |
|---|---|---|
| `root.rs` | 一行注册 | 把 `embodied` 模块挂进内核 |
| `pseudofs/dev/mod.rs` | 一行注册 | 暴露 `/dev/embodied` |
| `task/thread.rs` | 加字段 | 线程持有 `EmbodiedTaskProfile` 引用 |
| `task/scheduler_task.rs` | 桥接调用 | 把运行时间增量喂给 `manager::account_runtime` |

**边界**：不重写 `components/ax-task` 的运行队列，不改调度策略本体。上游已经实现了 EDF、CBS 和 SCHED_DEADLINE 带宽准入，我们的创新在它之上做混合关键性管理层；重写核心队列既超期也说不清贡献。

> 上表的"一行注册""加字段"是目标形态。真正动手前（Task 3 Step 1）先在冻结提交上确认这几个文件的实际函数签名，签名对不上就改映射，不改方案。

## 3. 开发循环

```bash
cd ~/rust/EmbodiedOS-Sim/source/tgoskits

# 构建（首次约 15-25 分钟）
cargo xtask starry rootfs --arch riscv64

# 启动（串口输出重定向到文件，便于后续解析）
cargo xtask starry qemu --arch riscv64 2>&1 | tee ~/run.log
```

改内核的典型循环：改 `embodied/*.rs` → `cargo xtask starry build --arch riscv64` → 启动 → 看串口日志 → `git commit`。用户态测试程序和配置放仓库根的 `test-suit/`、`workloads/`，不放上游树里，避免和上游目录混淆。

## 4. 与上游的关系

- 冻结基线：`source/UPSTREAM_COMMIT.txt`（当前 `dev@3686ff71`）。
- 随时生成"我们相对上游改了什么"：

```bash
bash scripts/diff-upstream.sh -o docs/licenses/contribution-diffstat.txt
```

输出新增文件、修改文件、diffstat，直接用于比赛材料的贡献地图。

- 上游升级：`bash scripts/sync-upstream.sh <sha>`，整树替换后人工提交。升级会覆盖本地改动，脚本有未提交改动时会拒绝执行。

## 5. 不做的事

- 不把 Semantic-Framework 搬进 guest，也不改它的代码；
- 不做真实硬件、K230/KPU、GPU 适配；
- 不宣称 QEMU 数据代表真实硬件的绝对延迟。
