# EmbodiedOS-Sim

基于 StarryOS（TGOSKits `dev@3686ff71`）的面向具身智能混合关键性内核 —— 操作系统内核赛道。
完整实施方案在 `E:\比赛\os\EmbodiedOS_操作系统内核赛道完整实施方案(1).md`。

## 结构

```text
README.md                # 本文件
NOTES.md                 # 环境事实、踩过的坑、当前状态与待办（一页看完）
scripts/                 # 4 个脚本：上游同步/差异、基线构建、QEMU 启动
  sync-upstream.sh       #   冻结/同步上游到 source/tgoskits（有未提交改动会拒绝）
  diff-upstream.sh       #   输出本仓库相对上游的全部改动（贡献清单）
  build-baseline.sh      #   依赖预检 + rootfs/内核构建，日志落 build/logs/
  run-baseline.sh        #   QEMU 启动 N 秒，串口日志落 build/logs/
source/                  # 源码区
  UPSTREAM_COMMIT.txt    #   冻结的上游基线（可复现实验以此 SHA 为准）
  tgoskits/              #   TGOSKits 整树 vendor 入库；内核改动直接改这里：
                         #     新增 os/StarryOS/kernel/src/embodied/{sched,buffer,accel}/
                         #     新增 os/StarryOS/kernel/src/pseudofs/dev/embodied.rs
                         #     修改 root.rs / task/* / pseudofs/dev/mod.rs 等
tools/                   # host 侧工具（联调阶段 W13 才用）
  bridge/                #   Semantic Pilot → guest 桥接
  replay/                #   离线 trace 回放
  analyze/               #   实验数据统计
```

## 分支

`main`（集成，只合不直推）+ `hmb` / `lcr` / `xmj`（个人分支，日常只推自己的）。

## 常用命令（虚拟机内）

```bash
source ~/.cargo/env && bash scripts/build-baseline.sh   # 构建
bash scripts/run-baseline.sh 600                        # 启动并采串口日志
bash scripts/diff-upstream.sh                           # 与上游对账
```

环境坑与当前阻塞见 `NOTES.md`。
