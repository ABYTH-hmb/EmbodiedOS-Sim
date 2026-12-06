---
name: starry-control
description: 执行用户明确要求的本机 StarryOS 仿真控制，支持底盘前后移动、左右旋转、转向对准绿色托盘、左臂第一关节、空载左夹爪和保持
category: robot_skill
version: 0.3.0
runtime:
  api_version: 1
  python: ">=3.11"
  entrypoint: control_skill:run
  stop_entrypoint: control_skill:on_stop
  input_model: control_skill:Input
  state_model: control_skill:State
  result_model: control_skill:Result
  controllers: {}
required_actions:
  - { type: robot.get_state, schema_version: 2 }
stop_actions:
  - { type: navigation.follow_route, schema_version: 2 }
debug_input:
  action: hold
---

## 输入

调用 `robot.run` 时，skill_name 为 `starry-control`，skill_version 为 `0.3.0`。input 只允许 action 和必要时的整数 value。一次调用只执行用户要求的一个动作。

| action | value | 示例 |
| --- | --- | --- |
| move_base | 当前朝向的相对位移，毫米。正数前进、负数后退。 | 前进 8 厘米 → `{"action":"move_base","value":80}` |
| turn_base | 相对偏航角，毫弧度。正数左转、负数右转。 | 向左转 15 度 → `{"action":"turn_base","value":262}` |
| left_joint | 左臂第一关节的绝对目标角，仿真型号行程 −4450 到 1309 毫弧度。 | 左臂第一关节到 0.1 弧度 → `{"action":"left_joint","value":100}` |
| left_gripper | 空载左夹爪绝对行程，仿真夹具行程 0 到 39 毫米。 | 左夹爪行程到 12 毫米 → `{"action":"left_gripper","value":12}` |
| center_green | 省略。依据相机把绿色托盘对准视野中央。 | `{"action":"center_green"}` |
| hold | 省略。停止推进并保持。 | `{"action":"hold"}` |

含糊指令和超范围指令需向用户澄清。技能执行后保留实际终点，模型不能以下一条动作自动补偿或改写目标。结果包含 StarryOS 任务号、最终回执序号、实测状态以及平台物理命令 ID。只用于本机 MuJoCo 场景；当前 `center_green` 支持视野内绿色托盘对齐，抓取与搜索目标需要不同技能。
