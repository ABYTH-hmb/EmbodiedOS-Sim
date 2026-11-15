# 总体架构与数据流

> 对应实施方案 §3。本文件是设计文档：描述的是**目标架构**，未实现部分标 [N]。
> 源码事实基准：TGOSKits `dev@3686ff71`（见 `source/UPSTREAM_COMMIT.txt`）。

## 1. 三层架构

```text
Linux host（虚拟机 101，Ubuntu 22.04）
  Semantic Server / Leader / Workflow / Robot Agent / 外部 LLM
            |
  现有 Pilot + Python Skill Worker（不修改其内核，只加适配）
            |
  [N] tools/embodied/bridge：动作白名单、校验、记录/回放、协议转换
            | TCP；控制消息小包，批量数据另行限流
============|================================================
QEMU RISC-V64 virt guest
  [N] Edge Agent（用户态，只传目标和资源请求，不生成调度权力）
       |                  |                 |
  Sensor producer --> Perception --> Controller（周期控制）
       | 共享 ring        | 推理请求         | 心跳/完成
       +------------------+-----------------+
                          |
  StarryOS + [N] Embodied Manager（内核）
    画像/准入/LO-HI    缓冲区配额/生命期    AI job 仲裁/取消
             \             |              /
       已有 ax-task EDF/CBS、MM、VFS、网络、定时器、等待机制
                          |
       CPU / RAM / 虚拟中断时钟 / VirtIO 等虚拟设备
       AI 后端：软件 CPU worker 或定时完成模型
```

## 2. 职责边界（防止把工作做错层）

1. Semantic 输出离散任务目标（如"抓取目标 A、搬运到 B"）。LLM 不参与 100 Hz 控制环，不直接设内核关键性。
2. host bridge 校验动作、记录 trace，把规范化目标发给 guest。MuJoCo 与 LLM 留在 host；**用于证明内核创新的感知、局部计算和控制负载必须实际运行在 guest**。
3. guest Sensor/Perception/Controller 在本地形成可重复的数据处理闭环；断网时 Controller 按本地策略运行或进入保持状态。
4. 内核根据授权的任务类别、预算和配额实施准入与管理，导出统计。内核只看到身份、预算、对象和请求，不理解"红色箱子"的语义。
5. guest 反馈执行结果、超时、丢帧和降级事件；host 可重新规划，但不可通过重试绕过内核配额。

## 3. 内核新增模块树 [N]（全部位于 vendor 树内）

```text
source/tgoskits/os/StarryOS/kernel/src/embodied/
├── mod.rs                                   初始化、统一入口
├── abi.rs                                   固定宽度 UAPI、版本与命令校验
├── manager.rs                               注册表、所有权、配额、事件串行化
├── stats.rs                                 快照、计数、有限 trace
├── sched/
│   ├── profile.rs                           HC/SC/AI/BE、预算与绑定
│   ├── admission.rs                         受管 CPU、HI 预留校验
│   ├── mode.rs                              LO/HI 与恢复状态机
│   └── accounting.rs                        周期、执行量、违约事件
├── buffer/
│   ├── object.rs                            文件/映射/在途引用生命周期
│   ├── pool.rs                              预分配池
│   └── policy.rs                            分类、配额与释放规则
└── accel/
    ├── job.rs                               状态机、句柄、依赖
    ├── queue.rs                             关键性、deadline、稳定排序
    ├── backend.rs                           软件与设备后端契约
    └── software.rs                          定时模型/CPU 模式
```

外围落点：

| 路径 [N] | 作用 |
|---|---|
| `pseudofs/dev/embodied.rs` | `/dev/embodied` 控制面（`DeviceOps::ioctl`，命令见方案 §9.1） |
| `apps/starry/embodied-runtime/` | Edge Agent、样例负载与启动配置 |
| `test-suit/starryos/qemu/system/embodied-{sched,buffer,accel,e2e}/` | 四组 C11 集成测试 |
| 仓库根 `tools/embodied/{bridge,replay,analyze}` | host 侧桥接、回放、分析 |

修改的上游文件 [M]（第一版全部清单见方案 §5.3）：`root.rs`（feature 门控注册）、`task/{thread,scheduler_task,ops}.rs`、`pseudofs/dev/mod.rs`、`syscall/task/schedule.rs`、`test-suit/.../build-...toml`。**不重写** EDF 队列、memfd、KPU 驱动（上游已有，重写会导致创新归因失败）。

## 4. 实验参数初值（校准起点，不是实测值）

| 角色 | 类别 | T / D | LO 预算 | HI/预留预算 | 实现方式 |
|---|---|---|---|---|---|
| Controller | HC | 10 ms / 10 ms | 1 ms | 2 ms | Deadline，周期计算 |
| IMU 摘要 | SC | 10 ms / 10 ms | 0.5 ms | 1 ms | Deadline |
| Image Perception | AI | 50 ms / 50 ms | 实测量 | 有界 CPU/job 配额 | Fair worker + AI 队列 |
| Planner/Logger | BE | 异步 | — | 有界请求和内存 | Fair，制造背景负载 |

约束：第一版 `D=T`、单受管 CPU、按 `Σ(C_HI/T) <= U_cap`（先取 0.60）做 HI 预留；这是**保守预留 + 过载降级**方案，不是 EDF-VD/AMC 的完整实现。
