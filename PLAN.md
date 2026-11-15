# EmbodiedOS 区域赛冲刺实施计划（三人分工版）

> 版本：2026-11-15 v1 · 截止：**2026-12-20（区域赛提交）**，可用时间 **35 天**
> 依据：《EmbodiedOS_操作系统内核赛道完整实施方案(1).md》（16 周版）压缩而来
> 仓库：`ABYTH-hmb/EmbodiedOS-Sim`（main + hmb/lcr/xmj 三条个人分支，上游 TGOSKits dev@3686ff71 已 vendor 入库并冻结 SHA）
> 开发机：VMware 虚拟机 101（abyth@192.168.138.128，Ubuntu 22.04，Rust 1.99 + nightly-2026-09-04 + QEMU 8.2.2）

---

## 0. 一个必须先说清楚的判断

原方案是 16 周串行路线（调度 4 周 → 缓冲 3 周 → AI 4 周 → 联调 4 周）。**35 天内串行不可能做完**，必须改为：

1. **三项创新并行开发**：三个子系统目录天然隔离（`embodied/sched/`、`embodied/buffer/`、`embodied/accel/`），每人认领一个，共享文件（`mod.rs`/`abi.rs`/`manager.rs`）由 hmb 统一持有；
2. **范围收缩**：Semantic 联调从"在线闭环"降级为"**离线 trace 回放**"（方案 §11.2 步骤 A，必做项）；MuJoCo/K230 增强项直接砍掉；多消费者 ring、动态预算扩展、K230 ABI 联调全部不做；
3. **每个创新只做到 v1 最低可验收**（方案 §13 门禁的及格线），不追求扩展特性；
4. **实验和报告从第一周就开始攒**，最后两周只做冻结、复现和写材料，不动代码。

**当前最大阻塞**：内核已编译通过（10m36s），但 QEMU 启动失败——自编译 QEMU 缺 user 网络后端。**第一件事**：`sudo apt install -y qemu-system-misc`，装完重跑 `scripts/run-baseline.sh`。这个不解开，后面全部实验都跑不了。

---

## 1. 里程碑倒排（G0–G5 压缩版）

| 阶段 | 日期 | 门禁 | 验收物（可检查证据） |
|---|---|---|---|
| **P0 基座** | 11/15–11/21 | G0：底座可复现 | QEMU 启动串口日志、`--list` 测试清单、四类用户负载（A/Fair + B/原生Deadline）可运行、相同种子可回放 |
| **P1 调度核心** | 11/22–11/28 | G1a：注册准入闭环 | `EMB_IOC_REGISTER/UNREGISTER` 全链路；参数校验/越权/超额/并发注册测试通过；`embodied-sched` 用例可跑 |
| **P2 调度收尾 + 缓冲核心** | 11/29–12/5 | G1b+G2a：LO/HI 与配额生效 | 过载触发 HI、检测时延有日志；buffer 导入/seal/配额/预填充测试通过；`embodied-buffer` 用例可跑 |
| **P3 缓冲收尾 + AI 管理 + 联动** | 12/6–12/12 | G2b+G3：三模块联动 + G4 及格线：Semantic 在线闭环 | accel 排序/满队列/取消/唯一终态测试通过；`embodied-e2e` 过载→HI→降级→恢复闭环；三项消融（C-S/C-M/C-A）可运行；**Semantic-Framework 最小部署上线**：Studio/Agent → Pilot → bridge → guest Edge Agent 任务与反馈连通（MuJoCo 增强仍不做，guest 收到的观测来自离线 trace） |
| **P4 冻结与交付** | 12/13–12/19 | G5：交付齐备 | A/B/C 对照实验数据（每配置 ≥10 run）、报告、三条演示 trace、干净环境复现说明；**12/20 提交** |

缓冲余量：P3 结束时如果 e2e 联动没闭环，**砍 accel 的故障注入细节**（保留定时后端最小状态机），保 e2e——演示链路比单模块完整性分值高。

---

## 2. 三人分工

### 2.1 角色总表

