# 代码全解析 ⑦ Host 桥接层 —— tools/bridge/（9 个 Python 文件，共 1725 行）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> 桥接层是 host Linux 上的"翻译官+守门员"：Studio/Semantic 说着 HTTP/JSON，guest 的 edge-agent 说着 TCP 长度帧——它把两边接起来，并保证每个物理动作都真的经过 guest 决策。

---

## 1. 九个文件的分工图

```text
verify.py (493)        协议核心库 + 独立验证器（无 Studio 依赖）
serve_control.py (392) 常驻服务：对接 Semantic Skill/Pilot（Studio 对话入口）
control_actions.py(145) 五类基础动作的执行器（bridge 回调用）
decision_backends.py(77) ★新增：Linux 后端——host 侧跑同一决策算法，A/B 对照用
mission.py (101)       Mission 协议的 host 侧（放行/等待/反馈）
vision.py (212)        相机帧通道 + 视觉动作执行
prepared_guest.py (115)★新增：QEMU 镜像 manifest（快速演示用）
bench_backends.py (143)★新增：两个后端的 A/B 计时基准
control_contract.py(47) 技能契约（动作白名单/编码限值/兼容版本）
```

（★ = hmb 最新提交 "add innovation baselines" 新增的——这是基线对比功能的载体，见 §4）

## 2. verify.py —— 协议核心与"不依赖 Studio"的完整验证器（493 行）

之前 4B 复刻时已跑过它（BRIDGE_PASSED），这里补全代码视角：

### 2.1 协议核心（被所有文件 import）

| 组件 | 职责 |
| --- | --- |
| `read_frame/write_frame` | 与 edge-agent §3 完全镜像的长度帧读写；`MAX_FRAME=512` |
| `Bridge.accept()` | 等 guest 连接，**hello 必须精确等于 `{"type":"hello","version":1,"abi":1,"source":SHA}`**——三重核对（协议版本/ABI/源码指纹），任何一个不对直接 raise。这就是"假 guest 过不了握手"的实现 |
| `Bridge.exchange()` | 发请求→收回执，断言回执的 task_id/sequence 与请求一致（**misrouted response 检查**——防止串台）；记录 round_trip_ms 进证据 |
| `packet()` | 构造请求帧，>512B 直接 require 失败 |
| `SemanticScene` | 平台 API 封装：登录/token、绑定活动项目、校验"运行中的场景必须是 `palletizing_depalletizing_tote_v1`"（防拿错场景做证据）、pose/hold/apply_base/apply_axis/install_skill |
| `edge_identity()` | 对 8 个 guest 源文件逐个 SHA-256 再整体哈希——与编译期注入 EDGE_SHA 同源 |

### 2.2 verify_protocol()：协议边界全套（每条都是一次攻击的封堵）

实测跑过的六件事（4B 证据 exchanges 23 条的来源）：

1. **split 帧发送**（一次请求拆 3 段发）——guest 的 transfer() 循环凑字节必须正确处理；
2. **重复请求**（同一字节串原样重发）→ 必须回放缓存回执，且**不产生第二次执行**（交换计数不变）；
3. **同 seq 换内容** → `rejected_sequence`；
4. **未知 action** → `rejected_action`；
5. **帧头声明 >512** → guest 必须直接断连（recv 返回空）；
6. **ttl=0** → 同上断连。

这六条正是 GUIDE §7 协议五规则（校验三元组/序号去重/唯一终态/TTL hold/单活动任务）的可执行验收。

### 2.3 verify_mission_protocol()：任务门的八步剧本

按 §7（上篇 mission.c）的语义逐条对打：ready→mismatch（换 subject）→dispatch→wait（上一动作未确认）→recover→dispatch→observed→complete。**host 侧每步断言回执状态与 digest 传递**——两端状态机互相验证。

### 2.4 verify_physics()：物理闭环 + 注入障碍

- 出发 → 走到 -220mm → **注入障碍标志（blocked=1）→ 断言 guest 回 holding 且物理位置 15mm 内不动** → 解除 → 回到原点；
- 每步 `travel()` 断言：guest 段距 ≤125 且**单调逼近目标**（`dist(waypoint,target) < dist(before,target)`——只许前进不许绕远）；物理实测与 waypoint 差 ≤25mm（`physical motion disagrees with the guest waypoint`）。

这是"guest 决策 vs 真实物理"一致性的**逐段机器验证**——不是我口头说一致，是每一步都 require。

## 3. control_actions.py —— 五类动作的统一执行器（145 行）

`execute(scene, bridge, conn, vision, action, value, evidence)` 是 Skill 回调（serve_control）和 verify 共用的执行体。五类动作一个骨架：

```
hold        → guest 回执 holding + 平台 hold + 断言 in_hold
center_green→ 视觉循环（取帧→guest 算转角→命令→复核 CRC/位移），§见 vision.py
move_base   → 目标 = 原点 + value*(cos,sin)(yaw0)（沿车头方向）
turn_base   → 累计转角坐标化（observe() 返回已转 mrad）
move_joint / move_gripper → 轴控制（空爪校验：holding_object 必须为假）
```

三个值得注意的防御性断言（"安全审计"味道最浓的段落）：

