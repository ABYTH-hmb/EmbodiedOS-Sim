# 项目状态（进度快照）

更新时间：2026-11-23 22:20（Asia/Shanghai）
分支：`integration`（`bd28438` 合 hmb@59dbaa7 → `046f23f` 合 xmj@402a441 → 之后为 lcr 的内核与实验提交）

## 1. 分支与合并

| 分支 | 顶点 | 说明 |
|------|------|------|
| `main` | `d9717f5` | 停在文档提交（xmj 最早两笔），无集成分支 |
| `hmb` | `59dbaa7` | 内核控制面（23 提交，11/15–11/18） |
| `xmj` | `402a441` | 平台 vendoring + 实验工具链（9 提交，11/18–11/21） |
| `lcr` | `ae94525` | guest 运行时 + A/B 基线 + 平台桥（P0 阶段） |
| `integration` | 见 `git log` | hmb、xmj 已合并；冲突处置见提交正文 |

合并后 `FEATURES=starry-kernel/embodied` 全量编译通过（`-D warnings`），用例：`qemu/system/embodied-contract` PASS 467s、`qemu/system/embodied-runtime` PASS 637s、`embodied-ab-1cpu` PASS 655s。

## 2. 三项创新点的真实支撑

| 创新 | 已实现 | 缺口 | 归属 |
|------|--------|------|------|
| 混合关键性调度（sched） | 画像校验、准入（U_cap 700‰）、LO/HI/RECOVERING 状态机、消融开关、REGISTER 权限（HC 需 euid 0） | **未接入上游 EDF/CBS**（红线：不改 `ax-task`），任务仍由 Fair/Deadline 类调度；`ThreadHandle::runtime()` 口径已由 lcr 接通 | hmb（策略机）+ lcr（记账口径） |
| 零拷贝实时缓冲（buffer） | 配额（四类 + 全局）、`id + generation` 句柄、**内核分配共享页 + `DeviceOps::mmap` 数据面**、映射期间不回收（`Arc` 引用计数）、退出回收、EDQUOT | 未接 DMA/异构设备；SPSC 环仍在 guest 侧 | lcr |
| AI 异构资源（accel） | 作业状态机（NEW/QUEUED/RUNNING/COMPLETED/EXPIRED/CANCELED）、绝对 deadline 排序、抢占=取消、软件模拟后端 | 无真实推理后端、无虚拟加速器硬件 | hmb（xmj 未接手） |

## 3. 三人分工与实际偏移

- **hmb**：内核控制面（sched/buffer 台账/accel 软件后端）+ G0/G1 证据 + 三阶段计划（`PLAN.md`）。未接 EDF/CBS。
- **lcr**：guest 运行时可测负载（controller/runner/sensor/perception/background）、CSV v1、原生调度 A/B、受管负载绑定、**K1 记账口径 / K2 缓冲数据面 / K3 退出身份修复 / K4 上游 Deadline 缺陷发现**、四组对照用例。原计划中的「Bridge」已由 xmj 实现，lcr 未重做。
- **xmj**：Semantic 平台 vendoring 与自动部署、`tools/bridge/`（PROTOCOL v1、18463/18467）、`tools/analyze/`、`scripts/run-exp.sh`（A/B/C/C-S 预设）、基线记录。**`source/` 下零改动**，无内核贡献。

## 4. 关键路径

1. ~~合并三支~~（已完成）。
2. **C/CS 组真数据**：`embodied-ab-1cpu` 在单 CPU 入口跑 A/B/C/CS × nominal(1 ms)/overload(2 ms) × N 轮，产物 `build/exp/ab-lcr-20261123/raw/run-<G>-<NN>.csv`，用 `tools/analyze/split_ab.py` + `tools/analyze/analyze.py --deadline-ns 10000000` 汇总。进行中。
3. **控制闭环**（历史第 72 轮提问）：把 `wl-controller` 的固定负载换成「读关节反馈 → 算控制量 → 写执行器」，10 ms 周期；依赖 bridge（已有）与 MuJoCo runtime（xmj 已 vendor）。
4. **报告与答辩材料**：`docs/lcr-kernel-contributions-20261123.md` 已写；还需汇总附录（CSV、脚本、证据路径）。

## 5. 环境与操作约定

