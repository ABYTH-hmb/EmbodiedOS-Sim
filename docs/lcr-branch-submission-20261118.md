# lcr 分支提交与验收说明（2026-11-18）

本次将已完成的 guest（运行在 StarryOS 内的用户程序）负载、原生调度基线及 G0 基座验证提交给 hmb 验收。提交目标为 `ABYTH-hmb/EmbodiedOS-Sim` 的 `lcr` 分支；集成由 hmb 按 PLAN.md 的流程执行。

## 修改范围与提交对应关系

本次同步以远端 `c8dfad1` 为基线，保留以下五次功能提交及各阶段报告：

| 提交 | 实际修改 | 目的与对应报告 |
| --- | --- | --- |
| `2c0f383` | 增加周期 Controller，记录释放、开始、完成与线程 CPU 时间，处理错过周期、过载及错误退出。 | 建立可测量的控制负载基线；[Controller 报告](lcr-controller-report-20261116.md)。 |
| `aae4857` | 增加 wl-runner，通过 fork/exec 启动独立 Sensor 与 Perception；传递文件描述符、统一 READY/GO 启动和共同 epoch，并有界停止、回收。 | 验证 guest 多进程与共享对象生命周期；[runner 报告](lcr-runner-report-20261116.md)。 |
| `5aff0d4` | 增加有界 SPSC ring、空满/回绕/丢新帧、Sensor→Perception 数据校验，固定帧 CSV v1 与校验导出。 | 建立确定的数据通路和可分析输出；[SPSC 报告](lcr-spsc-report-20261117.md)、[xmj 交接清单](lcr-xmj-csv-v1-handoff-20261117.md)。 |
| `287f90e` | 增加有界 Background 工作集与 CPU 工作、pipe 实际复制通路、前台结束后停止与回收、CPU 校准工具。 | 提供干扰负载及复制对照；[Background/pipe 报告](lcr-background-pipe-report-20261117.md)。 |
| `208d383` | 接入原生 sched_setattr/affinity 设置与回读，增加同 HI 画像 A/B、单 CPU 入口、rootfs 安装验证、最小 embodied feature 和 G0/数据校验器。 | 形成可以复现和验收的运行入口；[原生 A/B 报告](lcr-native-ab-report-20261118.md)、[rootfs/G0 报告](lcr-rootfs-g0-report-20261118.md)。 |

代码主要位于 `source/tgoskits/apps/starry/embodied-runtime/`；测试接入位于 `test-suit/starryos/qemu/system/embodied-runtime/` 及新增的 `test-suit/starryos/embodied-baseline/`（均相对 `source/tgoskits/`）。五个生产程序为 wl-runner、wl-sensor、wl-perception、wl-controller、wl-background。测试夹具由测试入口独立安装。

内核改动限于已获用户明确允许的最小 `embodied` feature：两个 Cargo.toml 的声明/透传，以及 root.rs、pseudofs/dev/mod.rs 的条件编译和设备注册。默认关闭；启用后保留既有只读设备 ABI。未改 `components/ax-task/` 的 EDF/CBS、带宽准入算法，未实现受管配额、代际句柄或 AI job lease。

## A/B 与预算口径

- A：四角色为 Fair（普通公平调度），payload 走 pipe 复制。
- B：Controller 与必要的 Perception 使用原生 SCHED_DEADLINE，runtime 为 C_HI=2 ms，deadline=period=10 ms；Sensor、Background 保持 Fair，payload 走 memfd 共享 ring。
- 两组固定相同 CPU、Controller 目标工作 1 ms/周期 10 ms/100 个计划点、Background、帧数量与队列容量。A 记录相同 C_HI 画像，但 Fair 本身不提供 Deadline 预约。B 仍是原生未受管线程，CSV 不伪装为已注册 Embodied。
- 上游 root-domain 准入要求 Deadline affinity 覆盖全部在线 CPU。正向 A/B 明确使用单 CPU 构建和 `-smp 1`；原四 CPU 配置用于验证单核绑定 B 被拒绝、未 GO 且全部回收。不同拓扑的 A/B 不混比。

## 验证记录与可得结论

此前在 WSL Ubuntu / RISC-V64 QEMU 完成以下验证；完整环境、原始日志和复现命令见两份 2026-11-18 报告：

