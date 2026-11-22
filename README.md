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

## Semantic + StarryOS 快速演示

首次或内核、Edge Agent、embodied-bridge 测试代码变化后，先完整验证并准备一次演示清单：

```bash
bash scripts/democtl.sh start-test   # 完整隔离测试模式，等待 status=ready
bash scripts/democtl.sh prepare      # 绑定已验证的内核、initramfs 和只读 rootfs
bash scripts/democtl.sh stop
```

之后的日常联调和答辩演示直接使用准备好的镜像，不再重复解压和复制 rootfs：

```bash
bash scripts/democtl.sh start        # 后台启动，默认 prepared 模式
bash scripts/democtl.sh status       # 分别检查 Semantic、bridge 和 guest
bash scripts/democtl.sh logs         # 查看 service/qemu 末尾日志
bash scripts/democtl.sh stop         # 只停止本脚本记录的 bridge/QEMU 进程组
```

同一时间只允许一个演示实例。状态、锁和准备清单在 `build/run/`、`build/demo/`，持久 rootfs 缓存在
`build/cache/starry-rootfs/`；这些都是本机产物，不进入 Git。`start` 若报告源码或产物变化，必须重新执行
`start-test → prepare`，禁止绕过身份检查运行旧内核。