```python
require(all(abs(p) <= WIRE_POSITION_LIMIT for p in target))   # 目标不越 guest 编码上限
tolerance = min(tolerance, max(1, int(dist//4)))              # host 容差最多收紧到 1/4 距离
require(dist(waypoint,target) < dist(before,target))          # 每段必须单调逼近
```

还有一个**自适应容差**：动态收紧 tolerance（距离的 1/4），让"接近目标时步子越走越细"——防止在容差边界振荡。

**执行后的 observed 快照**（base_xy/joint/gripper/最终转角）全部写进 evidence——`rex-*.json` 里那些 observed 字段就是这里生成的，答辩展示"执行结果带 guest 回执+物理观测"的出处。

## 4. decision_backends.py —— 创新基线的新钥匙（77 行，hmb 本轮新增）

这个文件回答了一个关键问题：**"没有 StarryOS 的版本"怎么在同一套系统里做出来？**

```python
class LinuxDecisionBackend:
    """Run the same bounded waypoint policy in the host Linux bridge.
    This backend intentionally shares the Semantic Skill, bridge, command and
    MuJoCo paths with the StarryOS backend.  Only the decision location differs."""
```

它实现了与 edge-agent plan() **完全相同的分段/限幅/容差算法**（`_plan()`），但**决策发生在 host Linux 桥接里**——`requires_guest = False`，不需要 QEMU。exchange() 不走网络，直接本地调 _plan 返回回执。

设计纪律（docstring 明说）：**Skill、桥接、平台命令、MuJoCo 全部与 StarryOS 后端共享，唯一变量是"决策在哪儿算"**——这就是单变量对照实验。bench_backends.py (143 行) 用同一组动作序列驱动两个后端计时，产出的就是 `docs/runtime-baseline.md` 里"Linux Fair vs EDF/CBS"之外的**第二层对照**：同一平台路径下，决策放 host（无内核管理）vs 放 guest（受管 JOB_BEGIN/END 包着）的开销与效果对比。

这正是基线解读第 7 节"缺口 1（缺 B 组强基线）"的代码级回答——hmb 用 77 行把这个缺口补成了"可切换后端"。

## 5. serve_control.py —— 常驻桥接（392 行，此前 4B 复刻已逐段跑通）

结构三块：

1. **Controller**：串行化单一活动执行（`require(self.active is None, "StarryOS already controls another execution")`——**同一时刻只处理一个活动执行**，GUIDE 协议规则的 host 侧执行者）；authorize() 四重校验（execution_id 格式→属于本 robot→技能名/版本匹配→状态合法→**审批输入与模型选定输入一致**——防"批准的是 A、执行的是 B"）。
2. **技能安装**：`install_skill()` 把 starry-control 技能打包上传平台（POST /robot-skills zip），等 Pilot 安装完成——这就是 Studio 对话能调到它的原因。
3. **主循环**：HTTP 回调服务（18464）收 Pilot 的 /control/run → execute() → 期间收集 evidence → 结束时 `scene.hold()` 并断言 in_hold（**失败也要 hold**——运动出异常时机器人必须停）。

## 6. mission.py / vision.py —— host 侧另一半

- mission.py (101)：DISPATCH 带 digest→等 mission_dispatch 放行→执行→FEEDBACK 回报。与 guest 门配合成"**每个物理动作双重确认**"（host 请求 + guest 放行）；
- vision.py (212)：相机帧通道（18467）——向 MuJoCo 要 640×480→**缩采样到 160×120**（57,600 字节，EDGE_IMAGE_BYTES 一致）→ 按 seq 压栈→发给 guest→收转角回执→command_yaw 执行→**复核 host 算的 CRC == guest 回执的 CRC**（防"guest 没看图瞎回"）。lcr 指南里"质心 115→96→87、回执 -240→-128→0 mrad"的实测序列就是这条链的输出。

## 7. prepared_guest.py —— 演示加速器（115 行，新增）

`source_identity()` 把"HEAD + 内核/runtime/bridge 三个路径的 git diff"整体哈希，与已验证镜像的 manifest 对比——**源码变了就拒绝用缓存镜像**（防止演示一个旧 guest 而不自知）。配合 run-tests 的 rootfs 缓存（a0dd801 提交），把"启动 StarryOS 演示"从 13 分钟缩到秒级。

## 8. 安全设计对照表（与上篇 guest 侧呼应，答辩可用）

| 层 | host 侧防御 | guest 侧防御（上篇 §9） |
| --- | --- | --- |
| 身份 | hello 三重核对（协议+ABI+源码 SHA） | EDGE_SHA 编译注入 |
| 输入 | authorize 四重校验+输入一致性 | sscanf 白名单解析 |
| 序列 | exchange 断言 task/seq 一致 | seq 单调+缓存重放 |
| 物理 | 每段断言逼近+实测≤25mm | plan 限幅整数缩放 |
| 终止 | 失败必 hold+断言 in_hold | blocked→holding |
| 一致性 | vision CRC 双端核对 | 帧五关校验 |

> 下一篇：workloads（四类负载 + SPSC ring）与 telemetry（CSV/校准/A-B 验证）——实验数据的产生端。
