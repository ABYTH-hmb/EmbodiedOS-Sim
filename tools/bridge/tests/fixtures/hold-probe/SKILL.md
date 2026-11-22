---
name: starry-hold-probe
description: 在本机模拟场景中请求 StarryOS 保持并返回 guest 回执
category: robot_skill
version: 0.1.0
runtime:
  api_version: 1
  python: ">=3.11"
  entrypoint: probe:run
  stop_entrypoint: probe:on_stop
  input_model: probe:Input
  state_model: probe:State
  result_model: probe:Result
  controllers: {}
required_actions:
  - { type: robot.get_state, schema_version: 2 }
stop_actions:
  - { type: navigation.follow_route, schema_version: 2 }
---

以只读方式探测本机 StarryOS 的 hold 决策，并返回 guest 回执。用于本机桥接集成测试。