- WSL：`Ubuntu-20.04-D`，用户 `oslab`，仓库 `/home/oslab/core_race/EmbodiedOS-Sim`；`source build/wsl-env.sh` 后 `riscv64-linux-musl-gcc`/QEMU 8.2.2/e2fsprogs 可用；`CARGO_BUILD_JOBS=2`（7 GB 内存）。
- **镜像 registry 必须走本机**：`raw.githubusercontent.com` 经常 reset，`source/tgoskits/tmp/axbuild/.image.toml` 已改为 `http://127.0.0.1:18086/default.toml`，服务为 `python3 -m http.server 18086 --directory ~/.local/share/tgoskits-registry`（环境侧改动，不入库）。
- QEMU 版本：`scripts/run-tests.sh` 把 `/usr/bin` 前置，系统 QEMU 4.2.1 不支持 `max_ioqpairs`；已把 `~/.local/opt/qemu-8.2.2/bin/{qemu-system-riscv64,qemu-img}` 软链到 `~/local/bin`。
- 单次用例耗时：内核全量重编 ≈360 s + rootfs 25 s + QEMU 41 s ≈ 7–8 min/boot；用例体内预算 120 s（`DEFAULT_CASE_TIMEOUT_SECONDS`）。
- 4 vCPU 入口下 `SCHED_DEADLINE` 会被拒（`EBUSY`，上游要求 affinity 覆盖全部在线 CPU），B/C/CS 只能在 `max_cpu_num=1` 的入口跑。

## 5.1 2026-11-26 第二次合并（hmb@5b58c17）后的状态

- 合并提交 `0c4cf6f`：收进 hmb 的「注册即生效」(`embodied/sched/apply.rs`)、`registry` 保存/还原原策略、
  `syscall/task/schedule.rs` 禁止受管线程自改调度、以及上游 `deadline/registration.rs` 的两处 CBS 修复
  （正是我们 K4 撞到的 `0x444c_1108` panic 根因）。我们 K1/K2/K3/P1 与全部 lcr 文档/证据/契约用例均保留。
- 合并后回归（`tests-20261126T114824Z`、`T115627Z`、`T120345Z`）：
  `embodied-runtime` PASS 483 s、`embodied-contract` PASS 438 s、
  **`embodied-sched` FAIL 461 s（5 条"过载检测"断言）**。
