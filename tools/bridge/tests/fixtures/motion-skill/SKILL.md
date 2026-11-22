---
name: starry-motion-demo
description: 在本机 MuJoCo 场景中执行 StarryOS 决策的底盘、左臂和夹爪往返
category: robot_skill
version: 0.1.0
runtime:
  api_version: 1
  python: ">=3.11"
  entrypoint: motion:run
  stop_entrypoint: motion:on_stop
  input_model: motion:Input
  state_model: motion:State
  result_model: motion:Result
  controllers: {}
required_actions:
  - { type: robot.get_state, schema_version: 2 }
stop_actions:
  - { type: navigation.follow_route, schema_version: 2 }
---

执行本机验收器预设的仿真动作。需要验收器生成的一次性票据。测试结果返回 StarryOS 任务标识和已经核对实际反馈的命令数。