| 成员 | 分支 | 角色 | 负责创新 | 同时承担 |
|---|---|---|---|---|
| **hmb** | `hmb` | 队长 / 内核集成 | 创新一：混合关键性调度（P0，最高优先级） | 共享模块（abi/manager/stats/mod）、`/dev/embodied` 设备、root.rs 注册、main 合并、进度把关、**bridge 协议契约定义（P3）** |
| **lcr** | `lcr` | 内核开发 | 创新二：共享内存与实时缓冲区（P1） | guest 用户态负载程序（sensor/perception/controller/背景负载）、**guest 侧 Edge Agent（P3）**、memfd/mlock 相关内核对接 |
| **xmj** | `xmj` | 内核开发 / 实验工程 | 创新三：AI job 与异构资源管理（P2） | 实验自动化脚本、数据采集与分析（analyze 工具）、图表、**报告与提交材料主笔**、**Semantic-Framework host 侧部署与接入（P3）** |

> 分工理由：调度是 P0 且文件最多（sched/ 4 个文件 + task/ 对接），给队长兼集成者；buffer 和 accel 文件独立、接口面窄，适合并行；报告必须有人从第一天就跟着实验攒数据，不能最后三天赶——给负责实验自动化的 xmj 最合适。

### 2.2 文件所有权矩阵（防止同一文件两人改）

所有内核路径相对 `source/tgoskits/os/StarryOS/kernel/src/`。**别人名下的文件只能读不能改**；要改走 PR/合并请求，由文件 owner 合并。

| 文件/目录 | Owner | 说明 |
|---|---|---|
| `embodied/mod.rs`、`abi.rs`、`manager.rs`、`stats.rs` | **hmb** | 三个子系统共用的骨架，先于 P1 建好 |
| `embodied/sched/*`（profile/admission/mode/accounting） | **hmb** | 创新一全部逻辑 |
| `embodied/buffer/*`（object/pool/policy/stats） | **lcr** | 创新二全部逻辑 |
| `embodied/accel/*`（job/queue/backend/software） | **xmj** | 创新三全部逻辑（`kpu.rs` 本轮不做） |
| `pseudofs/dev/embodied.rs` | **hmb** 建骨架 | ioctl 命令分发：sched 类命令 hmb 实现，buf 类 lcr，accel 类 xmj——各自在自己文件区实现 handler，分发表只在 P3 联动时由 hmb 统一改 |
| `root.rs`、`Cargo.toml`（feature `embodied`） | **hmb** | 一次性改动，11/22 前完成，之后冻结 |
| `task/thread.rs`、`task/scheduler_task.rs`、`task/ops.rs` | **hmb** | 线程关联与退出回收；lcr/xmj 需要 hook 时提需求 |
| `syscall/task/schedule.rs` | **hmb** | 策略旁路防护 |
| `pseudofs/dev/mod.rs` | **hmb** | 设备注册一行 |
| `apps/starry/embodied-runtime/` | **lcr** | guest 用户态负载 + Edge Agent + telemetry |
| `test-suit/.../qemu/system/embodied-sched/` | hmb | 各自测试子目录归各自 owner |
| `test-suit/.../qemu/system/embodied-buffer/` | lcr | |
| `test-suit/.../qemu/system/embodied-accel/` | xmj | |
| `test-suit/.../qemu/system/embodied-e2e/` | **hmb** | P3 联动用例 |
| `tools/`（仓库根：bridge/replay/analyze） | **xmj** | host 侧全部工具；replay trace 格式由 hmb 定契约 |
| `scripts/` | **hmb** | 环境脚本 |

`components/ax-task/` **任何人都不改**（方案红线：不重写 EDF/CBS，只在其上做管理层）。条件修改项（`mm/aspace/`、`syscall/mm/mmap.rs`）只有在各自机制确实需要窄接口时，向 hmb 提方案、写好不变量注释后由 hmb 执行。

### 2.3 每人每周任务清单

#### hmb（调度 + 集成）

