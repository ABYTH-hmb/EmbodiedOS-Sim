# xmj 个人任务清单（2026-11-18 版，对齐仓库三阶段计划）

> 权威来源：团队仓库 `PLAN.md`（三阶段计划，2026-11-18 更新）+ `GUIDE.md`（逐步实施指南）第 4.1/5.2/6/12.5/12.6/15 节。
> 分支状态：`xmj` 已 rebase 至新 main（`dd242c3f6`）。只动自己的分支，禁止强推 main。
> 重大变化：**Bridge 归 lcr、Guest Agent 归 hmb**；你的重心转为 **Semantic 部署配置自动化 + accel 负载接入 + 实验配置 + 数据与演示**。

## 总链路（一句话）

Semantic 现有 Robot API → Host Bridge（lcr）→ StarryOS Guest Agent（hmb）→ `/dev/embodied` 真实计算 → Bridge → Semantic Robot Command API → plugin-mujoco → MuJoCo → 新 RobotState 回 Guest。**不修改 Semantic/Pilot/MuJoCo 核心，不自建 Skill/Ability**。

## 一、你的任务总表（按三阶段）

### 阶段一：跑通基线（11/18–11/30）

| # | 任务 | 验收 | 状态 |
| --- | --- | --- | --- |
| 1 | **固定导入 Semantic 源码** | `go test ./...` 37 包全过 | ✅ 11/20 完成（e281a9b72） |
| 2 | **Semantic 启动 + 健康检查** | healthz 200 | ✅ 11/20 完成（WSL 实测） |
| 3 | **登录/Project/scene/ID 配置自动化** | 脚本化可复现 | ✅ 11/20 完成（`tools/semantic/semantic-setup.sh`，config.yaml 已产出 project_id；instance/robot/generation 三项待 plugin-mujoco） |
| 4 | **curl 实测 Robot API** | 实测 JSON 在库 | ✅ 11/21 **全部完成**：六端点 + 两反例实测通过（`testdata/08-16`）——平台连接全链路打通，base_trajectory 真实物理位移 0.5m、hold 成功、错误 generation 拒绝、重复命令幂等；复现命令 `bash tools/semantic/semantic-setup.sh connect` |
| 5 | **维护 `platform/VERSIONS.md`** | 他人可复现 | ✅ 完成（Semantic + mujoco-asset 两行齐，mujoco-runtime 行留 lcr） |
| 6 | （可选）Pilot 薄入口 | — | 备选 |

阶段一整体验收：Semantic 真管场景、StarryOS 真算动作、MuJoCo 真变化、`task_id` 贯穿、固定场景 10 次成功 ≥9、异常时 hold 且唯一终态。**止损线：11/24 Guest—MuJoCo 不通改 base trajectory；11/27 Semantic 链路不通全员联调；11/30 基线不过停内核新功能。**

### 阶段二：完善内核创新（12/1–12/10）

| # | 任务 | 验收 | 状态 |
| --- | --- | --- | --- |
| 1 | **模拟 AI 负载接现有 accel 后端**（§12.5，你的主战场）：AI 线程每次推理前 `ACC_SUBMIT`（类别/相对 deadline/预计 duration）→ 周期 `ACC_QUERY` 到终态 → 取消走 `ACC_CANCEL`（终态后重复取消必须被拒）→ HI 模式下 AI/BE 提交被 `manager::class_allowed()` 拒绝、HC/SC 放行 → job id/排队时间/终态/完成时间写进统一实验 CSV | `embodied-accel` 与 `embodied-e2e` 用例通过；报告中写"软件仿真加速后端"，禁写真实 NPU | 待办 |
| 2 | **实验配置维护**（§12.6）：A/B/C/C-S 四组定义进 `run-exp.sh`（A=关 feature；B=原生 Deadline/CBS+runtime_hi 预留；C=B+画像准入+LO/HI+联动；C-S=C+ABLATION_SCHED_LINK 屏蔽联动）；manifest 补齐：上游 SHA、feature、scene、目标、负载参数、QEMU/硬件 | 四组参数一处定义、严格一致 | 待办（run-exp.sh 需升级） |
| 3 | **正式实验**：同 scene/seed/初始位姿/目标；负载计算量固定；预热 3 次不计；四组**交错顺序**跑；**每组 ≥30 独立 run**（比旧计划 10 次提高到 30）；每 run 重置 scene 和 Guest；原始数据进 `build/exp/`，最终 CSV/摘要进 `evidence/`；`analyze.py` 算成功率/违约/P50/P95/P99/模式切换恢复时间 | G-I4：四组各 30 次数据完整且他人可复跑 | 待办 |

### 阶段三：边缘设备适配（12/11–12/15）

只换 Guest 运行位置和 Bridge 地址（Semantic/MuJoCo/协议不变）。你的部分：设备上复验 Semantic 配置与演示入口；参与 QEMU vs 设备的延迟/抖动/资源对比数据采集。**12/13 前 StarryOS 不能原生启动 → 保底"设备 Bridge＋QEMU StarryOS"并如实报告。**

### 提交冲刺（12/16–12/20）

12/16 功能冻结 → 12/17 报告/贡献地图/干净复现 → 12/18 录正式+备用视频 → 12/19 上传回验 → 12/20 只处理平台异常。

## 二、目录结构变化（影响你的文件位置）

- 新增 `platform/{semantic,mujoco}/`（你负责 semantic 侧）+ `platform/VERSIONS.md`（你维护、hmb 审核）
- **不再新增 `artifacts/`**：关键证据进 `evidence/`（少量日志/CSV/图表）；原始实验数据进 `build/exp/`（gitignored）。已入库的 `artifacts/baseline/` 是环境基线存档，保留
- 协议在 `tools/bridge/protocol.py`（hmb 定契约），Guest 侧对应 `embodied-agent/embodied_uapi.h`
- `scripts/run-exp.sh`、`tools/analyze/analyze.py`（你的已有产出）被新计划直接引用 ✓

## 三、红线提醒（新旧一致 + 新增）

1. 禁改 Semantic、Pilot、MuJoCo 核心；不自建 Skill/Ability。
2. `SEMANTIC_TOKEN` 不进仓库；配置文件只提交 example。
3. 任何创新破坏基线闭环 → 用 feature/消融开关关掉，回退最近通过标签；**不许为保创新伪造平台成功**。
4. C 组收益只能相对强基线 B 声称，同时报告代价。
5. 报告中加速器一律写"软件仿真加速后端"。
6. `components/ax-task/` 仍是谁都不改。

## 四、已完成存档（截至 11/18）

| 日期 | 内容 | 提交 |
| --- | --- | --- |
| 11/16 | PR 模板 + 基线产物 | f29a0cb31（rebase 后） |
| 11/16 | run-exp.sh + analyze.py + NOTES xmj 小节 | dd242c3f6 |
| 11/18 | xmj 分支 rebase 到三阶段计划 main | dd242c3f6 已推送 |
