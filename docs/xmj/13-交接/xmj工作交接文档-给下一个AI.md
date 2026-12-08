# xmj 工作交接文档（给下一个 AI 助手）

> 日期：2026-11-28 · 写给：ChatGPT（接手者）· 作者环境：Windows + WSL2 Ubuntu
> 这份文档假设你对本项目零了解。读完即知：项目是什么、我负责什么、我做了什么、所有东西在哪、系统怎么用、还欠什么。

---

## 1. 项目背景（30 秒版）

**EmbodiedOS**——操作系统内核比赛作品。给真实的 RISC-V 内核（TGOSKits/StarryOS，跑在 QEMU 里）加三项面向机器人的资源管理机制，用对照实验证明收益，接入 AI 平台（Semantic/Studio）驱动机器人闭环，最终打包成比赛材料。

- **比赛**：OS 内核赛道，华东区域赛；报名截止 12/24、**提交 12/20**、内部冻结 12/19
- **三人团队**：hmb（队长：调度机制+内核集成）、lcr（缓冲机制+Bridge+Guest）、**xmj（你服务的人：AI job 机制+Semantic 部署+实验工程+报告材料）**
- **三层架构**：平台层（Semantic+DeepSeek，Studio 网页 http://127.0.0.1:3000）→ OS 层（QEMU 里 StarryOS，edge-agent 做机器人决策）→ 物理层（MuJoCo 仿真 R1 Pro 拆码垛场景）；中间 Host Bridge 翻译+守门

## 2. 我的职责定义（最新 GUIDE §8 对 xmj 的要求）

1. 合入 Semantic vendor 源码与 Robot API 证据 ✅（已做，在 xmj 分支，hmb 待合并）
2. 维护 platform/VERSIONS.md ✅
3. **完成 A/B/C/C-S 对照实验和分析** ◐（工具全备，B 组强基线待跑）
4. 演示材料（报告/PPT/视频）◐（报告骨架已成文）
5. 早期任务：AI job 内核模块（accel/）✅、实验自动化工具 ✅、Semantic 平台部署 ✅

## 3. 我做过的全部工作（按类分组）

### 3.1 环境与协作
- WSL Ubuntu 24.04 开发环境从零搭建：Rust nightly-2026-09-04 工具链修复、QEMU/cmake/ninja/musl 交叉工具链/libclang/binutils 全套，踩坑记录在仓库 NOTES 的 xmj 小节
- 基线产物归档（test-list、工具版本、上游已知失败清单）——G0 门禁材料
- GitHub 协作：账号 luosu666（gh 已登录，WRITE 权限），PR 模板 + 看板 CSV + 每日模板

### 3.2 Semantic 平台（我的主责，从源码到常驻）
- **源码 vendor**：platform/semantic/（749 文件，固定 main@6ade97fb，go test 37 包全绿）
- **semantic-setup.sh**：一键 setup/status/connect 三模式幂等脚本（构建→启动→登录→建 Project→场景实例→四 ID 写 config.yaml；含双端实例核实、recover 重试）
- **Robot API 实测 16 件证据**（tools/bridge/testdata/01-16，token 打码）：六端点+错误 generation 拒绝+重复命令幂等+base_trajectory 物理位移 0.5m 精确到位
- **发布版 Studio 1:1 复刻**：官方安装器全套（Studio:3000/Server:8034/MuJoCo bundle/技能）、IPv4 端口转发修复、**DeepSeek 模型接入**（密钥验证→注入→设默认，AI 对话真实可用）
- **机器人设备上线**：pilot-enrollment 注册链、robot-deployment.yaml 渲染器（render-pilot-config.py）、firmwareProfile/空目录/状态锁三坑修复，设备 idle + starry-control 技能安装成功
- **mujoco-asset LFS 资产**（326M）+ VERSIONS.md（Semantic/mujoco-asset 行齐）

### 3.3 AI job 内核模块（我名下的内核创新，代码主要在 hmb 分支合入）
- accel/ 五文件（331 行）：job 状态机（唯一终态）、有界队列（关键性→deadline→序号三级排序）、软件惰性后端、故障注入位
- 配套测试 embodied-accel/main.c（413 行，A/B 两轮内建）——11/25 实测 PASS：FIFO 组 HC 783ms 违约 vs 受管组 519ms 无违约

### 3.4 实验工程
- **scripts/run-exp.sh v2**：A/B/C/C-S 四组预设单一定义、交错执行、manifest 全量元数据（git SHA/上游 SHA/scene/seed）、失败 run 保留标 invalid
- **tools/analyze/analyze.py**：J/R/exec 分位数、违约率（skipped 计入分母不删）、per-run+聚合 summary、report.md、可选 CDF
- 报告骨架 REPORT.md（九章+表述红线自查表+数据回填索引，按约定放仓库外）