| 周 | 任务 | 产出验收 |
|---|---|---|
| P0 11/15–21 | 装 qemu-system-misc 解决启动阻塞；跑通基线启动与 `--list` 测试；建 `embodied/` 骨架（mod/abi/manager/stats 空实现 + feature 开关）；写出调度类负载的 A/B 两组基线数据采集 | 串口日志、测试清单、feature 开关下基线回归无新增失败 |
| P1 11/22–28 | `TaskProfile` 校验 + `EMB_IOC_REGISTER` 准入事务（预占→底层 Deadline 准入→注册提交→失败回滚）+ 权限（只允许当前线程 + 管理员类别）+ `task/` 三个文件对接（注册句柄、退出注销） | embodied-sched 的参数校验/越权/超额/并发注册用例全过 |
| P2 11/29–12/5 | LO/HI 状态机 + 执行量计账差值（`ThreadHandle::runtime()`）+ 恢复（K=100 窗口、分级提档）+ 检测/切换/恢复时延记录 | 过载注入触发 HI 有日志；时延数据可导出 |
| P3 12/6–12/12 | 与 lcr/xmj 的 manager 联动（过载→AI 降释放率→buffer 拒绝新分配）；`embodied-e2e` 用例；策略旁路防护回归 | e2e 闭环跑通；消融开关（C-S）生效 |
| P4 12/13–19 | 冻结代码；A/B/C 调度实验跑数（与 lcr/xmj 数据合并）；验收报告的调度章节；干净环境复现清单 | 实验数据 + 报告调度章节 + 复现通过 |

#### lcr（缓冲 + 负载）

| 周 | 任务 | 产出验收 |
|---|---|---|
| P0 11/15–21 | 在基线 guest 里跑通四类负载骨架（C11 静态程序）：周期测量骨架（方案 §10.2 已给代码）、memfd ring 最小 SPSC、背景负载；校准 `control_work()` 实测 CPU 消耗 | 负载二进制进 rootfs；CSV 输出格式冻结（`release_ns,start_ns,finish_ns` + 扩展列） |
| P1 11/22–28 | 配合 hmb：负载接注册 ioctl（含权限拒绝路径）；跑 A/Fair 与 B/原生 Deadline 基线，采集第一组数据 | 两条基线的原始 CSV 入库 |
| P2 11/29–12/5 | buffer 核心：对象导入（memfd/seal/长度校验）+ 分类配额（checked_add）+ 预分配池/预填充 + SPSC ring 的内核侧租约 | embodied-buffer 的配额/回滚/生命周期用例全过 |
| P3 12/6–12/12 | 在途引用与退出回收（owner 退出→禁新引用→等 VMA/job 释放→退还配额）；故障退出/恶意输入用例；AoI/丢帧计数导出 | 无 UAF；压力实验数据可跑 |
| P4 12/13–19 | 冻结；缓冲 A/B/C 实验（复制 vs 原生共享 vs 受管，帧 4KiB–4MiB、N=4/8/16）；报告缓冲章节 | 实验数据 + 报告缓冲章节 |

#### xmj（AI 管理 + 实验/材料）

| 周 | 任务 | 产出验收 |
|---|---|---|
| P0 11/15–21 | 搭实验框架：`run-exp.sh`（固定参数跑 N 次独立 run、随机化组序、原始 CSV/日志按 run 编号保存）；analyze 工具雏形（分位数 P50/95/99、违约率、AoI 统计）；**同时读方案 §13/§14 起草报告骨架** | 一次基线 run 的 manifest + raw + summary 三件套齐全 |
| P1 11/22–28 | accel 骨架：`AcceleratorJob` 结构 + 状态机（NEW/QUEUED/RUNNING/COMPLETED/CANCELED/EXPIRED/FAILED，唯一终态）+ `AcceleratorBackend` trait + 定时后端 | 纯逻辑单测（host 可跑部分）通过；排序规则（受信关键性→类内 deadline→提交序号）测试通过 |
| P2 11/29–12/5 | 有界队列 + 满/超时/取消语义（QUEUED 可取消、RUNNING 仅排队取消、迟到完成用 generation 去重）+ 配额（owner + 全局） | embodied-accel 的 10.4 节用例清单覆盖 |
| P3 12/6–12/12 | CPU worker 后端（固定块间检查取消）；故障注入（延迟/永不/重复完成）；接 manager 联动（HI 拒绝低关键 job）；消融开关（C-A）；**部署 Semantic-Framework（Go 1.23+ tarball）+ 写 tools/bridge + 注册执行 Ability** | 唯一终态断言全过；阻塞时间可报告；**Studio 下发任务经 bridge 到 guest Edge Agent 并收到反馈** |
| P4 12/13–19 | **报告主笔**（动机/架构/实验/代价/限制全章）；演示 trace 三条剪辑（正常闭环/过载降级恢复/故障保持）；数据图表定稿；材料合规自查（对照方案 §16 清单） | 报告全文 + 三条 trace + 交付清单逐项打勾 |

