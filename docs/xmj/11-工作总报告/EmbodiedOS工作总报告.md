# EmbodiedOS 工作总报告（截至 2026-11-25）

> xmj 整理 · 覆盖从项目启动到当前的全部工作 · 数据来源：仓库 git 记录、实测日志、9 篇代码全解析

---

## 一、项目总体：我们在做什么

**一句话**：给一个真实存在的操作系统内核（StarryOS）加上三套面向机器人的资源管理机制，用对照实验证明每套机制的收益，再接上 AI 平台让机器人真实动起来，最后打包成比赛材料。

**比赛**：操作系统内核赛道，华东区域赛（报名截止 12/24，提交 12/20，内部冻结 12/19）。

**技术底座**（全部固定版本，复现实验的基准）：
- 上游内核：TGOSKits/StarryOS `dev@3686ff71`（vendor 进仓库，记录在 source/UPSTREAM_COMMIT.txt）
- 平台：Semantic-Framework `main@6ade97fb`（任务理解、Studio 界面、Robot API）
- 仿真：mujoco-runtime + mujoco-asset（R1 Pro 拆码垛场景）
- 运行环境：QEMU RISC-V64（SMP=4），Rust nightly-2026-09-04

**系统三层**：平台层（Semantic/DeepSeek/Studio——大脑，理解任务）→ 操作系统层（QEMU 里的 StarryOS——小脑，逐步决策）→ 物理层（MuJoCo——执行动作、产生真实物理）。中间由 Host Bridge 翻译和守门。

## 二、三项内核创新（比赛的核心增量）

机器人上同时跑着：100Hz 控制（慢一步就撞）、感知（可降帧）、AI 推理（可排队）、日志（可牺牲）。Linux 对它们一视同仁，资源不够时谁被挤掉凭运气。三项创新就是让内核"按身份管资源"：

| 创新 | 问题 | 机制 | 代码量 |
| --- | --- | --- | --- |
| ① 混合关键性调度 | 过载时控制任务被背景负载挤掉 | 画像注册（HC/SC/AI/BE 四类）→ 准入（Σ预算/周期≤700‰）→ 执行量计账 → LO/HI/RECOVERING 模式机 → 过载时降级低关键任务 | sched/ 约 700 行 + apply 39 行 |
| ② 受管缓冲配额 | 背景数据无限扩张挤占关键内存 | 四类字节配额（checked_add）、handle 代际防呆、HC 预填充、降级联动缩放 | buffer/ 280 行 |
| ③ AI job 管理 | 排队无序，关键请求等死 | 有界队列、关键性→deadline→序号三级排序、唯一终态、超时 EXPIRED、软件定时后端 | accel/ 331 行 |

**归因红线**（答辩生死线）：EDF/CBS 调度算法、memfd 共享内存、都是上游已有的，我们没有重写也没有修改 `components/ax-task` 一行——增量只在画像/准入/模式/配额/仲裁这一管理层。全库自研代码约 8400 行。

## 三、基线：证明"创新有用"的方法论

**基线 = 关掉新机制跑的对照组。** 不做对照，就无法回答"上游本来就能做到，你加了什么"。当前三组对照：

| 组 | 对照（无创新） | 实验组（受管） | 实测结果（2026-11-25 本机，全 PASS） |
| --- | --- | --- | --- |
| 调度 | Linux Fair（8 背景线程，120 控制作业） | 受管 EDF/CBS | p95 172ms→28ms（**-84%**）、抖动 171ms→11ms（**-94%**）；但违约 120 vs 119（**未消除**，只收敛长尾） |
| Buffer | malloc 连发 4×1MiB（配额 3MiB） | 受管配额 | 全收无隔离 → 第 4 次 EDQUOT 拒绝，HC 预留始终可用 |
| Accel | FIFO（BE 500ms 先占槽，HC 20ms/期限 700ms 后到） | 关键性排序 | HC 783ms 违约 → 519ms 无违约（**-34%**）；代价 SC +2.4% |

**解读纪律**：只能声称"固定 QEMU 环境下的相对改善"；accel 是软件仿真后端不是真 NPU；收益与代价必须一起写（SC 多等 2.4% 就是买 HC 不违约的价格）。

**缺口与行动**（已列入计划）：缺"原生 Deadline+同容量 FIFO"的 B 组强基线（hmb 的 decision_backends.py 已把它做成可切换后端——77 行，单变量对照）；单轮数据要扩到每配置 ≥30 次 run；违约原因要拆解到模式时延；e2e 联动回归要补。

