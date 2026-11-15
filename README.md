# EmbodiedOS-Sim

面向具身智能边缘负载的 StarryOS 内核扩展，全部验证在 QEMU RISC-V64 上完成。

- 上游：TGOSKits / StarryOS（提交 SHA 记录在 `source/UPSTREAM_COMMIT.txt`）
- 验证方式：QEMU 软件模拟，**不代表真实硬件性能、硬实时保证或能耗收益**
- 不涉及：真实开发板、GPU/NPU/KPU、机器人本体、Semantic-Framework 的移植

## 目录结构

```text
source/         上游同步与 SHA 记录（tgoskits 本体不入库）
scripts/        构建、运行、实验脚本
workloads/      五类具身负载的配置与源码
integration/    Semantic 桥接与 Guest Edge Agent（可选控制面）
experiments/    实验矩阵配置、原始数据、处理后数据、图表
docs/           设计、实现、实验、许可证、进度
demo/           演示脚本与分镜
submission/     提交包
```

## 分支模型

| 分支 | 用途 | 谁可以推 |
|---|---|---|
| `main` | 唯一集成分支，冻结基线与可交付版本 | 仅集成负责人合并 |
| `hmb` | 个人工作分支 | hmb |
| `lcr` | 个人工作分支 | lcr |
| `xmj` | 个人工作分支 | xmj |

> 具体模块分工（调度 / 内存 / 加速器 / 实验）暂不锁定，待基线跑通后按实际进度分配；届时只更新本表，不改分支结构。

规则：

1. **禁止直接在 `main` 上提交**，也禁止 force push 到 `main`。
2. 个人分支长期存在，日常提交只推自己的分支。
3. 合并进 `main` 必须带：测试命令、结果摘要、影响文件清单。
4. 每晚合并当天已通过交叉复现的提交；同一时间两人不得改同一个内核文件。
5. 合并前先 `git rebase main`，保持历史线性。

## 快速开始

```bash
# 1. 拉取个人分支
git checkout hmb        # 或 lcr / xmj

# 2. 同步上游源码（首次）
bash scripts/sync-upstream.sh

# 3. 基线的构建与启动命令在 Task 1 冻结后填入 scripts/build-baseline.sh
```

## 文档分工

- 工作文档（草稿、讨论、日志）放在本地 `E:\比赛\os\docs`；
- 本仓库 `docs/` 只放**可对外交付**的版本，冻结前同步；
- 实验数字的唯一真相源是 `experiments/processed/summary.csv`，正文数字必须能追溯到它。

## 许可证

见 `docs/licenses/`。上游 TGOSKits 采用其原始许可证，自主新增文件与修改文件的边界见贡献地图。