---

## 3. 项目结构（当前仓库实际布局 + 各目录职责注释）

### 3.1 仓库顶层（已建成，无需再动）

```text
EmbodiedOS-Sim/
├── README.md                    # 项目简介、分支模型、常用命令
├── NOTES.md                     # 环境事实、踩坑记录（rustup镜像/musl gcc/QEMU slirp）、表述红线
├── .gitignore                   # build/ 与 target/ 不入库；!source/tgoskits/** 例外在末尾（红线，勿动）
├── scripts/
│   ├── sync-upstream.sh         # 从上游同步 dev 分支到 vendor 树（本地有未提交改动时拒绝执行）
│   ├── diff-upstream.sh         # 对比冻结 SHA 与本地树的逐文件差异 → 生成贡献地图
│   ├── build-baseline.sh        # 依赖预检 + cargo xtask starry rootfs --arch riscv64
│   ├── run-baseline.sh          # 启动 QEMU 采集串口日志（等 slirp 修复后验证）
│   └── run-exp.sh               # 【P0 由 xmj 新建】固定配置跑 N 次独立 run，产出 manifest/raw/summary
├── source/
│   ├── UPSTREAM_COMMIT.txt      # 冻结 SHA：3686ff71（url/branch/commit/时间），复现实验的基准凭证
│   └── tgoskits/                # 上游整树 vendor 入库；所有内核/测试/guest 应用改动都在这棵树里
├── tools/                       # host 侧工具（owner: xmj）
│   ├── bridge/                  # TCP 桥：动作白名单、限流、协议转换（P3 才开工，离线 trace 模式可先行）
│   ├── replay/                  # 离线任务 trace 回放器（11.2 步骤 A，必做）
│   └── analyze/                 # 分位数/违约率/AoI 统计与图表
└── build/                       # 本地构建产物与日志，gitignored，不入库
```

### 3.2 vendor 树内的新增/修改（工作主战场）

