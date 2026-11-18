# EmbodiedOS-Sim 三阶段实施计划

更新日期：2026-11-18

区域赛截止：2026-12-20（内部冻结：12月19日）

团队：hmb、lcr、xmj，每人每天约3小时

## 1. 总目标

项目严格按三阶段推进：先跑通 Semantic—StarryOS—MuJoCo 全链路基线；再加入可测量的操作系统内核创新；最后适配边缘计算硬件。前一阶段未验收，不扩展后一阶段。

```text
Semantic Studio/Server
 → Pilot → EmbodiedOS Skill → EmbodiedOS Ability
 → Guest Bridge → QEMU/StarryOS Guest
 → 控制、感知或AI工作负载 → /dev/embodied
 → Guest Bridge → Semantic MuJoCo Runtime API
 → plugin-mujoco → MuJoCo
 → Robot State/Sensor Frame → Guest → Result/Feedback → Semantic
```

Pilot和Simulation Runtime沿用Semantic现有机制；Skill、Ability、Guest Bridge和Guest工作负载由本项目新增。StarryOS必须参与实际计算，不能只转发消息。

## 2. 阶段一：全流程基线

时间：11月18日—11月30日。暂不修改内核调度策略，先完成“目标移动”最小闭环。

1. 固定Semantic-Framework、plugin-mujoco、TGOSKits/StarryOS版本和许可证。
2. 独立启动Semantic Server/Pilot、MuJoCo Runtime、QEMU/StarryOS。
3. 编写EmbodiedOS Skill：接收目标、发出声明过的Action、等待反馈并返回结果。
4. 编写EmbodiedOS Ability：接收Action并与StarryOS Guest通信。
5. 建立Guest Bridge：传输Task、Observation、Action、Result四类消息。
6. Guest接收目标和机器人状态，运行简单控制程序并至少调用一次`/dev/embodied`。
7. Ability将Guest生成的短轨迹交给Semantic已有MuJoCo Runtime API。
8. MuJoCo执行轨迹；机器人状态/传感器数据回到Guest，形成多步闭环。
9. 达到目标、超时或取消后，把终态和反馈返回Pilot及Semantic界面。
10. 完成一键启动、确定性场景、故障测试和冷启动复现。

验收：Semantic真实发起任务；MuJoCo产生可见动作；StarryOS确实计算动作；同一`task_id`贯穿全链路；连续10次成功率不低于90%；重复、超时、断线和取消均有明确终态。

分工：xmj负责Semantic、Pilot配置、Skill及Ability注册；lcr负责plugin-mujoco、场景、传感器和轨迹接口；hmb负责StarryOS Guest、通信协议、`/dev/embodied`及集成。11月29—30日三人共同验收。

## 3. 阶段二：加入内核创新

时间：12月1日—12月10日。所有实验使用阶段一相同场景、输入和负载，保留feature关闭版本作为基线。

创新主线：

1. 混合关键级任务调度：区分控制、感知、AI推理和后台任务。
2. LO/HI/RECOVERING模式：关键控制任务面临超时风险时压制低关键任务，负载恢复后逐步退出HI模式。
3. 精确运行时间和截止期统计：记录执行时间、超期、模式切换和恢复时间。
4. AI任务管理：按关键级和截止期排序，支持超时、取消、所有权及终态回收。

安排：12月1—3日完成任务画像、接口和计账；12月4—6日完成准入控制及模式切换；12月7—8日接入控制、感知、AI和干扰负载；12月9—10日完成A/B实验并冻结功能。

指标：截止期违约率、端到端P50/P95/P99、过载任务成功率、模式切换/恢复时间、CPU利用率和吞吐量。hmb负责调度与计账；lcr负责仿真负载、干扰场景和实验脚本；xmj负责平台反馈、数据汇总与图表。

## 4. 阶段三：适配边缘硬件

时间：12月11日—12月15日。MuJoCo仍运行在x86_64主机；边缘设备承担StarryOS或Guest Bridge/计算负载，不要求连接真实机器人。

1. 确认设备CPU架构、内存、启动方式和网络。
2. 交叉编译StarryOS及Guest程序，验证串口/网络启动。
3. 将Guest Bridge目标从QEMU地址切换为边缘设备地址，协议保持不变。
4. 验证任务下发、观测回传、动作输出、取消和断线恢复。
5. 对比QEMU与边缘设备的延迟、抖动和资源占用。
6. 若StarryOS不能直接启动，采用“边缘设备运行Bridge，QEMU运行StarryOS”的保底部署，并如实说明边界。

hmb负责构建与设备启动；lcr负责设备—MuJoCo数据链；xmj负责Semantic连接和端到端验证。

## 5. 提交冲刺

- 12月16日：版本冻结，只修缺陷。
- 12月17日：完成测试报告、贡献图和复现检查。
- 12月18日：录制完整演示及备用视频。
- 12月19日：冻结源码、文档、PPT和提交包，上传后下载回验。
- 12月20日：仅处理平台提交异常并确认回执。

最终演示顺序：全链路基线 → 注入干扰 → 展示内核模式切换 → 展示量化对比 → 展示边缘设备适配。

## 6. 止损规则

- 11月24日前未跑通Guest↔MuJoCo：缩减为短关节/底盘轨迹，不做高频力矩控制。
- 11月27日前Semantic正式Action链未通：三人停止支线工作共同联调，直连脚本仅作诊断，不能作为最终成果。
- 11月30日基线未验收：暂停全部创新开发。
- 12月10日某创新破坏闭环：关闭该feature并保留为未完成项。
- 12月13日硬件仍不可启动：立即切换保底部署，优先保证可演示、可复现。
