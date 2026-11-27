# 代码全解析 ⑥ Guest 用户态 —— edge-agent（main.c 431 · mission.c 67 · vision.c 34，共 530 行 C）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> edge-agent 是跑在 StarryOS guest 里的"机器人小脑"：接收 host 桥接发来的任务，用**受管内核路径**计算下一段动作，把决策回传。此前"StarryOS 真实承担机器人端工作"的全部证据都由它产生。

---

## 1. 定位与启动方式

**它是普通用户态 C 程序**——不是内核模块，不碰特权。在 guest 里以 `embodied-edge-agent <host_ip> <port> [image_port] [--serve]` 启动（QEMU 的用户网络下 host 是 `10.0.2.2`）。`--serve` 模式会话 12 小时（43200000ms），测试模式 140 秒。

它做的事拆开就是三件：**算走多少**（plan()）、**管任务状态**（mission.c）、**看图对准**（vision.c）——每一件都包在内核受管路径（JOB_BEGIN/JOB_END）里，让"决策经过内核计账"不是口号而是每条串口日志的事实。

## 2. main() 的完整生命周期（431 行主线）

```
① 参数解析与校验（IP、端口、图像端口 ≠ 控制端口）
② open /dev/embodied + GET_VERSION 握手
   ├ 失败 → "EDGE_AGENT_FAILED embodied ABI" 退出（ABI 不对绝不再碰内核）
③ 构造 HC 画像并 REGISTER：
   runtime_lo=2ms, runtime_hi=10ms, deadline=period=20ms
   → "EDGE_MANAGED class=HC ..."（这行日志就是受管注册成功的串口证据）
④ 重连循环（外层）：
   connect_host → 发 hello {"type":"hello","version":1,"abi":N,"source":EDGE_SHA}
   内层循环 read_frame 处理请求 → … 直到断线 → "EDGE_DISCONNECTED holding"
⑤ 收到 finish → 回执 → UNREGISTER → "EDGE_AGENT_PASSED" → 退出 0
⑥ 超时兜底 → UNREGISTER → "EDGE_AGENT_FAILED session timeout" → 退出 1
```

**AGENT 的身份指纹在编译期注入**：`EDGE_SHA` 宏（Makefile 传入源码哈希）放进 hello。host 侧 verify.py 用同一算法核对——**改过 agent 源码而没同步重算，桥接直接拒绝握手**。这是"证明回执真的来自这份 guest 代码"的机制。

## 3. 网络层：手写的最小可靠传输（main.c 中段约 120 行）

没有 HTTP/SSL/JSON 库——**全部手写**，guest 里跑不了大依赖，而且每行都安全审查过：

| 函数 | 职责 | 值得注意的点 |
| --- | --- | --- |
| `transfer()` | 循环 send/recv 凑满 n 字节 | 处理 EINTR/EAGAIN，非阻塞 fd 用 poll 等就绪；**所有 IO 都带 deadline**（用 ttl 折算），到点即失败 |
| `read_frame()` | 4 字节网络序长度 + 载荷 | **双护栏**：count==0 或 >512 拒；载荷里发现 `\0` 拒（防止字符串解析层被二进制注入） |
| `write_frame()` | 同上反向 | strlen 定长 |
| `connect_host()` | 非阻塞 connect + poll + SO_ERROR 三段确认 | EINPROGRESS 不当错误，等 POLLOUT 再查真实结果 |

这套代码就是 lcr 连接指南 §4.1 说的"长度帧协议"的 guest 端实现，与 host 端 verify.py 的 read_frame 完全镜像。

## 4. parse()：手写的严格 JSON 解析（防御核心）

不用 JSON 库，用**带宽度限制的 sscanf 白名单格式串**：

```
"{\"version\":%1d,\"task_id\":\"%32[a-zA-Z0-9_-]\",\"sequence\":%8d,..."
```

防御点密集：
- 每个数字段限宽（%1d/%8d/%4d——**字段超宽直接解析失败**，比如 version 塞个 12 进来不匹配 %1d 的完整消耗就 reject）；
- task_id 只允许 `[a-zA-Z0-9_-]` 32 字符——**注入 shell/SQL/路径的全部字符被字符集挡死**；
- `%n` 追踪解析停止位置，**剩余文本必须精确匹配 `}` 或 `,"tolerance":N}`**——多余字段=拒绝（不接受未知字段静默通过）；
- 解析成功后还有值域校验：version==1、seq>0、0<ttl≤5000、坐标 ≤1,000,000mm、blocked∈{0,1}；
- mission 动作走独立分支解析 subject/destination/operation/digest（digest 必须 64 个 hex）。

**为什么这么严格**：帧内容跨信任边界（host→guest）。lcr 指南明确"不假称任意 HTTP 服务自动成为可调用 Ability"——网络对面来的每个字节都当不可信处理。

## 5. plan()：分段运动决策（"小脑"的核心 60 行）

输入：当前位姿 (x,y)、目标 (target_x,target_y)、动作类型、blocked 标志、调用方容差。输出：下一段落点 (x,y) + 状态字符串。

四类动作各有限幅与容差（表）：

| action | 单段限幅 | 到位容差（默认） | 附加校验 |
| --- | --- | --- | --- |
| move_target | 125mm | 20mm | — |
| turn_yaw | 160mrad | 15mrad | y 必须为 0 |
| move_joint | 75mrad | 8mrad | y 必须为 0 |
| move_gripper | 15mm | 2mm | x/target ∈[0,39]（夹爪行程） |

决策逻辑（纯整数运算，无浮点）：