- 失败根因不是代码写错：`REGISTER` 现在真的把线程切到 EDF/CBS（超预算会被限流），
  而 K1 又把 `JOB_END` 的执行量改成 CPU 时间差（被限流时 CPU 时间≈预算），
  两者叠加导致 `over = elapsed > runtime_hi` 永不成立 → LO/HI 模式机没有触发信号。
  详见 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`（含三个可选方案）。
- 未隐藏该失败：日志 `evidence/lcr-merge-sched-conflict-20261126.log`，按队内红线如实记录。

## 6. 已知上游问题（不在我们的改动范围，建议上报）

`ax-task` 的 Deadline replenish 在调度出路径上先刷新定时器、后清 `on_cpu`：当某 Deadline 线程在周期内耗尽 `runtime` 预算并随即阻塞（`nanosleep`/`ppoll`）或被 tick 抢占时，触发 `fatal_invariant 0x444c_1108`（`deadline/registration.rs:262`）内核 panic。复现见 `docs/lcr-kernel-contributions-20261123.md` K4。我们不改上游，改用「预算留余量 + 屏障不做抖动轮询」规避。

## 7. 证据索引

- `evidence/lcr-k2-buffer-20261123.log`：K1 计数器 + K2 数据面/生命周期/代际/配额/退出回收断言。
- `build/logs/tests-20261123T122757Z/`：`embodied-runtime` PASS（K2 用例）。
- `build/logs/tests-20261123T135030Z/`：`embodied-ab-1cpu` PASS（四组各 2 轮）。
- `build/exp/ab-lcr-20261123/`：四组 raw CSV + meta + status（多 boot 累积）。
- `docs/lcr-kernel-contributions-20261123.md`：K1–K4 实现与证据。

## 5.2 2026-11-29 P3（计划 12/6–12/12）执行与冻结

- **结论**：计划 P3 的七项任务全部有了结论——12/6、12/7、12/9、12/10、12/11、12/12 完成；12/8（与 xmj 真实 bridge 对接）**只完成语义自测**（内置模拟器 + `--script bridge` 预留开关），未接 `tools/bridge/serve_control.py`，原因与代价见报告 §10。
- **内核改动：零**。`git diff --stat -- source/tgoskits/os/StarryOS/kernel` 为空。12/6 的跨进程/映射失败/竞态/消融全部用 P2 已落地的「CLOSING + 租约 + Arc 引用计数」验证，不新增机制；不采用「在 `mm/aspace/*` 加通用 VMA 保留接口」的重方案（理由与边界：报告 §6.3；代价：应用自己 mmap 导入对象不被内核计数）。
- **本批代码**：`edge-agent/wl-agent.c`（新增，约 700 行 C）、`libembodied` 三条 AI 作业 ABI（命令号 32/33/34 + 两个 40 字节结构体）、`embodied-buffer` 用例 +478 行（跨进程/映射失败/竞态/消融）、`embodied-runtime` 用例 +138 行（HI 下 AI 作业门控与状态机）、新用例 `embodied-agent`；6 文件 +719 行，另两个新路径。
- **跑测记录（全部 QEMU，单核/四核入口按既有用法）**：
  - `qemu/system/embodied-buffer` PASS 463 s（`tests-20261129T152102Z`）：`BUF_XPROC_*` 10 行、`BUF_MAPFAIL_*` 4 行、`BUF_RACE_DESTROY exactly_once=1 enoent=1`、`BUF_RACE_STORM_PASSED rounds=50 procs=4`、`CM_ABLATION_*` 5 行、`BUF_SUITE_PASSED`。
  - `qemu/system/embodied-runtime` PASS 495 s（`tests-20261129T154423Z`）：`HI_GATE_ACC_*` 8 行（RUNNING/QUEUED/CANCELED/终态拒重复取消/请求位）、`HI_GATE_*`、三条 `MODE_OBSERVED`。
  - `qemu/system/embodied-agent` PASS 446 s（`tests-20261129T153639Z`）：13 帧全绿，含去重、范围拒绝、白名单拒绝、TTL 过期、hold、finish、断线重连保留状态、cancel。
  - `qemu/system/embodied-contract` PASS 536 s（`tests-20261129T155305Z`）：P0 契约面回归，未放宽断言。
  - 中间一次 `embodied-runtime` FAIL 474 s（`tests-20261129T152845Z`）是我自己的断言假设错（1 ms 作业查询时已完成，取消终态被拒 `EINVAL`），改成确定性状态机序列后通过；失败日志原样保留。
- **冻结口径（12/12）**：主机制不再新增；只允许修缺陷、补断言、补数据。缓冲 G2b = `qemu/system/embodied-buffer` 全套断言；G4 离线片段 = `build/exp/ab5-20261129/` 五组 × 两档 × 5 run（50 样本 / 4,922 作业）。
- **证据索引**：`evidence/lcr-p3-plan-20261129.log`（95 行）、`docs/lcr-p3-plan-execution-20261129.md`（本批报告，410 行）。
- **仍未做（属 P4/冲刺）**：与 xmj 真实 bridge 的端到端联调（G4 在线）、控制闭环（读关节反馈→算控制量→写执行器）、跨架构与 4 核下的 Deadline 验证（上游限制）、AB 每组 ≥10 boot 的最终数据。

### 5.3 2026-11-30 三项收尾：10-run 数据 / 真实 bridge / 控制闭环

| 项 | 内容 | 结果 | 日志 |
|---|---|---|---|
| 1 | 五组 × 两档 × **10 次独立 run**（单 CPU 入口跑两次 boot 拼接） | 两次 boot PASS；数据见 `build/exp/ab10-20261130/` | `tests-20261129T163145Z`、`tests-20261129T164106Z` |
| 2 | 用 xmj 的 `tools/bridge/verify.py` 做**协议级联调**（驱动仓库自带 `embodied-edge-agent`） | `BRIDGE_PASSED mode=protocol_only`，4 连接 / 16 交互 | `build/bridge-test/protocol/` |
| 3 | 新用例 `embodied-loop`（1 kHz plant + 10 ms PD + 4 竞争者，fair vs managed） | PASS：基准 4/300 违约、受管 0/300；唤醒 p99 8.93→1.82 ms | `tests-20261129T173953Z` |

- 10-run 关键结论：A→B nominal p50 3.823→1.452 ms（−62.0%）、overload p99 11.905→3.028 ms（−74.6%）且违约率 6.00%→0.20%（这部分归因上游 EDF/CBS）；B→C 代价 p50 +57.8 µs、overload p95 +153.9 µs；CS/CM 与 C 只差微秒级。
- 已知噪声：受管组 nominal 的 10–31 ms 长尾是「上 run 残留 HI + 单核 TCG」造成的孤立 job；`C nominal` 违约率 2.00% 高于 `B` 0.60%，属同一噪声，报告中如实标注。
- 闭环关键结论：`release_lag` p99 8.929→1.821 ms（−79.6%）、max 30.968→2.901 ms（−90.6%），违约 4→0；`lat p99` 与 `settled RMS` 不能作为机制判据（plant 自身 CFS 抖动 37 ms 主导），报告中明确写了这一点与失败那次断言的修正过程。
- 三项均**未改内核**：前两项复用已有机制，第三项验证的是 P1–P3 落地的受管调度。
- 证据：`evidence/lcr-ab10-20261130.log`、`evidence/lcr-ab10-summary-20261130.md`、`evidence/lcr-ab10-analyze-20261130.csv`、`evidence/lcr-p4-bridge-protocol-20261130.log`、`evidence/lcr-p4-loop-20261130.log`；报告 `docs/lcr-p3-plan-execution-20261129.md` §15。
- 仍未做：G4 在线端到端（需 Semantic/MuJoCo 平台在线）；把 plant 也放进受管类别后重测 `lat p99`；每个 run 独立启动内核以彻底排除模式残留。
