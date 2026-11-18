# EmbodiedOS 全链路优先操作指南

本指南配合 `PLAN.md` 使用。当前仓库固定 TGOSKits 基线为 `3686ff71f00072fdf13edc3785c06a790899d47b`，Semantic 参考版本为 `6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7`；部署前先验证这两个提交可获取。不要执行 `scripts/sync-upstream.sh` 覆盖已有内核增量。

## 1. 每个人开始前

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
git status --short
git fetch origin
git branch -avv
git log --oneline --graph --decorate --all -20
```

如果有未提交文件，先和文件所有者确认；不使用 `reset --hard`、强推或覆盖。三个远端分支已存在不同工作，先通过 PR 合并已审查的公共基础，再同步到各自分支。不要假设本地 `origin/lcr`、`origin/xmj` 是最新值。

## 2. 第一步：分别启动两端

### hmb：StarryOS

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
source ~/.cargo/env
bash scripts/build-baseline.sh
bash scripts/run-baseline.sh 600
```

启动脚本可能终止匹配的 QEMU 进程；运行前先确认虚拟机上没有其他人正在使用的 QEMU。根据现有环境进入 guest shell，确认 `/dev/embodied` 存在并能读取版本/统计。实际启动命令和 feature 参数以当前仓库构建结果为准。检查原有 `run-tests.sh` 的退出码传播，不能只凭脚本最后一行判断成功。

### xmj：Semantic

在 `E:\比赛\os` 对应的 Linux 工作位置或者 101 虚拟机的独立目录克隆 Semantic，不复制到 TGOSKits 中。检查 Go 版本和固定提交的 README、配置、Pilot/Skill 示例，按该版本提供的构建和启动步骤运行 Server、Pilot 及所需服务。避免将令牌或密码提交到 Git。

```bash
git clone https://github.com/insightos-community/Semantic-Framework.git
cd Semantic-Framework
git checkout 6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7
go version
```

启动后核对实际监听地址、端口、健康状态和 Pilot 能否连接。只运行 Server 不等于 Skill 可用；需要基于实际源码完成能力注册和执行反馈。

### lcr：guest 负载

先使用现有 `embodied-runtime` 测试程序，确认 guest 内负载执行并输出结果；读取 `/dev/embodied` 验证设备接口。把任务运行结果、状态和错误转换为可返回给 Edge Agent 的结构，不假设已有完整共享内存通路。

## 3. 第二步：打通 guest 与 host

1. xmj 在 `tools/bridge/` 实现监听器，绑定受信地址，打印启动端口和收到的 `task_id`。
2. hmb 实现 guest Edge Agent；地址和端口从启动参数或配置读取。
3. 两端用 4 字节长度前缀和 JSON 交换消息，先约定字节序、最大长度和超时；推荐网络字节序，最大 64 KiB。
4. lcr 让 agent 调用 guest 工作负载并取得结果，同时读取现有设备版本或统计。
5. 使用固定 `task_id` 发送 `run_demo`，确认 bridge 收到同 ID 的结果；测试断线、半包、超长和重复请求。

示例协议是本项目新增契约，不是 Semantic 官方 API：

```json
{"version":1,"task_id":"demo-001","sequence":1,"action":"run_demo","ttl_ms":5000,"payload":{}}
```

```json
{"version":1,"task_id":"demo-001","status":"completed","result":{"device_read":true},"error":null}
```

## 4. 第三步：真实 Semantic 接入

1. xmj 阅读固定版本的 Pilot、Skill Worker 和 Ability 注册源码，选择该版本实际支持的扩展点。
2. 新增受控 Skill/Ability，把 Semantic 的一次真实执行映射为 `run_demo` 请求，并把 bridge 返回结果映射回该框架的完成或失败状态。
3. hmb/lcr 在 guest 侧核对同一个 `task_id`、实际工作负载结果和设备读取结果。
4. 从 Semantic 的真实交互或任务入口发起请求，在执行记录中检查成功结果。
5. 再分别验证超时、guest 断开和重复请求；错误应清楚返回，不能静默报告成功。

验收需要同时看到 Semantic 发起、bridge 转发、guest 执行、设备调用和 Semantic 接收结果。单独运行 Python 脚本或 replay 只算桥接测试。

## 5. 第四步：稳定后增强内核

全链路连续五次成功并由另一成员独立复现后，再选择最重要的增强：

- hmb：优先验证实际 Deadline 策略设置、CPU 运行时计账和准入一致性。
- lcr：优先连接真实 memfd/共享映射，验证数据完整性和引用释放。
- xmj：优先完善 AI job 所有权、终态回收和故障处理，同时保持 Semantic 可用。

每项先写能暴露问题的测试；合入后重跑对应专项及在线闭环。赶不及就保留已有原型并准确表述，避免扩大范围。

## 6. 最少需要保留的材料

README 写清版本、启动和演示命令；`results/` 保留关键原始 CSV、汇总和图表；报告说明真实完成的功能与限制。构建日志不必逐次归档，关键失败可保留输出。提交材料按比赛官方要求准备，12 月 19 日完成上传并核对回执。
