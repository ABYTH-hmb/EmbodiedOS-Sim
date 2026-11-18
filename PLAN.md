# EmbodiedOS 平台—仿真—内核全链路实施计划

更新日期：2026-11-18。内部提交目标为2026-12-19，12月20日作为缓冲。三人每天各投入约3小时。

## 1. 项目目标

第一优先级是跑通真实闭环：Semantic生成并编排任务，QEMU中的EmbodiedOS接收任务和仿真观测、执行感知/控制计算并调用`/dev/embodied`，控制结果返回MuJoCo推动物理仿真，执行状态再返回Semantic。闭环稳定后，再继续调度、共享内存和AI job三项内核创新。

```text
Semantic Studio/Server/Workflow/Pilot
                 │ 任务目标、取消、状态
                 ▼
          Semantic Skill/Adapter
                 │
                 ▼
            Host Gateway
          ┌──────┴────────┐
          │               │
          ▼               ▼
 QEMU Guest Edge Agent   MuJoCo Runtime
          │               │
          │ 观测          │ 场景、传感器、物理步进
          ◄───────────────┘
          │
 Sensor → Perception → Controller → /dev/embodied
          │
          └────控制输出──────────────► MuJoCo Runtime
                                          │
                                   新状态/观测回到guest
```

首次闭环采用“目标移动”场景：Semantic下发目标；MuJoCo提供位置/障碍观测；guest计算速度或轨迹级控制；MuJoCo执行并返回新状态；达到目标后Semantic收到完成结果。若现有MuJoCo Runtime只支持轨迹级接口，就将guest定位为局部规划/轨迹生成层，并在报告中如实说明控制层级。

## 2. 单仓库结构

Semantic和仿真运行时代码纳入同一个比赛仓库，以固定上游版本导入；大型模型、场景资产放Git LFS或由带校验值的脚本下载。

```text
EmbodiedOS-Sim/
├── platform/
│   ├── semantic-framework/        # 完整Semantic-Framework源码及本项目修改
│   ├── mujoco-runtime/            # MuJoCo Runtime源码及适配修改
│   └── versions.lock              # 上游URL、commit、许可证、资产校验值
├── integration/
│   ├── semantic-skill/            # EmbodiedOS Skill/Ability
│   ├── gateway/                   # 任务、观测、动作、结果路由
│   ├── simulation-adapter/        # MuJoCo API与项目协议转换
│   └── protocol/                  # JSON schema、错误码、示例
├── source/tgoskits/               # 完整TGOSKits + StarryOS/EmbodiedOS
│   └── apps/starry/embodied-runtime/
│       ├── edge-agent/            # guest网络代理
│       └── workloads/             # sensor/perception/controller
├── test-suit/                     # 项目级联调测试
├── results/                       # 必要CSV、图表和结果说明
├── PLAN.md
├── GUIDE.md
└── README.md
```

导入建议使用`git subtree`或vendor快照，使普通clone能得到源码。导入时记录上游commit和许可证。不要把另一个仓库的`.git`目录嵌入当前仓库，也不要在依赖尚未核对时直接复制全部Semantic生态仓库；先导入运行闭环所需的Semantic-Framework和MuJoCo Runtime，缺少的Web、Skill SDK或Ability组件再按实际依赖补入`platform/`。

## 3. 四条数据通道

| 通道 | 方向 | 内容 | 首版频率 |
|---|---|---|---|
| Task | Semantic → guest | 目标、任务参数、取消、TTL | 低频，按任务 |
| Observation | MuJoCo → guest | 位姿、距离、障碍或小型传感摘要 | 10Hz起步 |
| Action | guest → MuJoCo | 速度、轨迹点或Runtime支持的控制命令 | 与观测同步 |
| Result/Telemetry | guest → Semantic | 进度、完成、失败、内核模式和统计 | 事件驱动 |

Host Gateway只负责路由、校验、去重和限流，不替guest完成感知、规划或控制。图片等大数据在首版使用小尺寸或摘要，控制消息独立处理。host和guest单调时钟不能直接相减；跨边界传TTL和序号，分别记录host全链路时间与guest内部时间。

## 4. 分工

| 分支 | 负责人 | 全链路职责 | 闭环后内核创新 |
|---|---|---|---|
| `hmb` | hmb | QEMU/StarryOS、guest Edge Agent、协议总契约、`/dev/embodied`接入、集成合并 | 真实Deadline/CBS策略接入、CPU运行时计账、LO/HI联动 |
| `lcr` | lcr | MuJoCo Runtime与simulation-adapter、观测/动作通道、guest Sensor/Controller | memfd共享通路、SPSC ring、生命周期和配额 |
| `xmj` | xmj | Semantic源码导入部署、Skill/Ability、Pilot适配、任务/结果通道 | AI job所有权、终态回收、故障与超时；报告和演示 |

共享协议由hmb维护；MuJoCo API契约由lcr维护；Semantic扩展点由xmj维护。涉及公共协议的修改先提PR，再更新两端。`main`只合入通过对应闭环测试的提交。

## 5. 全链路完成标准

1. Semantic真实任务产生唯一`task_id`，经过Skill和Gateway到达guest。
2. MuJoCo真实场景产生至少位姿和障碍观测，经simulation-adapter到达guest。
3. guest实际运行Sensor/Controller或Perception，调用一次`/dev/embodied`并生成动作。
4. 动作经Gateway交给MuJoCo，场景状态确实改变，多步循环后达到目标或明确失败。
5. 相同`task_id`的进度与最终结果回到Semantic执行记录。
6. 重复任务不重复执行；任务超时、guest断开、MuJoCo断开均返回明确失败或保持状态。
7. 连续5次运行成功，并由另一名成员按README从冷启动复现。