```text
source/tgoskits/
├── os/StarryOS/kernel/src/
│   ├── embodied/                          # 【全部新增】三项创新，feature "embodied" 控制
│   │   ├── mod.rs                         #   hmb：初始化入口、子模块装配
│   │   ├── abi.rs                         #   hmb：UAPI 常量、结构校验（abi_version/struct_size）
│   │   ├── manager.rs                     #   hmb：全局注册表、id+generation、配额总线、事件串行化
│   │   ├── stats.rs                       #   hmb：固定大小事件缓冲、快照导出
│   │   ├── sched/                         #   ── 创新一（hmb）──
│   │   │   ├── profile.rs                 #     HC/SC/AI/BE 画像、TaskProfile::valid_periodic
│   │   │   ├── admission.rs               #     Σ(C_HI/T)<=U_cap 项目准入 + 底层 Deadline 准入
│   │   │   ├── mode.rs                    #     LO/HI/RECOVERING 状态机（K 窗口恢复）
│   │   │   └── accounting.rs              #     周期 job 边界、执行量差值、违约事件
│   │   ├── buffer/                        #   ── 创新二（lcr）──
│   │   │   ├── object.rs                  #     backing 生命周期、在途引用、id+generation
│   │   │   ├── pool.rs                    #     预分配池、预填充
│   │   │   ├── policy.rs                  #     四类配额（CriticalControl/SensorStream/InferenceInput/Background）
│   │   │   └── stats.rs                   #     配额占用、丢帧、AoI 计数
│   │   └── accel/                         #   ── 创新三（xmj）──
│   │       ├── job.rs                     #     状态机、句柄、唯一终态
│   │       ├── queue.rs                   #     关键性→deadline→提交序号 稳定排序、有界队列
│   │       ├── backend.rs                 #     AcceleratorBackend trait（submit/cancel/capabilities）
│   │       └── software.rs                #     定时完成模型（故障注入用）+ CPU worker 模式
│   ├── pseudofs/dev/
│   │   ├── embodied.rs                    # 【新增】/dev/embodied 字符设备，ioctl 分发（DeviceOps::ioctl）
│   │   └── mod.rs                         # 【改一行】注册 embodied 设备（DeviceId::new(240,2)，参考 kpu.rs 模式）
│   ├── root.rs                            # 【改一行】mod embodied + 初始化（feature 控制，关闭=基线行为）
│   ├── task/
│   │   ├── thread.rs                      # 【改】线程 ↔ 受管注册句柄关联（弱引用，不塞热路径）
│   │   ├── scheduler_task.rs              # 【改】复用代际身份的受控调度适配
│   │   └── ops.rs                         # 【改】do_exit 路径注销、撤销排队 job
│   └── syscall/task/schedule.rs           # 【改】受管线程直接改策略时拒绝或重走准入（防旁路）
├── apps/starry/embodied-runtime/          # 【新增】guest 用户态（owner: lcr）
│   ├── edge-agent/                        #   目标接收、任务协调、事件上报（Rust，需验证 libc 兼容）
│   ├── workloads/                         #   C11 静态负载：sensor/perception/controller/背景（含方案 §10.2 测量骨架）
│   └── libembodied/                       #   ioctl 薄封装 + embodied_uapi.h（固定宽度 ABI，§9.2）
├── test-suit/starryos/qemu/system/        # 【新增四个子用例】各归各 owner，接入已有聚合 runner（120s 超时内）
│   ├── embodied-sched/  (hmb)
│   ├── embodied-buffer/ (lcr)
│   ├── embodied-accel/  (xmj)
│   └── embodied-e2e/    (hmb，P3)
└── tools/embodied/ ← 不放这里，host 工具统一在仓库根 tools/（vendor 树内只改内核相关）
```

### 3.3 结构三条红线

1. `components/ax-task/` 不改——EDF/CBS/带宽准入是上游已有能力，我们只在上面加管理层（这也是答辩归因的关键：改了就说不清增量）；
2. `.gitignore` 的 `!source/tgoskits/**` 必须保持在文件末尾——否则 `id_*`、`.vscode/` 等规则会误伤上游源码文件（已经踩过一次）；
3. 热路径不打印、IRQ 上下文只发有界事件、不持管理锁等调度器——方案 §9.1/§13.2 的约束写测试断言时直接对齐。

---

## 4. 分支协作流程

```text
main          唯一集成分支：只接受 hmb 的 fast-forward 合并，禁止直接 push
hmb/lcr/xmj   个人分支：每天至少一次提交推送，不管完成度（能看到进度比干净重要）
```

日常循环：

1. 每天 `git rebase origin/main` 后开工（保持线性，冲突当天解决不过夜）；
2. 功能完成 + 自己的测试用例通过 → 推自己分支 → 在群里喊 hmb 验收；
3. hmb 验收（跑对应 `embodied-*` 用例）→ `git merge --ff-only` 进 main → 同步快进其他两人分支；
4. **每天 22:00 站会**（15 分钟，线上线下均可）：昨天完成/今天计划/阻塞项三句话，阻塞超半天必须升级；
5. P3 起每周日对一次实验数据完整性和报告进度，不只看代码。

合并冲突高发点提前约定：`pseudofs/dev/embodied.rs` 的 ioctl 分发表（P3 联动前各自在自己的 handler 文件里写，P3 由 hmb 一次性接线）；`NOTES.md` 和报告文档采用"追加自己的段落"而不是改别人的段落。

---

## 5. 实验与交付要求（P4 才冲，数据 P1 就开始攒）

**对照矩阵**（方案 §14.1，完整照做）：

