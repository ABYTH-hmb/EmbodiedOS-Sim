# EmbodiedOS-Sim

> 基于 StarryOS（TGOSKits）的面向具身智能的混合关键性资源管理内核 —— 操作系统内核赛道。
> 完整实施方案见 `E:\比赛\os\EmbodiedOS_操作系统内核赛道完整实施方案(1).md`（唯一权威依据）。
> 状态标记沿用方案约定：[E]=上游已存在 / [M]=计划修改 / [N]=本项目新增 / [V]=待运行验证。

## 目录结构（每一块的作用）

```text
EmbodiedOS-Sim/
├── README.md                  # 本文件：项目总览与结构地图
├── .gitignore                 # 忽略规则。注意：末尾 !source/tgoskits/** 必须位于
│                              #   所有通配规则之后，否则上游内核源码会被误伤
│
├── docs/                      # 项目文档（对应方案 §13/§16 的报告与说明材料）
│   ├── README.md              #   文档索引：每类文档放什么、何时写、写作约束
│   ├── design/                #   设计文档
│   │   ├── architecture.md          # 总体架构与数据流（方案 §3）：host/guest 分层、
│   │   │                            #   内核新增模块树、实验参数初值
│   │   └── contribution-boundary.md # 贡献边界（方案 §1/§2）：做什么、不做什么、
│   │                                #   三项创新的增量清单与证据等级
│   ├── implementation/        #   实施文档
│   │   ├── environment.md           # 环境：实测版本、已修的坑（rustup 镜像、musl gcc、
│   │   │                            #   QEMU slirp 缺失）、阻塞项清单
│   │   └── kernel-workflow.md       # vendor 模式内核开发流程：改动落在哪、如何提交、
│   │                                #   如何与上游 diff 对账
│   ├── experiments/           #   实验规范
│   │   └── README.md                # A/B/C 对照矩阵、指标定义、数据保存格式（方案 §14）
│   ├── progress/              #   进度记录
│   │   └── daily-log.md             # 每日进度：已完成/阻塞/明日第一件事
│   └── licenses/              #   许可证材料（W16 交付前整理上游 license/NOTICE）
│
├── source/                    # 源码区（所有内核改动都发生在这里）
│   ├── UPSTREAM_COMMIT.txt    #   冻结的上游基线：url/branch/commit/subject，
│   │                          #   一切可复现实验以这个 SHA 为准
│   ├── README.md              #   源码区说明：方案 §5 新增模块树如何映射到本仓库
│   └── tgoskits/              #   TGOSKits 整树 vendor 入库（dev@3686ff71，无 .git）。
│                              #   内核改动直接改这里的文件，新增落点：
│                              #     os/StarryOS/kernel/src/embodied/          [N] 三项创新核心
│                              #     os/StarryOS/kernel/src/pseudofs/dev/embodied.rs [N]
│                              #     apps/starry/embodied-runtime/             [N] guest 运行时
│                              #     test-suit/starryos/qemu/system/embodied-* [N] 四组测试
│
├── scripts/                   # 构建/同步/实验脚本（每个脚本的用途见 scripts/README.md）
│   ├── sync-upstream.sh       #   同步并冻结上游（整树 rsync + 更新 UPSTREAM_COMMIT.txt）
│   ├── diff-upstream.sh       #   生成本仓库相对上游的全部改动 = 贡献地图
│   ├── build-baseline.sh      #   依赖预检 + rootfs/内核基线构建
│   └── run-baseline.sh        #   QEMU 启动 + 串口日志采集（落到 artifacts/baseline/）
│
├── tools/embodied/            # host 侧工具（方案 §9.3/§11.2，全部 [N]）
│   ├── bridge/                #   Semantic Pilot → guest 桥接：动作白名单、校验、
│   │                          #   协议转换、限流、记录/回放
│   ├── replay/                #   离线任务 trace 回放（联调步骤 A 必做，隔离 LLM 波动）
│   └── analyze/               #   原始 CSV/JSONL → 统计与图表
│
├── artifacts/                 # 实验证据区（方案 §14.4 保存格式；原始数据永不覆盖）
│   ├── baseline/              #   基线证据：构建日志、串口日志、工具版本、镜像哈希
│   └── <experiment-id>/       #   每个正式实验一个目录：
│                              #   manifest/configs/raw/logs/summary/figures/report
├── demo/                      # 演示材料（方案 §16）：正常闭环 / 过载降级 / 故障保持
│                              #   三条 trace
└── submission/                # 赛事提交材料（W16 按当届章程清单整理）
```

## 分支模型

| 分支 | 用途 |
|---|---|
| `main` | 唯一集成分支。冻结基线与可交付版本合入这里 |
| `hmb` / `lcr` / `xmj` | 三条个人分支，长期存在；日常提交只推自己的分支 |

规则：禁止直接向 `main` 提交；合入 `main` 必须带测试命令与影响文件清单；合并前 rebase 保持线性。模块分工待基线跑通（W2 G0 门禁）后再分配。

## 快速开始（虚拟机内）

```bash
# 0) 前置：环境与已知坑见 docs/implementation/environment.md（必读）
# 1) 基线构建（rootfs + 内核，首次约 20 分钟）
source ~/.cargo/env && bash scripts/build-baseline.sh
# 2) 基线启动（串口日志落 artifacts/baseline/）
bash scripts/run-baseline.sh 600
# 3) 与上游对账（生成全部本项目改动的清单）
bash scripts/diff-upstream.sh
```

## 上游冻结基线

- 仓库：`https://github.com/rcore-os/tgoskits.git`，分支 `dev`
- 提交：`3686ff71f00072fdf13edc3785c06a790899d47b`（完整记录见 `source/UPSTREAM_COMMIT.txt`）
- Semantic-Framework（host 场景，**不改造其内核**）：`insightos-community/Semantic-Framework@6ade97f`