## 6. 每日安排

| 日期 | hmb | lcr | xmj | 当日验收 |
|---|---|---|---|---|
| 11/18 | 核对guest、网络和内核接口 | 核对MuJoCo仓库、API和场景依赖 | 核对Semantic仓库、Pilot/Skill依赖 | 形成仓库/commit/许可证清单 |
| 11/19 | 建`integration/protocol`契约 | 导入MuJoCo Runtime源码 | 导入Semantic源码 | 同仓库可见两套平台源码及版本锁 |
| 11/20 | 启动QEMU并验证guest网络 | 独立启动MuJoCo场景，读状态并发命令 | 独立启动Semantic Server/Pilot | 三套系统分别可运行 |
| 11/21 | guest最小Edge Agent收发消息 | simulation-adapter最小状态查询 | Gateway最小任务监听 | 三组件单独测试通过 |
| 11/22 | Edge Agent调用`/dev/embodied` | MuJoCo观测转项目协议 | Semantic Skill可被发现 | 每端产生可验证输出 |
| 11/23 | guest接收观测并返回固定动作 | 动作驱动MuJoCo一步 | Skill→Gateway任务下发 | 任务通道和仿真通道分别打通 |
| 11/24 | guest运行Controller计算动作 | 连续step与观测回传 | Gateway路由task/result | guest↔MuJoCo闭环 |
| 11/25 | guest上报进度/完成 | 目标到达判定与异常状态 | Semantic接收任务结果 | Semantic任务到guest的单次闭环 |
| 11/26 | 统一四类消息关联 | 场景重置和确定性初值 | Pilot取消/失败映射 | 首次平台—仿真—内核多步闭环 |
| 11/27 | 断线和TTL处理 | MuJoCo断线/慢响应测试 | 重复task_id与取消测试 | 三类故障有明确结果 |
| 11/28 | 一键启动和集成修复 | 固定演示场景 | 录制初版演示 | 连续5次成功 |
| 11/29 | 由他人复现guest | 由他人复现仿真 | 由他人复现Semantic | G1：两人独立复现全链路 |
| 11/30 | 真实调度接入失败测试 | 真实共享通路失败测试 | AI所有权/回收失败测试 | 三项创新基于闭环定义测试 |
| 12/01 | Deadline/CBS接入 | memfd/SPSC实现 | AI job回收与owner | 专项测试通过 |
| 12/02 | CPU runtime计账 | 映射/在途引用和释放 | 超时/取消/故障 | 资源与退出边界通过 |
| 12/03 | LO/HI驱动降级策略 | 观测缓冲压力测试 | AI队列联动 | 过载行为可观察 |
| 12/04 | 调度A/B/C | 数据通路A/B/C | AI仲裁A/B/C | 首组对照数据 |
| 12/05 | 修复与审查 | 修复与审查 | 全链路回归 | G2：创新不破坏闭环 |
| 12/06 | 调度并发和退出 | buffer并发和退出 | accel并发和退出 | 无未解释panic/泄漏 |
| 12/07 | 集成 | 集成 | 平台回归 | 固定候选版本 |
| 12/08 | 内核回归 | 仿真回归 | Semantic回归 | 关键测试全过 |
| 12/09 | 冷启动复现 | 冷启动复现 | 冷启动复现 | README可操作 |
| 12/10 | 功能冻结并打标签 | 完成专项测试 | 完成端到端测试 | G3：冻结候选版本 |
| 12/11 | 调度正式实验 | buffer正式实验 | AI/全链路实验 | 保存原始CSV |
| 12/12 | 独立重复运行 | 独立重复运行 | 汇总图表 | 结果可重复 |
| 12/13 | 解释调度收益和代价 | 解释数据通路收益和代价 | 解释平台/AI结果 | 结论与代码一致 |
| 12/14 | 数据核查 | 数据核查 | 数据与图表冻结 | G4：数据冻结 |
| 12/15 | 内核报告 | 仿真/负载报告 | 平台/架构报告 | 报告初稿 |
| 12/16 | 答辩技术主线 | 数据复核 | PPT与视频 | 初版材料完成 |
| 12/17 | 干净构建 | 独立演示 | 模拟答辩 | 候选提交包 |
| 12/18 | 最终标签和源码清单 | 测试复核 | 报告/视频/链接复核 | 提交包冻结 |
| 12/19 | 上传 | 下载回验 | 保存回执 | 正式提交 |
| 12/20 | 平台异常处理 | 备用支持 | 备用支持 | 确认提交状态 |

## 7. 止损规则

- 11月20日任一平台不能独立启动：三人集中处理该平台，暂停功能开发。
- 11月24日guest与MuJoCo不能多步交互：先使用Runtime已支持的轨迹级命令缩小动作集合。
- 11月26日Semantic扩展不通：优先修改本仓库中的Semantic Skill/Pilot适配，保留直接Gateway测试作为诊断，不能把诊断脚本当成最终闭环。
- 11月29日仍不能稳定复现：停止所有内核创新扩展，集中修复平台闭环。
- 12月5日某项创新威胁闭环稳定：回退该增强到最近通过全链路的提交，并在报告中列为未完成。