### 3.5 全链守护（系统"永远在线"的原因）
五个 systemd 服务 + VM 保活 + Windows 启动 VBS，全部崩溃自愈、开机自启：
- `semantic-studio`（平台 3000/8034，带 STARRY_CONTROL 环境变量）
- `embodied-deepseek`（:18468 TLS 隧道，对抗网络分段；平台经 HTTPS_PROXY 走它）
- `embodied-robot`（start-robot.sh：先保场景再全新注册设备，双端核实防陈旧实例）
- `embodied-bridge`（start-bridge.sh：serve_control 常驻+拉起 QEMU guest，等 STARRY_CONTROL_READY）
- `embodied-connect`/keepalive（WSL 保活防空闲关机——VM 重启是多个历史故障的元凶）

### 3.6 分析与文档（全部已推送 xmj 分支或存本地）
- **代码全解析 9 篇**（docs/code-walkthrough-xmj/，约 8400 行自研代码逐模块：ABI→调度→buffer→accel→设备层→edge-agent→bridge→数据端，含实测印证与局限）
- 创新基线解读 + 基线结构报告（三组 A/B 实测数据、归因缺口、行动计划）
- xmj 答辩叙事稿（"要干什么"+"底层发生了什么"+备答弹药库）
- 四分支独立文件夹（~/EmbodiedOS/branches/EmbodiedOS-Sim-{main,hmb,lcr,xmj}）

## 4. 所有位置索引（最重要的部分）

