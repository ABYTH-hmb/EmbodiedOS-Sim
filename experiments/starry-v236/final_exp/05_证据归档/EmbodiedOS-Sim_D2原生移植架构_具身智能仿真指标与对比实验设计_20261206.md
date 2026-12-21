# D2 原生移植架构下具身智能仿真效果与持续优化：专业指标与对比实验设计

> **定位与基线说明**：本文基于最新主分支 **`main@ddfa21f`**（`ddfa21fc1882045761c6732db6af09c5d9e689e3`，合入“x86_64 StarryOS Guest 原生移植架构”及 2026-12-05 验收证据），对 `embodied_sim_metrics_and_experiments.md` 进行**架构对齐重写**。本文保留不覆盖 `experiment_design.md`（底层 `/dev/embodied` 内核机制与消融归因）且不修改工作区源码的原则；全部术语、缩写、代码标识符、接口名、单位与统计符号均在**首次出现处就地解释**，文末不单列术语表。

---

## 0. 核心思路：D2 原生架构链路拆解与五阶段演进阶梯

### 0.1 D2 架构下的“自然语言 → AI 规划 → 物理执行”全链路拆解

在当前分支采用的 **D2 原生移植架构**（Deployment Mode 2，即整套 **Semantic** 具身智能编排平台软件栈直接运行在 **x86_64 StarryOS**，即基于 Rust 的类 Linux 宏内核操作系统的 **Guest** 虚拟机客户机内，而非早期仅在 Guest 中运行轻量代理的桥接形态）中，Linux **Host**（宿主机）仅运行原版 **MuJoCo**（Multi-Joint dynamics with Contact，多关节刚体动力学物理仿真引擎）仿真器 **Runtime**（仿真运行时服务），Guest 内部完整运行以下平台与控制进程：
- **Studio Gateway**（`semantic-web-gateway` 与 `web` 前端静态资源，负责向浏览器提供网页操作台与实时三维位姿转发）；
- **Semantic Server**（`semantic-server`，负责认证、项目与场景管理、工作流调度 **Workflow**、大语言模型会话编排及 **SQLite** 嵌入式关系数据库持久化）；
- **Semantic Pilot**（`semantic-pilot`，机器人侧常驻守护进程，经 `/ws/pilot` WebSocket 长连接与 Server 通信，负责安装、拉起与监控技能执行）；
- **Robot Skill Workers**（官方机器人技能工作进程，当前锁定为 `semantic-navigation@0.4.7`、`grasp-object@0.4.23`、`place-object@0.4.42` 三个标准化技能包）；
- **AbilityFramework 与 R1 Pro 能力 Workers**（C++ 生命周期与任务框架 `AbilityFramework` 及其托管的 7 类 `r1pro_abilities` Python 原子能力进程：`navigation` 导航、`object_perception` 物体感知、`grasp_planning` 抓取规划、`manipulator_motion` 机械臂运动、`end_effector` 末端执行器、`robot_state` 机器人状态、`sensor_capture` 传感器采集），底层通过官方 **R1 Pro SDK**（`semantic_robot_sdk_r1pro`，针对 **R1 Pro** 双臂移动拆码垛机器人的软件开发工具包）向 MuJoCo 下发物理控制并读取关节与视觉状态；
- **可选 DeepSeek 转发代理**：`deepseek-nginx`（运行于 Guest 内 `127.0.0.1:18844`，解决纯软件模拟环境下 Go 客户端直连公网大模型时的 **TLS** 传输层安全协议握手超时）。

在此架构下，不再存在跨机自定义控制桥接跳数，端到端“输入一句自然语言 → AI 响应 → 仿真机器人执行完毕”的总耗时 $T_{E2E}$ 拆解为 **5 个串联时段**（时间单位统一为 **s** 秒、**ms** 毫秒 = 10⁻³ s、**µs** 微秒 = 10⁻⁶ s、**ns** 纳秒 = 10⁻⁹ s）：

```mermaid
flowchart LR
    U["用户输入自然语言<br/>(Studio 网页)"] -->|"T_LLM: DeepSeek 模型推理与计划生成"| AI["AI 输出结构化计划与审批卡<br/>(Workflow Proposal)"]
    AI -->|"T_Approve: 审批触发"| P["Guest Semantic Server 与 Pilot<br/>(Workflow -> robot-executions)"]
    P -->|"T_Orch: Skill Worker 编排与状态同步"| AF["AbilityFramework + 7 类 Python Worker<br/>(T_Ability: 感知/规划/运动计算 + /dev/embodied 治理)"]
    AF -->|"R1 Pro SDK 控制指令 (T_Act: MuJoCo 物理执行)"| M["Host MuJoCo Runtime<br/>(r1_pro_tote_gripper-1)"]
    M -->|"位姿/传感器反馈与 WebSocket 渲染"| U
```

对应分段计时公式如下：

$$T_{E2E} = T_{LLM} + T_{Approve} + T_{Orch} + T_{Ability} + T_{Act}$$

各分项物理与工程边界：
- **$T_{LLM}$**：从 Studio 发送自然语言到 **LLM**（Large Language Model，大语言模型，本项目使用 **DeepSeek** `deepseek-flash` 等工具调用模型）返回完整结构化任务计划的耗时；
- **$T_{Approve}$**：计划审批等待人工点击的耗时（自动化评测时设为确定性审批或剔除人工点击等待，以免操作手速干扰 OS 评测）；
- **$T_{Orch}$**：Semantic Server 下发执行、Guest Pilot 受理并启动对应 **Skill Worker**（生成 `execution.id`，如 `rex-…` 执行记录）以及完成技能阶段间地图校验（`SyncSceneMapCheckpoint`）的编排耗时；
- **$T_{Ability}$**：`AbilityFramework`、7 类 Python Worker、`R1 Pro SDK` 以及启用后的 **`/dev/embodied`**（本项目在 StarryOS 内核中自研的具身资源管理字符设备，位于 `source/tgoskits/os/StarryOS/kernel/src/embodied/`）完成感知推理、路径/抓取规划与运动计算的系统耗时；
- **$T_{Act}$**：MuJoCo 推进物理仿真步进直至机器人位姿与目标物状态达到稳定判据的纯物理耗时。

其中，剥离云端模型抖动与人工审批后，**本地平台与操作系统纯开销**定义为：

$$T_{Local} = T_{Orch} + T_{Ability}$$

由此对所有对比实验提供**两套互补观测视角**：
1. **Live `NL→AI→Action` 真实交互视角**：完整运行 Studio → DeepSeek → Workflow → Pilot → Skill → Ability → MuJoCo，直观评测自然语言理解、AI 工具调用、交互响应及端到端搬运效果；
2. **Deterministic Fixed-Skill / Ability 确定性视角**：直接调用官方固定参数技能执行接口 `POST /api/v1/projects/{id}/robots/{robot_id}/skill-executions` 或能力调试接口 `POST /api/v1/devices/{robot_id}/abilities/debug`，彻底剥离云端网络与 LLM 波动，**精确对比原生 Linux 与不同优化阶段 StarryOS 在并发竞争下的真实系统与物理性能差距**。

---

### 0.2 “不断优化中提升”的 D2 五阶段演进阶梯与对照组定义

围绕最新分支 `main@ddfa21f` 的全栈原生移植目标及 `PLAN.md` 第 2–4 阶段路线，定义从原生 Linux 基线到 StarryOS 全量特化优化的 **5 个演进版本**（供分阶段纵向追踪与横向对决）：