| 组别 | 含义 | 责任人 |
|---|---|---|
| A | 全 Fair / pipe 复制 / FIFO | lcr（P1 起） |
| B | 原生 Deadline 同预算 / 原生 memfd ring / 同容量 FIFO | lcr + hmb |
| C | 完整 Embodied 三机制 | 三人各跑自己模块 |
| C-S / C-M / C-A | 分别关调度模式 / 受管内存 / 关键性仲裁 | hmb / lcr / xmj |

**统计底线**：每个配置 ≥10 次独立 run、随机化组序、原始样本逐 run 保存（`manifest.json + raw/run-XX.csv + summary.csv`，路径 `artifacts/embodied/<experiment-id>/` 按方案 §14.4——放在 `build/` 外本地归档，**原始 CSV 不进 git，只进提交材料包**）。

**三条演示 trace**（12/19 前必须齐）：① 正常目标移动闭环（离线回放版）；② 过载→HI→AI 降级→恢复；③ 故障/断网保持。

**表述红线**（写报告时逐条自查，方案 §14.5）：不说"保证 10ms 硬实时"；不说"真实 NPU 加速"；加速器一律写"**可配置延迟的加速器模型，驱动接口与 K230 KPU 对齐**"；QEMU 结果只做相对比较不做绝对性能声明；基线 B 与 C 的资源总量必须一致。

---

## 6. 风险与降级预案

| 风险 | 触发信号 | 降级动作 |
|---|---|---|
| QEMU slirp 修复失败 | P0 周末仍无法启动 | 改用 `qemu-system-misc` 版本；再不行 rootfs 构建去网络化（guest 只跑本地回放，bridge 只留 replay） |
| hmb 调度进度落后（P0 路径最重） | 11/28 注册准入未闭环 | xmj 提前接手 `mode.rs`，hmb 专注准入与 task/ 对接 |
| buffer 在途引用复杂度超预期 | 12/5 配额用例未过 | 退到"固定池 + SPSC + 满丢新帧"最小版，多类配额砍成两类 |
| accel 状态机边界太多 | 12/12 用例覆盖不全 | 保留定时后端 + QUEUED 取消 + 超时 EXPIRED 三条主路径，迟到完成去重降级为日志记录 |
| e2e 联动赶不上 | 12/15 e2e 未闭环 | 演示改为"三个单模块演示 + 一条 trace 回放"，报告如实标注集成缺口（比造假安全得多） |
| 三人时间冲突/考试周 | 提交率下降 | 立即砍 P4 的"每配置 10 run"到 5 run，砍 C-S/C-M/C-A 中的两组，保 B vs C 主对照 |

---

## 7. 本周（11/15–11/21）逐日行动清单

| 日 | hmb | lcr | xmj |
|---|---|---|---|
| 11/15（日） | `sudo apt install -y qemu-system-misc` → 跑 run-baseline.sh 拿串口日志；把本计划提交进仓库 | 通读方案 §7/§10.3；确认负载开发环境 | 通读方案 §8/§14；搭 run-exp.sh + analyze 骨架 |
| 11/16–17 | `cargo xtask starry test qemu --list` + system 组回归；记录上游已有失败清单 | 周期测量骨架 + memfd SPSC ring 在 guest 跑通；冻结 CSV 列格式 | 用基线跑第一组 A 数据三件套；报告骨架起草 |
| 11/18–19 | `embodied/` 骨架 + feature 开关 + root.rs/设备注册；feature 关/开两次基线回归无差异 | 背景负载 + 校准 control_work 实测消耗；A/Fair 基线采集 | accel job 状态机纯逻辑实现 + host 单测 |
| 11/20–21 | **G0 门禁自查**；abi.rs 固定宽度结构 + 校验逻辑 | B/原生 Deadline 基线采集；负载接注册接口设计评审 | Backend trait + 定时后端；G0 数据归档 |

G0 通过标准：串口日志在库、测试清单在库、A/B 两组基线 CSV 各 ≥1 run、`embodied/` 骨架编译通过且 feature 开关无回归差异。四项全绿，11/22 进入 P1。