### 4.1 仓库
| 什么 | 在哪 |
| --- | --- |
| **GitHub 仓库（私有）** | `https://github.com/ABYTH-hmb/EmbodiedOS-Sim` |
| 我的分支 | `xmj`（rebase 在 hmb@5b58c1728 之上，最新 2ecb6606c） |
| 团队分支 | `main`（集成，只合不推）、`hmb`（最新内核+基线，5b58c1728）、`lcr`（bridge 全套）、`xmj`（我的） |
| **我的开发工作区（WSL）** | `~/EmbodiedOS/tgoskits`（xmj 分支检出，origin=团队仓库） |
| **hmb 最新工作树（跑测试用）** | `~/EmbodiedOS/branches/EmbodiedOS-Sim-hmb`（创新基线在这里跑） |
| **lcr 桥接工作树** | `~/EmbodiedOS/lcr-bridge`（serve_control/verify.py 从这里跑） |
| 四分支浏览文件夹 | `~/EmbodiedOS/branches/EmbodiedOS-Sim-{main,hmb,lcr,xmj}` |
| Windows 侧只读参考 | `C:\Users\xmj18\Desktop\华东\02-参考仓库\`（上游锁定树+Semantic） |
| Windows 文档工作区 | `C:\Users\xmj18\Desktop\华东\`（01~12 编号目录，见 4.4） |

### 4.2 关键源码路径（全部相对各分支根）
| 内容 | 路径 |
| --- | --- |
| 内核三机制 | `source/tgoskits/os/StarryOS/kernel/src/embodied/{sched,buffer,accel}/` |
| /dev/embodied 设备 | `source/tgoskits/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs` |
| edge-agent（guest 小脑） | `source/tgoskits/apps/starry/embodied-runtime/edge-agent/` |
| 负载（四类+runner+cpu_work+native_sched） | `source/tgoskits/apps/starry/embodied-runtime/workloads/` |
| 五个测试程序（A/B 内建） | `source/tgoskits/test-suit/starryos/qemu/system/embodied-{sched,buffer,accel,e2e,runtime}/src/main.c` |
| 桥接层（9 个 Python） | `tools/bridge/`（verify/serve_control/decision_backends 等） |
| 平台 vendor | `platform/semantic/`（749 文件）+ `platform/VERSIONS.md` |
| 强基线载体（待跑） | `workloads/native_sched.c` + `tools/bridge/decision_backends.py` + `bench_backends.py` |
| 我的实验工具 | `scripts/run-exp.sh`、`tools/analyze/analyze.py`、`tools/semantic/semantic-setup.sh` |
| 我的代码解析 | `docs/code-walkthrough-xmj/`（9 篇） |

### 4.3 发布平台（本机运行栈）
| 什么 | 位置/凭据 |
| --- | --- |
| Studio 网页 | **http://127.0.0.1:3000**（或 http://localhost:3000；IPv4 转发已配 netsh portproxy） |
| 登录 | 账号 `admin`，密码 `<LOCAL_ADMIN_PASSWORD>`（存 `~/.local/share/semantic/configs/secrets.json` 和 `~/EmbodiedOS/secrets/studio-admin.txt`） |
| 平台安装目录 | `~/.local/share/semantic/`（官方安装器 v0.1.4 全套，bundle 内 pilot 已打 lcr 补丁） |
| DeepSeek 密钥 | 已注入平台密钥库（key_sources: deepseek→store）；⚠️ 明文出现在聊天记录，赛后应轮换 |
| 场景/设备/桥接会话 | 场景 running：`palletizing_depalletizing_tote_v1` layout_smoke；设备 `r1_pro_tote_gripper-1` idle；桥接双端口 18463/18464 |
| QEMU 串口日志 | `~/EmbodiedOS/lcr-bridge/build/starry-control/session-<时间戳>/qemu.log`（EDGE_* 行即通信） |
| 机器人遥控 | `~/EmbodiedOS/robot.sh`（fwd/back/left/right/hold/state）+ Windows 桌面「遥控器」文件夹 7 个 .bat |
| 管理命令 | `wsl -d Ubuntu -- bash ~/EmbodiedOS/start-all.sh {start|stop|status}`（旧开发栈）；systemctl 管 semantic-studio/embodied-* 四服务 |

### 4.4 Windows 文档工作区（C:\Users\xmj18\Desktop\华东\）
```
01-方案文档/        两份原始方案（完整实施方案 + 三人分工）
02-参考仓库/        上游 tgoskits 锁定树 + Semantic-Framework（只读参考）
03-任务清单/        团队总任务 + xmj 个人任务（对齐仓库最新计划）
04-协作模板/        PR 模板、看板导入 CSV（114 任务）、每日记录模板
05-基线产物/        WSL 环境记录、测试列表、工具版本、踩坑修法
06-报告/            REPORT.md 报告骨架（不入库，定稿导出用）
07-xmj交付物/       run-exp.sh/analyze.py/semantic-setup.sh 等本地副本
08-教程/            平台与操作系统连接教程（三层架构/协议/4A4B实操）
09-基线分析/        创新基线解读 + 基线结构报告
10-代码全解析/      9 篇（已同步推送仓库 docs/code-walkthrough-xmj/）
11-工作总报告/      项目全景总报告
12-答辩叙事/        xmj 答辩叙事稿（要干什么+底层+弹药库）
备份/               文档快照 zip
```

## 5. 当前实验结论（11/25 实测，运行目录 tests-20261125T071013Z）

| 基线 | A 组（Linux 原生） | B 组（机制打开） | 结论 |
| --- | --- | --- | --- |
| 调度 | Fair：p95=172ms，120/120 违约 | 受管 EDF/CBS：p95=28ms，119/120 | p95 -84%、抖动 -94%；**违约未消除，只收敛长尾** |
| Buffer | malloc 4/4 全收无隔离 | 配额：第 4 次 EDQUOT 拒，HC 预留在 | 压力下行为可预测 |
| Accel | FIFO：HC 783ms 违约 | 关键性排序：519ms 无违约 | HC -34%，SC 代价 +2.4% |

**表述红线**（写报告/答辩不可违反）：不称硬实时、不称真 NPU 加速（accel 是软件仿真后端）、违约未消除如实写、QEMU 结果只做相对比较、B 组赢的部分含上游 EDF 功劳（归因需裸 EDF 强基线分离）。

## 6. 待办（按优先级，交接给谁都要知道）

1. **跑 B 组强基线**（裸调上游 Deadline，绕过我们管理层）：载体 native_sched.c + decision_backends.py + bench_backends.py 代码全就位——跑出来后"C−裸EDF"才是纯项目增量（归因最后一环）
2. 正式实验：每配置 ≥30 独立 run、交错顺序、预热 3 次不计（run-exp.sh + analyze.py 已备好）
3. e2e 联动回归补跑（hmb 文档自认欠账：embodied-e2e）
4. 可调度区数据点（负载降到预算内，拿"受管组 0 miss"证据）
5. 违约归因（从 /dev/embodied 观测面导出 miss 时刻模式与三元时延）
6. 报告成文（我主笔；骨架在 06-报告）+ 三条演示 trace + PPT/视频

## 7. 给接手 AI 的操作提示（环境特性）

- **命令都经 WSL 跑**：`wsl -d Ubuntu -e bash -lc '...'`；Windows 侧 Git Bash 会转义/改写路径（曾踩坑：~ 被展开成 Windows 路径、pkill -f 自杀匹配、MSYS 路径转换）——长命令一律写成 .sh 文件拷入 WSL 执行
- **WSL 空闲会关机**清空 /tmp、内存态（场景实例）丢失——长任务用 run_in_background 保持会话，或确认 keepalive 在跑；重启后 systemd 服务自愈，但**场景实例需 connect 恢复**（semantic-setup.sh 双端核实已处理）
- **不要再动 main 分支**（只合不推）；日常只推 xmj 分支
- 平台地址敏感：发布栈是 3000/8034/8036，旧开发栈是 8080/8090（已停）；bridge 用 `--api http://127.0.0.1:3000/api/v1`
- gh 已登录（luosu666）；git 身份已配；拉取用 blob:none 过滤（大仓库直连易断流）

## 8. 一句话交接

**机制全部建成并实测有效（三组基线全 PASS），证明系统常驻在线（五服务自愈+遥控器+Studio AI 对话），分析文档全部成文（9 篇代码解析+基线报告+答辩稿）；剩下的是把"裸 EDF 强基线+30 轮正式实验"跑完（工具全备）、把数据写进报告、做演示材料——然后 12/20 提交。**