| 版本代号 | 系统形态与技术特征 | 当前 `main@ddfa21f` 状态 | 在对比实验中的定位 |
| --- | --- | --- | --- |
| **`L0`**<br/>（原生 Linux 基线） | 原版 Semantic 0.1.4 + AbilityFramework + R1 Pro SDK + MuJoCo 全量运行于 x86_64 Linux，采用操作系统默认 **Fair**（普通分时公平调度，类似 Linux **CFS** 完全公平调度器，无实时截止期隔离）及普通堆内存/**FIFO**（First-In First-Out，先入先出）队列 | 可随时按官方包独立部署测试 | **外部对照参照系**：代表未经 StarryOS 具身特化优化的通用 Linux 平台基线 |
| **`D2-Fair`**<br/>（全栈 Guest 原生基线） | 完整迁移后的 StarryOS 平台（除宿主机 MuJoCo 仿真器外，Studio Gateway、Semantic Server、Pilot、3 个 Skill Worker、R1 Pro SDK 以及 **AbilityFramework + 7 类 `r1pro_abilities` 全部运行在 StarryOS Guest 内**），配 `--compat server` / `--compat studio` 与 `deepseek-nginx`，但**关闭** `starry-kernel/embodied`（全部进程使用普通 Fair 调度与普通 `malloc`/HTTP/IPC） | 在单核 WHPX Guest 内，7 类 Worker 已全部进入 `Running` 且 `navigation` 等 5 项 Task 调用通过，Studio GLB/WebGL2 与 Pilot 独立配对已验收；待攻克 `GenerateCandidates` / `MoveToPosture` 状态查询超时、双核 COW panic 与受管部署后即可全栈运行 | **D2 内部强基线（完整迁移原味版）**：与完全开启 OS 优化的版本处在同一 Guest 内核与同架构之上，消除跨主机变量 |
| **`D2-Opt1`**<br/>（内核混合关键性调度接入版） | 开启编译特性 `starry-kernel/embodied`，按 `PLAN.md` Stage 4 通过 **`libembodied`**（Guest C 运行时封装库及其提供的 Python **`ctypes`** 绑定）将关键运动/感知线程注册进 `/dev/embodied`，接入 **EDF**（Earliest Deadline First，最早截止期优先）/**CBS**（Constant Bandwidth Server，恒定带宽服务器，按周期预留 CPU 预算并限流超额线程）调度、**`U_CAP = 700‰`**（千分之七百总利用率准入上限，为 Fair 类 Web/Server 留出 30% 余量，**`‰`** 为千分号）及 **LO / HI / RECOVERING**（正常态 / 过载降级态 / 半恢复中间态）三态模式机 | 内核模块已在 `source/tgoskits/os/StarryOS/kernel/src/embodied/` 就绪，**待与 Semantic 进程接线** | **I1（调度创新）平台级贡献证明版**：对比 `D2-Fair` 与 `L0` 在高干扰下的控制周期稳定度与尾延迟 |
| **`D2-Opt2`**<br/>（全栈缓冲 + 加速仲裁 + 感知门控联动版） | 在 `D2-Opt1` 基础上，将 `CaptureRGBD`/`LocateObject` 图像工件流接入 **`BUF_*`** 分级配额与 **`IOC_VISION_CHECK`** 陈旧感知门控（拦截年龄 > 1.5 s 图像），将 `PlanRoute`/`GenerateCandidates`/`MoveToPosture` 规划/推理作业接入 **`ACC_*`** 关键性+截止期软件仲裁队列，启用 HI 态下拒收低关键请求（返回 **`EDQUOT`**，errno `122` 超配额/门控拒绝）的三模块联动 | 内核及底层负载已具备，**待修复 32 槽泄漏等前置项后全面接入平台** | **终局完全体**：对应设计方案中的完整受管形态，并衍生消融组 **`CS`**（关模式对资源联动）、**`CM`**（关过载缓冲拒收）、**`CA`**（加速改为纯 FIFO/EDF） |
| **`D2-Board`**<br/>（同构同算力公平对决态） | 将 **`L0`** 与 **`D2-Opt2`** 放置在完全相同的硬件与虚拟化配置中（如同参数 **QEMU** x86_64 同核数同内存，分别为 Linux Guest 与 StarryOS Guest；或同款物理开发板实机），消除跨宿主机/虚拟机算力偏差 | 需在 `D2-Opt2` 就绪后在同规格环境运行 | **终极裁判形态**：唯一可用于直接正面比较 **`L0` vs `D2-Opt2` 绝对耗时** 与全面抗干扰胜出的配置 |

#### D2 平台组件与 StarryOS 混合关键性画像映射（Stage 4 接入蓝图）

| D2 真实平台进程 / 线程 | 所属关键性类别 | `/dev/embodied` 资源接入点 | 映射理由 |
| --- | --- | --- | --- |
| `r1pro_abilities` 运动闭环线程（`manipulator_motion`、`end_effector` 伺服下发、SDK `Safety/Hold` 保活） | **HC**（Hard-Critical，硬实时关键控制，优先级最高） | `IOC_REGISTER`（注册 HC 画像，**T** 周期 20 ms、**`runtime_hi`** 最坏容忍预算 10 ms）、`IOC_JOB_BEGIN`/`END` 周期计账、`BUF_CREATE` 64 **KiB**（1 KiB = 1,024 B）预留控制缓冲 | 直接关系到机器人运动精度、安全急停与防失稳，不允许被后台 Web 或日志饿死 |
| `sensor_capture`（`CaptureRGBD`）、`object_perception`（`LocateObject`）、`robot_state`（`GetRobotState`）采控线程 | **SC**（Soft-Critical，软实时感知，较高优先级） | `IOC_REGISTER`（SC，T = 33 ms，匹配 30 **Hz** 赫兹传感器节拍）、`BUF_IMPORT`（将封好尺寸封印的 **memfd** 匿名内存文件纳入配额监管，零拷贝共享工件）、`IOC_VISION_CHECK` 新鲜度检查 | 必须保证传感和图像帧低延迟送达且不读入过期卡顿帧 |
| `navigation`（`PlanRoute`）、`grasp_planning`（`GenerateCandidates`）与重型运动学求解 | **AI**（AI 规划/推理作业） | `ACC_SUBMIT` / `ACC_QUERY` 提交至关键性优先 + 类内截止期有序队列；受全局状态机模式门控（HI 态拒绝非关键 AI，保住 HC 运动推理） | 计算量较大且可按截止期排队，多路规划并发时高关键控制规划优先出结果 |
| `semantic-web-gateway`、`semantic-server` HTTP/SQLite、`semantic-pilot` 心跳与日志归档、伴生录像压力流 | **BE**（Best-Effort，尽力而为，可被降级压制）及 **Fair** | 普通 Fair 或受限 BE（在 HI 过载态时配额减半至 **500‰** 并在突发申请时返回 `EDQUOT`） | 保障 Studio 网页大文件（如 12 MB **GLB** 三维场景模型）传输或后台高频刷接口时，绝不拖垮控制闭环 |

---

## 1. D2 具身智能仿真专业指标体系

结合具身智能领域国际基准（**Habitat**、**ALFRED**、**CALVIN**、**RLBench**、**ManiSkill** 及 **VLA** 视觉-语言-动作控制评测体系），重新对齐为适配 D2 真实接口的 5 大类指标。标 `★` 表示需按 §5.1 补充轻量只读采集埋点。

### 1.1 AI 接入与编排响应指标（测“自然语言 + 平台 + Ability”响应效率）

| 指标名称 | 缩写 / 符号 | 精确定义与计算公式 | 通俗解释 | D2 数据来源（实际路径/接口） |
| --- | --- | --- | --- | --- |
| **NL→AI 计划输出时延** | $T_{NL\to AI}$ / **TTFT** | 从 Studio 对话框发送自然语言请求到 DeepSeek 返回完整可审批任务计划的时长；流式接口同步记录 **TTFT**（Time To First Token，首字输出耗时）与消费 **Token** 数 | “一句话发出去后，AI 思考并给出准确搬运计划要多久” | `GET /api/v1/projects/{id}/runs`、`deepseek-nginx` 代理日志与 Trace 计量记录 |
| **AI 工具调用一次通过率** `★` | **Tool-Call Validity** | 首轮自然语言生成的计划即准确引用场景真实机器人（`r1_pro_tote_gripper-1`）、箱子（`tote-large-smoke`）、槽位（`pallet-b-slot-r1-c1`）且无需人工纠偏/澄清直接通过的占比 | 衡量“自然语言 → 真实场景实体与技能参数映射”一次命中率 | Studio 对话 Run 记录与 `Workflow` Proposal 校验 |
| **AI 指令至首动时延** `★` | **TTFM**（Time-To-First-Motion） | 从任务进入执行态（`skill-executions` HTTP 202 返回或审批启动 `Workflow`）到 MuJoCo 中机器人底盘/关节首次出现有效物理位移（平移 > 1 mm 或转角 > 5 **mrad**，1 毫弧度 = 10⁻³ rad ≈ 0.0573°）的耗时 | “批准执行后，机器人实际等多久才动第一下”——衡量编排与热启动的体感指标 | 执行提交时间戳 + MuJoCo `/api/v1/scene-instances/{id}/snapshot` 高频轮询首次位移时刻 |
| **本地平台与能力纯耗时** | $T_{Local}$ | $T_{Local} = T_{Orch} + T_{Ability}$，即每次 Skill 执行从下发到各 Ability Task 进入完成所耗的纯系统时间（剥离物理运动与等待稳态时间，单测单个 Ability 时即其 `start` 到终态耗时） | 最干净地剥离云端 LLM 波动与物理仿真时间，衡量操作系统与平台本身的效率 | `GET /api/v1/robot-executions/{id}` 事件流与 `/api/ability/{UUID}/api/task/status` |
| **感知到动作端到端时延** `★` | **P2A**（Perception-to-Action） | 从 `CaptureRGBD` / `GetRobotState` 在 MuJoCo 捕获环境帧（`captured_ns`）到基于该帧算出的运动规划结果（`MoveToPosture` / `SetOpening`）实际作用于 MuJoCo 的时长 | 闭环反应的灵敏度：环境发生变化后，机器人最快多久能做出动作修正 | `sensor_capture` 工件时间 + MuJoCo 接收关节/夹爪命令日志 |
| **视觉信息年龄与超龄率** `★` | **AoI**（Age of Information） | 执行运动决策时刻 $t_{dispatch}$ 减去该决策所依赖的 `CaptureRGBD` / `LocateObject` 图像捕获时刻 $t_{capture}$，即 $\text{AoI} = t_{dispatch} - t_{capture}$；统计 **P50**（中位数）、**P99**（第 99 百分位，最差 1% 水平）与 > 1.5 s 超龄占比 | 决策时“脑子里参考的画面已经过了多久” | `r1pro_abilities`（`sensor_capture` / `object_perception` / `grasp_planning`）与内核 `IOC_VISION_CHECK` |
| **AI 规划/推理按期完成率** | **AI-DHR**（AI Deadline Hit Rate） | 向 `/dev/embodied` 加速队列（`ACC_SUBMIT`）提交的 `PlanRoute` / `GenerateCandidates` / `MoveToPosture` 或伴生推理作业在规定相对截止期 **D**（Deadline）内达到 `COMPLETED`（按期完成）状态的比例 | 多任务并发拥堵时，关键机器人的路径与抓取规划能否按时算完不超时 | `ACC_QUERY` 唯一终态（`COMPLETED` / `CANCELED` / `EXPIRED` / `FAILED`）与 `finished_ns - submitted_ns` |

### 1.2 具身任务完成度与长程规划指标（对标 Habitat / ALFRED / CALVIN）

| 指标名称 | 缩写 / 符号 | 精确定义与公式 | 通俗解释 | 在 D2 中的关键价值 |
| --- | --- | --- | --- | --- |
| **任务成功率** | **SR**（Success Rate） | $\text{SR} = \frac{1}{N}\sum_{i=1}^{N} S_i$，其中 $S_i \in \{0, 1\}$ 为第 $i$ 次完整搬运是否在超时前同时实现 Workflow / 4 项 Execution 终态 `completed` 且满足 MuJoCo 物理判据 | 机器人最终到底有没有把箱子成功搬进目标槽位 | 验证系统在并发重压下会不会出现通信断连、Task 状态超时（如 `socket.recv_into`）或跌落失败 |
| **目标条件子任务达成率** | **GC**（Goal-Conditioned Success Rate，对标 **ALFRED**） | 将标准四阶段搬运拆解为 $M = 4$ 个有序子目标（① 空载导航、② 双臂抓箱抬升、③ 携物导航持稳、④ 放置稳定释放），统计单轮达成比例 $\text{GC} = \frac{\text{成功子目标数}}{4}$ | 看清任务是在第几步（如抓取规划还是携物导航）被系统干扰打断 | 对当前第 6 项中抓取规划与臂控敏感度极高，精确诊断短板阶段 |
| **路径长度加权成功率** `★` | **SPL**（Success weighted by Path Length，对标 **Habitat**） | $$\text{SPL} = \frac{1}{N}\sum_{i=1}^{N} S_i \frac{l_i}{\max(p_i, l_i)}$$ 其中 $l_i$ 为起止工位间最短理想路径长度，$p_i$ 为 MuJoCo 中实测底盘轨迹总长 | **既要走到位，又不能因为抖动或超调多走冤枉路** | OS 调度延迟导致底盘偏航修正频繁或减速超调时，$p_i > l_i$ 会使 SPL 立刻掉分 |
| **长程连续任务完成链长** | **Avg. Len**（Average Successful Chain Length，对标 **CALVIN**） | 在不重启 Guest 和 Pilot 的前提下连续提交一串 $K$ 个搬运任务（如连续 2 轮共 8 步，或 `layout001` 整层 4 个料箱 16 步），遇首次失败前平均连续完成的步数 | 检验长时间驻留运行时，资源泄漏或队列阻塞何时会让系统崩溃 | 专门暴露未修泄漏时的槽位耗尽（如 `accel` 32 槽问题）、Memory/SQLite 锁积累与模式残留 |

### 1.3 物理运动与操作控制质量指标（对标 RLBench / ManiSkill / 控制理论）

| 指标名称 | 缩写 / 符号 | 精确定义与计算方式 | 通俗解释 | D2 实测参考与敏感度 |
| --- | --- | --- | --- | --- |
| **导航到达与最终放置误差** | **Nav Error / Place Error** | 空载/携物导航终点距目标坐标欧氏距离（单位 **m** 米或 **mm** 毫米 = 10⁻³ m）；放置后箱体中心与槽位 `pallet-b-slot-r1-c1` 中心偏差（mm） | “走得准不准、箱子放得正不正” | 2026-12-05 联调实测参考携物导航误差 `0.0100 m`（要求 ≤ `0.03 m`），放置误差 `3.48 mm`（（1.1891, 1.2892, 0.3196）m vs 目标（1.19, 1.29, 0.32）m） |
| **抓取抬升高度与持物稳定性** | **Lift & Hold Stability** | 抓取后 `tote-large-smoke` 相对初位抬升高度（要求 ≥ `0.08 m`）、携物期间全样本双爪持物率，及放置释放后箱体静止保持时长（要求 ≥ `1.0 s`） | 箱子拿起来多高、路上掉没掉、放下后稳不稳 | 2026-12-05 联调实测参考抬升 `0.310 m`、283/289 个携物样本 100% 双爪持物、放置后稳定 `1.64 s`（DeepSeek 轮稳定 `10.47 s`） |
| **轨迹平滑度（加加速度均方根）** `★` | **RMS Jerk**（Smoothness） | 对高频采样的 MuJoCo 底盘/末端位置序列求三阶时间导数（加加速度 $j(t) = \dddot{x}(t)$）的均方根值：$\text{Jerk}_{RMS} = \sqrt{\frac{1}{K}\sum_{k=1}^{K} \|\dddot{x}_k\|^2}$ | 机器人的运动是“丝滑顺畅”还是“被后台卡顿拖得一顿一顿急冲急刹” | **极具专业辨识度**：调度唤醒抖动与周期丢失会直接在物理层表现为速度阶跃与 RMS Jerk 暴涨 |
| **控制周期唤醒延迟与抖动** | **Wakeup Lag & Jitter** | `r1pro_abilities` 控制循环（周期 **T**）实际拿到 CPU 开始执行的时刻 $t_{start}$ 与计划释放时刻 $t_{release}$ 之差 $J = t_{start} - t_{release}$ 的 **P99**，及实际执行间隔偏离 **T** 的分布与 **MR**（Deadline Miss Rate，截止期违约率） | 底层操作系统调度器是否准时叫醒了机器人控制线程 | `D2-Opt1`/`D2-Opt2` 开启 EDF/CBS 后，HC 线程唤醒 P99 与 Jitter 应远低于 `D2-Fair` 与满载 `L0` |

### 1.4 具身安全、防误动与容错指标

| 指标名称 | 缩写 / 符号 | 精确定义与意义 | D2 验证点 |
| --- | --- | --- | --- |
| **陈旧感知误动率与误转角** `★` | **SAR**（Stale-Action Rate）& **Stale Drift** | 当 `CaptureRGBD`/`LocateObject` 发生 > 1.5 s 卡顿时，系统仍使用陈旧图像下发规划/运动指令的比例与引起的物理偏移 | 证明内核 `IOC_VISION_CHECK` 与感知链路拦截能力（理想值 `0%`） |
| **安全停车率与刹停反应滑行距离** | **Safe-Stop Rate & Stopping Distance** | 发生用户中断、能力状态异常或超时时成功触发停止并确认 `safety.hold()`（`in_hold = true`）的比例，及从中止指令发出到完全静止的多余位移（mm） | 2026-12-05 联调实测已有 `separate_demo_interruption` 中断即安全退出并获仿真确认 `succeeded` 的雏形，需在全栈模式下补测纯滑行位移 |
| **断线重连零重复执行数** | **Duplicate Violations** | Pilot 断连重连、或 Server 重启对账恢复期间，同一任务步被重复派发导致机器人执行两次的次数 − 1 | 通过 `paired-pilot-checkpoint.patch` 与 Pilot 本地记录核对（2026-12-05 联调实测已验证 `rows = 1`，**必须严格为 0**） |
| **含糊/越界语义防护拒绝率** | **Ambiguity & Contract Reject Rate** | 面对对象名含糊、目标槽已被占或物理参数超限输入时，成功触发澄清提问或 **Pydantic**（Python 运行时强类型与区间数据校验模型）拒绝对话而不产生危险物理动作的比例 | 保证人机交互安全边界（理想值 `100%`） |

### 1.5 跨平台公平对比、抗干扰效率与平台运行开销指标

| 指标名称 | 缩写 / 符号 | 精确定义与公式 | 为什么在 D2 移植对比中至关重要 |
| --- | --- | --- | --- |
| **抗干扰退化比**（核心公平指标） | **DR**（Degradation Ratio） | $$\text{DR}(M) = \frac{M_{\text{满载干扰}}}{M_{\text{空载基线}}}$$ 其中 $M$ 可取 $T_{Local}$ P99、控制周期 P99、**RMS Jerk** 或 **TTFM** P99 | 在无硬件虚拟化加速（**TCG** 纯软件动态二进制翻译）环境下，StarryOS 空载绝对速度天然慢于物理宿主机 Linux；**DR 消除绝对算力差**，直接比拼“同样面对后台重度竞争，谁退化更少、越接近 `1.0` 越稳” |
| **阶段优化增益** | **Gain** | $\text{Gain}_{A \to B} = \frac{M_A - M_B}{M_A} \times 100\%$ | 直接量化呈现每一步演进（`D2-Fair → D2-Opt1 → D2-Opt2`）带来的连续性能提升百分比 |
| **平台系统级承载开销** | **Platform Overhead** | 管理员登录耗时、12,039,988 B **GLB** 场景下载与 Chrome **WebGL2**（浏览器三维硬件图形渲染上下文）首帧渲染耗时、Python 冷导入耗时、`ioctl`（设备控制类系统调用，如 `JOB_BEGIN/END`）单次往返微秒开销 | 诚实记录 D2 原生移植的工程代价及兼容补丁成效（如字节码内容哈希缓存使关键导入从 `70.716 s` 降至 `29.294 s`，并证明 `/dev/embodied` 治理自身消耗 < 1% 控制周期） |

---

## 2. D2 标准化测试任务与自然语言指令套件（`S1`–`S5`）

全部实验均基于固定官方发布版本 **`semantic-0.1.4`** 与场景包 **`depalletizing-r1pro`**（默认主场景为 **`layout_smoke`** 含标准蓝色大料箱 **`tote-large-smoke`** 与目标槽位 **`pallet-b-slot-r1-c1`**，多箱长程实验选用 **`layout001`**），每轮重置确保可复现的初始位姿与明确场景代次（`generation`）。

| 套件编号 | 输入入口与标准指令 / 接口调用 | 底层映射组件与标准物理约束 | 主要评测指标 |
| --- | --- | --- | --- |
| **`S1` 单项原子 Ability 标定集** | 通过 `POST /api/v1/devices/{robot_id}/abilities/debug` 或 Guest `verify.py` 逐项触发 7 类原子能力：<br>1. `GetRobotState`（状态读取）<br>2. `CaptureRGBD`（相机采图）<br>3. `LocateObject`（视觉定位 `tote-large-smoke`）<br>4. `PlanRoute`（路线规划到 `[0.0, 0.5, 0.02]`，上限 `0.15 m/s`）<br>5. `SetOpening`（双爪开合标定）<br>6. `GenerateCandidates`（抓取候选位姿生成）<br>7. `MoveToPosture`（机械臂运动控制） | `r1pro_abilities` 7 个独立进程 + `AbilityFramework`（用于精确定位每个单原子能力的启动、状态轮询与 `/dev/embodied` 资源占用，验证第 6 项薄弱环节） | 单步 `T_Ability` P50/P99、7/7 `Running` 就绪时长、**AI-DHR**、`socket.recv_into` 超时率 |
| **`S2` 固定参数四阶段标准搬运集**<br/>（确定性基线） | 经 `POST /api/v1/projects/{id}/robots/{robot_id}/skill-executions` 依次下发 4 步（固定 `request_key` 与 Pydantic 校验输入）：<br>1. **空载导航**：`semantic-navigation@0.4.7` → `[0.0, 0.5, 0.02]`，限速 `0.15 m/s`<br>2. **双臂抓箱**：`grasp-object@0.4.23` → `object_ref=tote-large-smoke`，`minimum_lift_height_m=0.08`<br>3. **携物导航**：`semantic-navigation@0.4.7` → `carried_object_ref=tote-large-smoke`，`[1.19, 0.5, 0.02]`，限速 `0.05 m/s`<br>4. **放置验证**：`place-object@0.4.42` → `target_ref=pallet-b-slot-r1-c1`，稳定 `1000 ms` | 由 Guest Pilot 编排 3 个固定版 Robot Skill 协同调用 7 类 Ability 闭环控制 MuJoCo | **SR**、**GC**（0/4~4/4）、**SPL**、**TTFM**、**Nav/Place Error**、**Lift & Hold Stability**、**RMS Jerk** |
| **`S3` DeepSeek 自然语言端到端与多轮长程链** | 在 **Studio** 计划模式输入真实自然语言：<br>1. **单箱基准指令**：`把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果`（自动/即时审批进入执行）<br>2. **长程连续链**：不重启系统，连续重置场景并执行 **2 轮以上上述完整搬运（≥ 8 步 Execution）**；或直接运行 `layout001` 整层多箱自动拆码垛流程 | DeepSeek 计划生成 → 审批 → Workflow → 连续多个 `robot-executions` 全栈跑完 | $T_{NL\to AI}$、**TTFT**、**Tool-Call Validity**、**Token** 消耗、**Avg. Len**、全链路 $T_{E2E}$ |
| **`S4` 同等高竞争干扰工况**<br/>（平台真实负载 + 系统资源竞争） | 在 `L0` 与各 `D2-*` 同构环境内同时启动以下 4 类干扰后再复跑 **`S1`–`S3`**：<br>• **CPU 竞争**：4 路满载计算线程争抢内核虚拟核<br>• **内存突发**：1 路后台 **BE** 进程持续高频申请 1 **MiB**（1,048,576 B）内存/缓冲不释放<br>• **AI 队列拥塞**：并发向框架或加速队列提交低关键批处理推理/规划任务<br>• **平台自身并发**：浏览器端连续触发 Studio 快照刷新、状态高频轮询与重复下载 GLB 模型 | 用于全面检验“普通公平调度 vs `/dev/embodied` 混合关键性三模块联动保护”在高竞争下的真实分水岭 | **DR（抗干扰退化比）**、高干扰下 **SR / GC / SPL / RMS Jerk / Wakeup Lag P99 / AI-DHR**、`EDQUOT` 门控拦截数 |
| **`S5` 异常安全、断线重连与含糊/越界集** | 1. **途中急停**：执行 `S2` 携物导航途中立即触发中断/取消（参考 `separate_demo_interruption`）<br>2. **断线恢复**：在 `PlanRoute` 或 `grasp-object` 处于 `starting`/`running` 时断开并重连 Pilot `/ws/pilot`（测试幂等对账）<br>3. **视觉卡顿注入**：在 `CaptureRGBD` / `LocateObject` 阶段注入 **2.2 s** 图像帧延迟或过期时间戳<br>4. **含糊与越界输入**：向 Studio 发送 `把那个箱子放到 B 托盘已经放满的槽位`（测试语义澄清），以及向 Skill 接口提交超限速度（如 `2.0 m/s`）或不存在槽位 | 检验中止 `hold` 响应、`paired-pilot-checkpoint.patch` 对账、内核 `IOC_VISION_CHECK` 与 Pydantic 契约拦截 | **Safe-Stop Rate**、**Stopping Distance**、**Duplicate Violations**（应为 0）、**SAR**、澄清与拦截率 |

---

## 3. D2 六大核心对比实验设计（`Exp-A` ~ `Exp-F`）

### Exp-A：D2 “自然语言 → AI 计划 → 固定 Skill 落地”分段耗时与演进对比实验
- **目的**：精确量化 D2 原生平台在输入自然语言后到 AI 出计划、再经服务端/Pilot/Skill/Ability 到仿真机器人动起来每一段的真实时延构成，对比原生 Linux 与 StarryOS 各演进阶段的变化。
- **对照版本**：`L0`（原生 Linux） vs `D2-Fair`（全栈 Guest 原生基线） vs `D2-Opt1` / `D2-Opt2`（`D2-Board` 同算力形态下做正面绝对比较）。
- **实验步骤**：
  1. **Live AI 视角（每组 ≥ 5 轮）**：在 Studio 输入 **`S3` 单箱自然语言指令**，记录 $T_{NL\to AI}$、**TTFT**、DeepSeek API 计量 Token 数及 **Tool-Call Validity**。
  2. **Deterministic 确定性回放视角（每组 ≥ 10 轮整箱 + 30 轮单步）**：跳过自然语言解析，直接用脚本连续触发 **`S2` 固定四步接口** 与 **`S1` 单步 `PlanRoute`/`MoveToPosture`**，在空载与 `S4` 干扰两种条件下记录 **TTFM**、$T_{Orch}$、$T_{Ability}$、$T_{Local}$ 与 $T_{Act}$。
- **通过判据**：
  - `D2-Fair` 空载全链功能与物理精度与 `L0` 100% 对齐；
  - 在同构环境 + `S4` 高干扰下，`D2-Opt1`/`D2-Opt2` 的 **TTFM P99** 与 **$T_{Local}$ P99** 的抗干扰退化比 **DR** 显著低于 `D2-Fair` 和满载 `L0`（理想 **DR < 1.25**）。
- **设计理由**：把大模型云端 TLS/推理波动与本地操作系统+编排开销彻底解耦。既向评委完整呈现真实 AI 接入的体感，又用确定性接口提供毫秒级精准对比依据。

---

### Exp-B：具身长程四阶段搬运综合基准实验（SR / GC / SPL / Avg. Len）
- **目的**：在最核心的完整搬运长链上，用国际具身智能仿真标准指标证明 StarryOS 优化不仅使系统更稳，还切实带来了**更高任务成功率、更直运动轨迹和更强多轮连续执行耐力**。
- **实验设置**：运行 **`S2`（10 轮完整四阶段搬运 = 40 个子任务）** 与 **`S3` 连续链（5 轮连续不重启 2 轮/8 步长链）**，分别在**空载**与 **`S4` 满载干扰** 下测试 `L0`、`D2-Fair` 与 `D2-Opt2`。
- **重点指标**：**SR**（成功率）、**GC**（子目标达成率）、**SPL**（路径长度加权成功率）、**Avg. Len**（连贯链长）、**Place Error**、**Lift & Hold Stability**。
- **通过判据**：
  - 空载时 `D2-Fair` / `D2-Opt2` 的 **SR ≥ 90%**、抬升 ≥ `0.08 m`、放置误差 ≤ `5 mm`、持物稳定 ≥ `1.0 s`（参考 `main@ddfa21f` 已在 2026-12-05 联调下测得 `0.310 m` 抬升与 `3.48 mm` 误差）；
  - `S4` 满载下，**`D2-Opt2` 的 SR ≥ 90%、GC ≥ 0.95、Avg. Len ≥ 7.5/8**，且 **SR 与 SPL 相对空载的退化幅度显著小于满载 `L0` 与 `D2-Fair`**。
- **设计理由**：在系统重负载下，普通 Fair 平台常会在耗时最长的 `grasp-object`（多步连续状态查验）或 `semantic-navigation`（持续位姿反馈）中因状态超时或心跳断链中途报错。`GC` 和 `Avg. Len` 精准暴露在哪一步、第几轮扛不住压力。

---

### Exp-C：原生视觉感知链路（`CaptureRGBD` + `LocateObject`）新鲜度与 `IOC_VISION_CHECK` 门控实验
- **目的**：将原内核中的视觉新鲜度门控（`IOC_VISION_CHECK`）直接嵌入 D2 原生视觉感知到规划/运动执行链之间，证明感知流被阻塞或延迟时不会基于过期图像生成错误机械臂或底盘指令。
- **实验设置**（基于 `S1` 视觉能力 + `S5` 卡顿注入，每组重复 10 轮）：
  - 对照 **4 组**：`L0`（原生 Linux 无内核视觉检查）、`D2-Fair`（StarryOS 无门控）、`D2-Opt2-UserGate`（仅在 Python worker 用普通时钟做用户态检查）、`D2-Opt2-KernelGate`（接入内核 `IOC_VISION_CHECK` + HC/SC 调度保护）。
  - 模拟抓前视觉定位周期，在传输过程中人为将 `CaptureRGBD` 生成并经 `object_perception` 消费的图像时间戳停滞 **2.2 s**（超过 1.5 s 上限），同时施加 `S4` 后台 CPU/内存突发竞争。
- **重点指标**：**P2A**（感知到动作时延）P50/P99、**AoI**（图像年龄）分布及 > 1.5 s 占比、**SAR**（陈旧感知误动率）、`hold` 拦截反应时间、机械臂误规划触发次数。
- **通过判据**：
  - 正常阶段：`D2-Opt2` 经 `BUF_IMPORT` 传递视觉工件及 SC 调度保护后，**P2A P99** 明显低于高负载下的 `D2-Fair`；
  - 停顿注入阶段：`D2-Opt2-KernelGate` 的 **SAR = 0%**，立即拦截过时感知并触发安全静止保持（对比 `D2-Opt2-UserGate` 论证内核态统一可信时钟、强制策略执行与不可篡改审计拒绝计数的系统级安全性价值）。
- **设计理由**：原 `D2` 架构没有独立的视觉伺服闭环脚本，将门控直接落在 `CaptureRGBD → LocateObject → GenerateCandidates/PlanRoute` 交界处，正是让内核安全检查赋能官方语义平台最贴合实际业务的路径。

---

### Exp-D：D2 多进程混合并发下的分级缓冲与加速仲裁消融实验（I2 + I3 + 三态联动）
- **目的**：在同一台 StarryOS Guest 内全栈并发（Pilot + Server + Studio + 7 类 Ability + 伴生干扰）的真实竞争环境中，通过严格的**消融对比**，证明效果提升确实源自自研 **I2（分级缓冲）**、**I3（加速仲裁）** 与 **HI 态模式联动**。
- **实验设置**（在 `D2-Opt2` 下跑 **`S2` 标准搬运** 同时叠加 **`S4` 干扰**，每组 30 轮）：
  - 让高频相机/状态数据走受管 `BUF_IMPORT`/`BUF_CREATE`，将规划类 Task（`PlanRoute`、`GenerateCandidates`）按 HC/AI 提交 `ACC_SUBMIT`，后台并发提交低关键 BE 批处理推理并疯狂申请 1 MiB 缓冲：
  - 对比组：**`D2-Fair`**（无管控）、**`D2-Opt2`（全开）**、**`CS`**（关闭模式向缓冲和加速的联动）、**`CM`**（仅关闭过载期间拒收 BE 新缓冲）、**`CA`**（将加速队列从 `(task_class, deadline_ns, id)` 退化为纯 **FIFO**）。
- **重点指标**：高关键规划 **AI-DHR**（≥ 99%）、**HC** 控制缓冲分配成功率（= 100%）、过载窗口内 `EDQUOT` 门控拒绝计数、`MODE` 切换次数与 HI 态驻留占比、恢复 `LO` 后低关键服务与 Studio 网页是否恢复正常响应。
- **通过判据**：
  - `D2-Opt2` 相比 `CS` 与 `CM`，过载窗口内后台 BE 内存峰值严格受限于配额、HC 控制路径唤醒延迟 P99 置信区间显著收敛；
  - `D2-Opt2` 相比 `CA`，高关键 **AI-DHR ≥ 99%** 且未造成运动规划任务超时（排除“一刀切永久饿死后台”的退化解，验证恢复窗口后 Studio 页面及 BE 任务重获放行）。
- **设计理由**：此前单测里静态缓冲只申请一次导致 `CM` 区分度不够；在 D2 真实平台中，`CaptureRGBD` 会持续在工件目录生成图像，Studio 会持续向网关和 Server 请求静态与快照内存，配合 `S4` 突发内存申请即可完整激发三模块真实协同保护效应。

---

### Exp-E：高干扰下闭环节拍与机器人物理运动平滑度实验（RMS Jerk / 误差 / 唤醒抖动）
- **目的**：把操作系统内核调度指标（唤醒延迟 P99、MR、Jitter）直接翻译为物理仿真域公认的运动控制品质指标（加加速度 **RMS Jerk**、追踪与放置误差），证明“OS 优化让仿真机器人动得更稳更准”。
- **实验设置**：
  - 在 **`S4` 高干扰** 下交替运行 **`S2` 固定参数空载导航与携物导航**（各 10 轮）及 **`S1` `MoveToPosture` 单关节连续定位**（30 轮），对比 `L0`（满载）、`D2-Fair`（满载）与 `D2-Opt1`/`D2-Opt2`（满载）。
  - 宿主机评测脚本以 20–50 Hz 高频采集 MuJoCo 快照记录机器人位姿轨迹 `[t_ns, x, y, z, yaw]`，Guest 内同步采集 `/dev/embodied` 中控制与运动线程每次周期循环的 `start_ns`、`finish_ns`、`exec_ns`（符合 **CSV v1** 规范）。
- **重点指标**：**RMS Jerk**、**Nav / Place Error**、底盘/末端到达目标时的超调量、控制线程唤醒延迟 `J` 的 **P99** 与周期 **Jitter**、截止期违约率 **MR**。
- **通过判据**：`S4` 满载竞争下，`D2-Opt1`/`D2-Opt2` 的控制线程唤醒延迟 P99 较 `D2-Fair` 显著下降且 95% **bootstrap 置信区间**（对样本有放回重采样估算的统计区间）不重叠；反映到 MuJoCo 物理层，其轨迹 **RMS Jerk** 与 **Nav Error** 方差明显低于满载 `L0` 与 `D2-Fair`。
- **设计理由**：没有高频物理平滑度指标，OS 优化往往停留在系统层自说自话；通过 `RMS Jerk`，评委能一眼从底盘速度平滑曲线看出调度抖动对机器人真实物理运动带来的伤害与修复成效。

---

### Exp-F：端到端异常安全、断线恢复幂等与契约护栏对比实验
- **目的**：对比全栈在遭遇突发中断、网络断连、视觉异常和错误人机指令时的鲁棒性与安全底线。
- **实验设置**：执行 **`S5` 全部 4 类异常测试**（每类 ≥ 10 次），对比 **`L0`** 与 **`D2-Opt2`**（含 `paired-pilot-checkpoint.patch` 与 `/dev/embodied` 安全门控）。
- **重点指标与通过判据**：
  1. **途中急停（F1）**：**Safe-Stop Rate = 100%**，触发 `hold` 后滑行距离 < 5 mm；
  2. **Pilot 断线重连（F2）**：恢复后 **Duplicate Violations = 0**，原 `execution.id` 继续完成并准确同步场景地图 Checkpoint；
  3. **视觉卡顿（F3）**：`D2-Opt2` 触发内核 `IOC_VISION_CHECK` 拒绝，**SAR = 0%**（显著优于无内核统一门控的 `L0` 默认路径）；
  4. **含糊语义与非法输入（F4）**：100% 收敛至澄清对话或由 Pydantic 在执行前拦截，零物理越界动作。
- **设计理由**：2026-12-05 实测已经验证了 Pilot 断线重连 `rows=1` 与执行中断回执的可行性，本实验将其系统化为量化判据并补充刹停滑行物理测量。

---

## 4. 原生 Linux vs StarryOS D2 持续优化演进总览表（实测对齐与目标模板）

下表中标注 **`【已有实测】`** 的全部数字均直接来自仓库 `docs/模块接入与验收.md`、`docs/evidence/module-acceptance-20261205.json` 与 `docs/runtime-baseline.md`；其余为按本方案推进 `D2-Fair` → `D2-Opt2` 阶段的采集对照目标：

| 评估维度与专业指标 | `L0` 原生 Linux 基线<br/>(空载 / `S4` 满载) | `D2-Fair` 全栈 Guest 原生<br/>(无 `/dev/embodied`) | `D2-Opt1 / Opt2` 开启 OS 优化<br/>(接入 `/dev/embodied` 全联动) | `D2-Board` 同算力对比<br/>(同 QEMU 核数或实机) |
| --- | --- | --- | --- | --- |
| **NL→AI 输出** $T_{NL\to AI}$ & Token | 原生直连 `api.deepseek.com` | 经 `deepseek-nginx` 已验证 Guest TLS 连通与 11 次调用 **82,510** tokens、触发含糊澄清（2026-12-05 联调参考） | 同云端 LLM，系统加载期响应更稳 | 与 `L0` 持平 |
| **全链路 4 步搬运 SR & GC** (`S2`/`S3`) | 空载高 / 满载易退化 | 单核 WHPX 7 类 Worker 均已 `Running` 且 5/7 Task 通过；2026-12-05 联调基线已达 4/4 `completed`，全栈空载目标 **SR ≥ 90%**（待补齐 `GenerateCandidates` / `MoveToPosture`） | **`S4` 满载下 SR ≥ 90%, GC ≥ 0.95**，显著稳于 `D2-Fair` | 满载 `SR` 与 `SPL` 正面超越 `L0` |
| **抓放物理误差 & 稳定性** (`Lift / Place / Hold`) | 同原版物理基线 | 2026-12-05 联调基线参考：抬升 **0.310 m**，283/289 样本双爪持物，携物误差 **0.0100 m**，放置误差 **3.48 mm**，稳定 **1.64 s** / DeepSeek **10.47 s**；全栈迁入 Guest 时保持误差 ≤ 5 mm | `S4` 满载下 `Place Error` 方差与 **RMS Jerk** 显著收窄 | 满载物理控制平滑度优于 `L0` |
| **本地编排耗时 / 唤醒 P99 & DR** | 物理机空载快，但满载 `Fair` 易出长尾 | 纯软件 TCG 冷启动登录 97–165 s，Chrome 收齐 12,039,988 B GLB 且 WebGL2 绘制 560→1304 `【已有实测】`；无调度保护时满载易触发 `SYN queue overflow!` 与心跳长尾 | 独立底层内核实验已证唤醒 P99 降 **76.38%**、Jitter 降 **84.03%** `【已有底层实测】`；平台级目标满载 **DR < 1.25** | 同底座高干扰下 **$T_{Local}$ P99 低于 `L0`** |
| **多任务 AI 按期率 AI-DHR & 内存隔离** | 无关键性排序与跨进程配额隔离 | 无关键性加速排队与跨进程缓冲隔离，`GenerateCandidates` 等重型任务易被后台拖至超时 | 独立内核实验已证单槽 HC 响应降 **32.48%**（779.56→526.37 ms）且 4 次 1 MiB 突发由 `EDQUOT` 隔离 `【已有底层实测】`；平台目标 **AI-DHR ≥ 99%, HC 缓冲 100%** | 并发多任务下明显优于 `L0` FIFO/malloc |
| **视觉感知安全 SAR & 断线重连** | 无内核统一年龄门控 | Pilot 断线重连 **0 重复**（`rows=1`）、中止命令获仿真确认 `succeeded`（2026-12-05 联调参考）；待补齐全栈异常测试基线 | `IOC_VISION_CHECK` 启用后 **SAR = 0%**、急停滑行 < 5 mm、0 重复 | 具备内核级强制安全性保证 |

> **核心汇报边界声明（严格遵循实证原则）**：
> 1. **`D2-Fair` 全栈门槛说明**：当前 `main@ddfa21f` 已将 Studio、Server、Pilot、Skill Worker 与 7 类 Worker 主体迁入 StarryOS Guest，且在 2026-12-05 通过了混合联调下的 4 步搬运（AbilityFramework 暂放 Host）；但在开启 OS 创新对比前，需先修复 Guest 原生 `GenerateCandidates`/`MoveToPosture` 超时与双核 COW panic，确保对比均在纯净全栈 `D2-Fair` 上展开。
> 2. **底层基准与上层平台口径分离**：`runtime-baseline.md` 中的调度/缓冲/加速 3 组改善数据目前来自脱离 Semantic 平台的独立 C 负载（SMP=4 QEMU），正式归因于具身智能平台之前，**必须完成 Stage 4 真实进程接线并跑出 `D2-Fair` vs `D2-Opt2` 数据**。
> 3. **虚拟化算力差异**：只要 StarryOS 仍运行于无 KVM 的 QEMU TCG 软仿真环境而 `L0` 运行于物理机，**绝不用空载绝对耗时硬碰硬比快慢**，统一采用抗干扰退化比 **DR** 及 `D2-Fair → D2-Opt2` 同底座增益说明有效性；若要正面对比绝对耗时，必须切换为 **`D2-Board`**（同配置 QEMU 或同物理机）。

---

## 5. D2 测量埋点、Stage 4 接入切入点与代码前置清单

### 5.1 需轻量补充的 D2 测量埋点（`★` 指标采集方案）

为不侵入核心业务逻辑，建议仅在宿主机外部评测脚本（如扩展 `verify_platform.py` 新增 `--stage bench` 模式）及轻量只读钩子中采集以下 4 项数据：
1. **TTFM 与 MuJoCo 高频轨迹序列（`trajectory.jsonl`）**：在发送 `skill-executions` HTTP 202 请求瞬间记录本地单调时钟 `t_submit`，同时启动独立线程以 20–50 Hz 轮询 Host MuJoCo 的 `/api/v1/scene-instances/{id}/snapshot`，记录 `[t_ns, x, y, z, yaw, gripper_state]`。离线即可一次算出 **TTFM**、轨迹实际路长 $p_i$（用于 **SPL**）以及三阶导数 **RMS Jerk**。
2. **`NL→AI` 分段与 TTFT 打点**：从 `GET /api/v1/projects/{id}/runs` 的 Trace 记录与 `deepseek-nginx.conf` 代理日志（可补充记录上游响应首包时间 `$upstream_response_time` 与首字节时间）直接提取模型响应与审批间隔。
3. **`CaptureRGBD` / `LocateObject` 视觉 AoI 序列**：在 `r1pro_abilities` 生成/消费视觉工件时写一条轻量 JSONL 记录（`frame_id`, `captured_ns`, `checked_ns`, `kernel_allowed`, `dispatch_ns`），供 `Exp-C` 直接计算 **AoI** 与 **SAR**。
4. **Guest 内核观测面定期快照**：实验前中后通过串口读取 Guest 的 `cat /dev/embodied`，自动归档 `mode_switches`、`jobs_over_suppressed`、`buffer_quota_rejects` 和 **CLI/CSV** 周期采样文件。

### 5.2 运行前必须完成的代码前置清单（基于 `ddfa21f` 审计确认）

以下阻塞若不先解决，无法将实验顺利推进至纯净全栈 `D2-Fair` 与终局 `D2-Opt2`：

| 优先级 | 前置问题（`ddfa21f` 代码实态） | 涉及位置 | 阻塞的实验与版本 |
| --- | --- | --- | --- |
| **P1** | Guest 原生 `AbilityFramework` 中 **`GenerateCandidates` 与 `MoveToPosture` 状态查询超时**（`socket.recv_into` 阻塞，并发报 `SYN queue overflow!`，缺少 `/proc/<pid>/syscall` 等调试面） | Guest 网络栈 / C++ `AbilityFramework` / `r1pro_abilities`（见 `模块接入与验收.md`） | 直接阻塞 **`D2-Fair`** 与全栈 Guest `Exp-B`/`Exp-E` |
| **P2** | 双核隔离加载重型 Python 栈时触发内核 **`CowBackend::index_new_frame` 读 `0x1` 页错误 panic** | StarryOS 内存管理子系统（目前仅单核 WHPX 绕过此崩溃） | 阻塞多核 Guest（`--smp 2` / `--smp 4`）下开启真实并发测试 **`Exp-D` / `S4`** |
| **P3** | Server 自动拉起**受管 Robot 实例（Managed Deployment）** 尚未通过验收（目前依赖独立配对 Pilot）；Guest 直连 DeepSeek 仍存在 TLS 握手超时 | `semantic-robot-instance` / Pilot 启动链路；`deepseek-nginx.conf` | 影响正式产品化一键运行验收 |
| **P4** | **Stage 4 接线空白**：Semantic Server、Pilot 与 `r1pro_abilities` 尚无任何代码调用 `/dev/embodied` 或 `libembodied`，且 `democtl.sh` 默认未开启 `starry-kernel/embodied` | `platform/` 与 `source/tgoskits/apps/starry/embodied-runtime/libembodied/` | 直接阻塞 **`D2-Opt1`**、**`D2-Opt2`** 与所有 OS 创新对照实验 |
| **P5** | 内核遗留限制：**`accel` 32 槽位进入终态永不释放**（跑满 32 个作业即永久返回 `EDQUOT`）；**`sched/mode.rs` 全局静态 `MODE` 无复位接口** | `accel/{mod,software,queue}.rs`、`sched/mode.rs` | 阻塞长程连续链 **`Avg. Len`** 与连续多轮 `Exp-D`（不重启则会受前轮 HI 残留污染） |
| **P6** | 上游 **`ax-task`** 多核下 **`SCHED_DEADLINE` 强制要求亲和性覆盖全部在线 CPU**，无法同时对单核绑核；且若需跨机对照时 Host 产出的视觉工件路径 Guest 无法直接解析 | `ax-task` 调度组件；跨机工件共享目录 | 影响多核下绑定特定核测试与跨机对比时的视觉工件回传 |

### 5.3 统计检验与可复现规范

- **样本规模**：端到端整箱搬运（`S2`/`S3`）每组 ≥ **10 轮独立运行**（40 个子任务）；单步 Ability 调用与周期循环控制（`Exp-A` 单步、`Exp-D`、`Exp-E`）每组 ≥ **30 轮独立运行**（或 ≥ 1,000 个周期作业支撑 P99 统计）。
- **统计方法**：由于系统时延与物理误差呈右偏长尾分布，统一报告**中位数（P50）、P99 及 bootstrap 95% 置信区间**；组间分布差异使用非参数 **Mann-Whitney U 检验**，成功率/违约数小样本对比使用 **Fisher 精确检验**（双侧 **`p` 值** < 0.05 判定显著，即偶然发生该差异的概率低于 5%），并附非参数效应量 **Cliff's δ**（取值 −1 到 +1，量化实际工程差异大小）。
- **公平控制与留证红线**：各对照版本按固定随机种子**交替顺序执行**（消除宿主机周期性负载漂移）；每轮测试前重置 MuJoCo 场景（核对 `generation` 递增）并确认 StarryOS 回到 `LO` 态；完整保留包含全部失败/超时在内的原始 JSON/JSONL 与 `serial.log` 日志，严禁事后调松阈值或剔除异常点。

---

## 6. 建议执行优先级（从当前 `ddfa21f` 到比赛最终交付）

| 阶段 | 核心执行动作 | 直接产出什么强对比结论 |
| --- | --- | --- |
| **阶段一（完成全栈 `D2-Fair` 收口与迁移基线对比）** | 集中排查并修复 Guest 原生 `GenerateCandidates` / `MoveToPosture` 超时与 `SYN queue overflow!`，修复双核 `CowBackend::index_new_frame` panic 并补全受管部署；补充高频 MuJoCo 轨迹采集脚本后，运行 **`L0` vs `D2-Fair`**（空载 + 异常基线） | 产出第一组纯净全栈对比：**除 MuJoCo 仿真器外 100% 平台组件全部运行于 StarryOS Guest 内**，其搬运成功率、抬升高度、毫米级放置精度、轨迹平滑度 SPL/RMS Jerk 与 AI 规划能力完整对齐原生 Linux。 |
| **阶段二（注入 I1 混合关键性调度：`D2-Opt1`）** | 完成 `PLAN.md` Stage 4 第一阶段接线，用 `libembodied` / Python ctypes 将 `r1pro_abilities` 控制与感知线程注册为 HC/SC 接入 EDF/CBS 与模式机，在高干扰下跑 **`D2-Fair` vs `D2-Opt1`** | 证明**在同一个完整迁移后的 StarryOS 平台上**，仅开启内核混合关键性调度即可大幅压低控制唤醒延迟 P99 与机械运动抖动。 |
| **阶段三（全栈联动 `D2-Opt2` 与同构决战 `D2-Board`）** | 修复 `accel` 32 槽泄漏与模式复位，接入 `BUF_*`、`ACC_*` 与 `IOC_VISION_CHECK`，在同架构下用 **`S1`–`S5`** 连跑 **`L0` vs `D2-Fair` vs `D2-Opt2`（+ 消融 `CS/CM/CA`）** | 获得比赛最具说服力的终极证据链：**高并发/重干扰下，`D2-Opt2` 在 P2A P99、AI-DHR、抗干扰退化比 DR、轨迹 RMS Jerk、长程链长 Avg. Len 与安全 SAR 指标上全面压制普通调度 `D2-Fair` 与满载原生 Linux `L0`**。 |
