# Robot API 实测证据（xmj 采集，GUIDE §6；2026-11-21 全链路打通）

- 环境：WSL Ubuntu 24.04 / Semantic main@6ade97fb / mujoco-runtime main@913c205 / mujoco-asset main@9dab372（LFS 资产 326M）
- 方式：对运行中的 semantic-server(8080) 与 plugin-mujoco(8090) 直接 curl，字段全部来自源码核对，未凭文档猜测
- token 与密码一律打码

## 第一批（Semantic 侧，11-20）
01-healthz / 02-无token401 / 03-登录响应结构 / 04-projects / 05-scene-catalog(当时为空) / 06-runtime-installations(当时为空) / 07-scene启动报错(当时缺资产)

## 第二批（平台连接打通，11-21）
- 08-runtime-registered.json   runtime local-native-mujoco 注册成功（runtimes.d + reload）
- 09-scene-catalog-active.json 场景目录激活：depalletizing-r1pro（含 layout_smoke 等四布局）
- 10-robots.json               robot_id=r1_pro_tote_gripper-1（r1_pro_chassis，mujoco backend）
- 11-robot-state-after-command.json  真实物理状态：base_pose/关节位置速度力矩
- 12-sensors.json              sensor：camera.rgb / camera.depth / contact
- 13-command-lifecycle.json    base_trajectory 全生命周期：accepted→running→succeeded；
                               底盘 [0,0,0.01]→[0.4996,~0,0.01]（命令 x=0.5m/4s，真实 MuJoCo 物理位移）
- 14-hold.json                 hold 成功：status=succeeded，state.in_hold=true
- 15-negative-wrong-generation.json  scene_generation=999 被拒（SIMULATION_CONFLICT）
- 16-negative-duplicate-command.json 重复 command_id 幂等返回原终态，未重复执行

## 结论
GUIDE §6 六端点（robots/state/sensors/commands/轮询/hold）+ 两个反例全部实测通过。
Semantic→plugin-mujoco→MuJoCo 物理闭环在本机 WSL 成立；复现命令：
`bash tools/semantic/semantic-setup.sh connect`