## 四、三人分工与我的完整工作清单

分工（最新 GUIDE §8）：hmb=内核创新合入集成+EDF/CBS 接线；lcr=Bridge/Guest 闭环+mujoco 版本固定；**xmj=Semantic vendor 合入+Robot API 证据+VERSIONS.md+A/B/C/C-S 分析+演示材料**。

我这段时间干完的事（按时间序）：

**环境与协作底座**
1. 工作区整理（方案/仓库/任务清单分类）、两个参考仓库拉取并固定版本、任务清单成文
2. WSL 开发环境从零搭好：修好半装的 nightly 工具链、CRLF/权限假差异、libudev 等 7+ 个坑全记录归档
3. 跑通测试列表命令、16 板型配置，上游基线产物归档（G0 材料）
4. GitHub 打通：gh 授权、xmj 分支、PR 模板+基线产物推送

**Semantic 平台（我的主责）**
5. Semantic 源码 vendor 进 platform/（749 文件），go test 37 包全绿
6. semantic-setup.sh 自动化：构建→启动→登录→建项目→场景实例→四 ID 配置，幂等可复现
7. Robot API 六端点+两反例实测（16 件证据入库，token 打码）
8. **平台连接全链路打通**：mujoco-runtime/asset 部署、runtime 注册、场景实例 running、base_trajectory 命令物理位移 0.5m 精确到位、hold/重放/错误 generation 全验证（BRIDGE_PASSED）
9. **发布版 Studio 1:1 复刻**：官方安装器全套（Studio:3000+Server:8034）、IPv4 转发修复、登录凭据、**DeepSeek 模型接入**（密钥验证→注入→设默认，AI 对话真实可用）
10. **机器人设备上线**：摸清 pilot-enrollment 注册链、写 robot-deployment.yaml 渲染器、解决 firmwareProfile/空目录/状态锁三个坑，设备 idle+starry-control 技能安装成功

**实验工程（我的第二职责）**
11. run-exp.sh v2：A/B/C/C-S 四组预设（单一定义来源）、交错执行、manifest 全量元数据、失败 run 保留标记
12. analyze.py：分位数/违约率（含 skipped 口径）/汇总报表/可选 CDF
13. 报告骨架 REPORT.md（九章+红线自查表+数据回填索引，按规矩不入库）

**全链路自愈（保证"什么都不用管"）**
14. systemd 五服务：semantic-studio / embodied-deepseek（TLS 隧道）/ embodied-robot（先保场景再注册设备）/ embodied-bridge（serve_control+QEMU）+ VM 保活 + Windows 启动 VBS——崩溃自动重启、开机全栈自起，修了 PATH 缺 sbin、HOME 缺失、状态锁残留等一批守护化特有的坑

**分析与文档（最终交付的弹药）**
15. 创新基线解读（三组实测数据+机制讲解+缺口+七项行动计划）
16. **代码全解析 9 篇**（8400 行逐模块：ABI→调度→buffer→accel→设备层→edge-agent→bridge→数据端，每篇含局限与工程原则），已推送仓库
17. 四分支独立文件夹（main/hmb/lcr/xmj 各一个 worktree，随时比对）
18. 桌面遥控器（7 个双击按钮，走平台正式 API）

## 五、当前运行中的系统

| 组件 | 状态 |
| --- | --- |
| Studio 平台 | ✅ http://127.0.0.1:3000（admin / <LOCAL_ADMIN_PASSWORD>），AI=DeepSeek 已激活 |
| 场景+机器人设备 | ✅ R1 Pro idle 在线，starry-control 技能已装 |
| serve_control 桥接 | ✅ 18463/18464 双端口，QEMU guest 已握手 |
| DeepSeek 隧道 | ✅ systemd 常驻（对抗网络分段） |
| 机器人实例/桥接/平台 | ✅ 全部 systemd 自愈 |

## 六、下一步（按优先级）

1. **B 组强基线实验**（hmb 的 decision_backends 已就位，需要跑数）——归因的最后一环
2. run-exp 正式化：30 run、交错、预热（run-exp.sh + analyze.py 已备好）
3. e2e 联动回归补跑（hmb 文档自认欠账）
4. 可调度区数据点：拿"受管组 0 miss"证据
5. 全部数据按 §14.5 红线写进报告第 7 章（我主笔）
6. 演示材料：三条 trace + PPT + 视频（12 月冲刺段）