1. Ubuntu 主机共 23 个测试方法：Controller 7、runner 5、SPSC/CSV 2、loads 5、native 2、A/B 校验器 1、G0 校验器 1。
2. 三种实际 guest 配置通过：单 CPU feature off、单 CPU feature on、原四 CPU feature off。每次启动执行 23 个内部场景、4 项合同检查及 feature 证明；不是全仓库全部用例回归。
3. 单 CPU off/on 中各有 A/B 各一轮；配置、源码身份、调度策略、亲和性和 HI 预算回读均经校验。四 CPU 的 B 在启动 barrier 前拒绝，四个子进程全部回收。
4. G0 四项证据通过：串口启动与定向用例、测试发现清单、原生 A/B、feature 开关回归。rootfs 验证五个程序可执行，关闭时设备不存在，开启时只读 GET_VERSION/GET_INFO 返回长度与 ABI 版本正确。
5. RISC-V 受影响软件包 feature off/on 的定向 Clippy 通过；完整跨架构 `cargo xtask clippy` 矩阵首项因缺少 `aarch64-linux-musl-gcc` 未完成，不能宣称全矩阵通过。Rust 修改文件的定向格式检查通过，未改动子模块原有格式差异。

2026-11-18 推送准备时再次执行上述 23 个主机测试方法（其中数据校验器使用已留存的真实 guest 日志），单独保留本机 `build/logs/lcr-push-*-20261118.log`。本次新增仅为本说明文档，无生产代码变更；不重新执行 QEMU 构建来生成重复性能样本。

主要单 CPU feature off 一轮结果：A/B 各执行 100 个 Controller job、32 帧，均无跳过/迟到/丢帧，四个子进程正常回收。A 的响应 P99 为 5.0026 ms，B 为 1.6198 ms。这说明当前基线和测量链路能够运行；单轮同时改变调度与传输，不能据此单独归因调度收益，也不构成统计显著性或硬实时保证。

## 未完成项与集成注意

- 默认 1 ms CPU 工作仍有样本超出 10% 误差；严格校准返回 3，报告保留失败事实。G0 四项通过不等于 CPU 精度要求或整个 P0 全部完成。
- 正式实验每配置至少 10 次独立 run、随机化组序、C 及消融实验仍待后续完成；off/on 的两轮不混为独立性能重复。
- Controller 尚未读取 Perception 摘要；没有混合关键性模式切换、受管 buffer 配额、代际句柄或 job lease 全链路。
- 私有共享布局为 WL04，五个程序必须统一重建。运行入口应使用 run_guest.py，保证源码身份、缓存指纹、CPU 拓扑与 feature 期待一致。
- 请 hmb 重点确认最小 feature 与主线开关补丁的整合、单 CPU 基线拓扑，以及后续受管接口的边界；请 xmj 按 CSV v1 交接清单确认字段、分母、元数据与分析口径。本次未代表其确认，也未自动发送消息。

## 数据与交付边界

遵循 PLAN.md §5：原始实验 CSV、QEMU 日志、镜像与二进制不进入 git，只进入本机验收材料包。详细报告、复现步骤、源码和验证工具进入 git。

功能验收材料包为 `EmbodiedOS-Sim_lcr_原生AB与rootfs_G0_验收材料包_20261118.zip`，SHA-256 为 `b35c8dbd80f2bab13f0232f5c3fa2b5cef86fb7b677bc6dcb84948edfe671918`；该包中的 candidate commit 为 `208d383`，`pushed=false` 记录的是打包当时状态。之后的本说明提交只补充验收交接，不修改包内生产源码或原始测量。

生产源码聚合 SHA-256：`e5040e02cab76523de7a526269d1e550483c26c35ed8a8a149f9f8de7c19a3b1`。

## 术语

- guest / rootfs：被 QEMU 启动的 StarryOS 环境 / 其根文件系统。
- SPSC：Single Producer Single Consumer，单生产者单消费者队列。
- fd / fork / exec / barrier：文件描述符 / 创建子进程 / 执行新程序 / 等待全部就绪后统一放行的屏障。
- affinity / sched_setattr：CPU 亲和性 / 设置调度属性的系统调用。
- C_HI：高关键性预算画像中的 CPU 执行时间额度；本阶段 B 将其传给原生 Deadline runtime。
- EDF / CBS：Earliest Deadline First，最早截止期优先 / Constant Bandwidth Server，恒定带宽服务器；上游已有调度机制。
- CSV / ABI / G0：逗号分隔数据文件 / 应用二进制接口 / 项目定义的基座可复现门禁。
- P99 / run / lease：99% 样本分位数 / 一次独立运行 / 持有资源期间的租约引用；本阶段未接入 job lease。