```
hold → "holding"；finish → "finished"
blocked==1 → "holding"（上游说被挡住，就地保持）
dx,dy = target - pos；distance = |dx|+|dy|（曼哈顿距离）
distance ≤ tolerance → "reached"（到了）
distance > limit → 按比例缩到 limit（dx*limit/distance）
否则原样 → 返回 (x+dx, y+dy)，"step"
```

两个细节：**调用方可用 tolerance 参数收紧容差但不能放宽**（`tolerance<默认才生效`，lcr 指南里"从 20mm 收到 12mm"就是这么传入的）；缩放用整数比例乘除，结果永远 ≤ limit——**不存在超限段**（host 侧 verify.py 还会独立断言 `dist(waypoint)≤125`，两端互查）。

**这正是"内核创新和机器人行为的交汇点"**：plan() 的每次执行都被包在 JOB_BEGIN/JOB_END 里（见 §6），它声明的 HC 画像（2ms/10ms/20ms）就是内核计账的预算——如果某次决策计算超预算，内核过载检测会触发 HI 模式。

## 6. 主循环的每帧处理（把前五篇串起来的 40 行）

```c
read_frame → parse（严格解析）
  ├ 完全重复的最近帧（seq与字节串都相同）→ 回放缓存回执 + "EDGE_DUPLICATE_REPLAY"
  │   （幂等：重试不产生第二次执行——与内核 accel 的唯一终态同一哲学）
  ├ fresh（seq > last_seq）?
  │    ├ 是普通动作 → plan()
  │    ├ 是 mission → mission_step()
  │    └ 是 vision_align → read_vision()（独立图像连接）
  ├ 每个 managed 决策都包 ioctl(JOB_BEGIN) → 算 → ioctl(JOB_END)
  │   （vision 动作除外：图像传输时长由网络决定，算进 CPU 预算没有意义——口径分离）
  ├ ioctl(GET_MODE) 把当前内核模式带回给 host（回执里的 mode 字段）
  └ 组 result 帧（含 next 落点、decisions 计数、mode）→ write_frame（deadline 仍在 ttl 内）
     → "EDGE_RESULT task_id=… sequence=… status=… decisions=…"
```

**last_seq/last_frame/last_result 三元缓存**处理重连与重复：断线重连后 host 重放旧请求，agent 回放缓存结果而不重复执行（verify.py 专门测这个场景并断言 `reconnect replay executed again` 为假）。倒退的 seq → "rejected_sequence"。

## 7. mission.c：多步任务的状态门（67 行）

为 lcr 的"原生技能"（导航/抓取/放置）服务：**每个物理动作开始前必须经 guest 放行**。数据结构就是一个扁平结构体（task/subject/destination/pending_physical/physical_operation/closed/uncertain）。

状态规则（replay 一下 mission 测试的 8 步序列来理解）：
- `phase=BEGIN, token=0, outcome=0, !physical`：任务开场。同 task 重复开 → 幂等 `mission_ready`；subject/destination 与已登记不符 → **`mission_mismatch`**（防止把"抓 A 箱"的放行错用到"抓 B 箱"）；
- `phase=DISPATCH, token>0`：动作放行请求。**上一个物理动作还没确认（pending_physical 非零）→ `mission_wait`**（门关死：不同 token 或不同 operation 一律等待——这就是"上一物理动作未确认时阻止后续物理动作"的实现）；
- `phase=FEEDBACK`：host 回报动作结果，token/operation 对得上才落账；**失败/中断结果 → `uncertain=1` → 后续一切 DISPATCH 回 `mission_halt`**（物理状态不明时不许继续推进——恢复需要 host 显式走 recover 步骤）；
- 任务完成 → closed，之后任何请求 `mission_closed`。

这是"StarryOS 维护任务身份及在途物理动作状态"（lcr 指南）的全部实现——一个 67 行的门状态机，没有任何魔法。

## 8. vision.c：绿色质心对准（34 行）

从独立图像连接（18467）收到的 160×120 RGB 裸像素里找"绿色"：

```
绿判定: green≥65 且 green-red≥35 且 green-blue≥15（阈值判色，不依赖光照归一化）
match<25 → vision_missing（噪点不够不算目标）
质心 = 命中像素坐标均值
误差 = 画面中心 - 质心x；|误差|≤8px → vision_aligned
转角 = 误差×8 mrad/px，限幅 ±240mrad → vision_turn
```

图像帧本身的完整性由 read_vision()（main.c）负责：**魔数 EGV1 → 序号一致 → 宽高匹配 → CRC32 校验 → 帧龄 ≤1500ms**，五关全过才算有效帧（帧龄在传输前后各查一次）。任何一个环节坏掉都返回明确状态（vision_invalid/vision_stale/vision_missing），**绝不拿坏图做决策**。

## 9. 本模块的安全设计总结（答辩"为什么 guest 不可被伪造/欺骗"的答案）

| 攻击 | 防御 |
| --- | --- |
| 伪造 agent（假程序骗桥接） | hello 携带编译期源码指纹，host 侧核对 |
| 二进制/注入载荷 | 帧 NUL 检查 + sscanf 字符集白名单 + 字段宽度限制 + 尾部精确匹配 |
| 重放旧请求驱动动作 | seq 单调 + 帧全文缓存，重复回放缓存回执、倒退拒绝 |
| 超大帧 DoS | 512B 硬上限，超限拒帧断连 |
| 拖死 guest（无超时阻塞） | 所有 IO 带 deadline（来自请求的 ttl） |
| 用别的任务的动作冒领放行 | mission 门：subject/destination/token/operation 四重匹配 |
| 坏图像驱动错误动作 | 魔数+CRC+尺寸+帧龄五关 |
| agent 崩溃留僵尸注册 | 退出路径 UNREGISTER；内核 forget() 兜底 |

> 下一篇：host 桥接层（verify.py / serve_control.py / control_actions.py）——上面这些协议的另一半。
