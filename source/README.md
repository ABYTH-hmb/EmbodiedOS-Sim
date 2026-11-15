# 源码区（source/）

## 内容

| 项 | 说明 |
|---|---|
| `UPSTREAM_COMMIT.txt` | 冻结的上游基线记录。**一切可复现实验以这里的 SHA 为准**，不由"最新 main"决定 |
| `tgoskits/` | TGOSKits 整树 vendor 入库（dev@3686ff71，无 `.git`、无 `target/`）。在本仓库随 git 提交 |

## 为什么整树入库

方案要求直接在 StarryOS 内核上做增量。若此目录被 gitignore，内核改动无法提交、无法 review、无法生成贡献 diff。vendor 模式下：

- 内核改动 = 本仓库普通提交，`scripts/diff-upstream.sh` 输出相对上游的精确改动清单；
- 开发流程与改动落点见 `docs/implementation/kernel-workflow.md`；
- 上游升级走 `scripts/sync-upstream.sh`（整树替换 + 更新冻结记录），冻结期内原则上不升级。

## 新增模块的落点（方案 §5.2，均 [N]）

内核核心：`tgoskits/os/StarryOS/kernel/src/embodied/{sched,buffer,accel}/`
设备节点：`tgoskits/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs`
guest 运行时：`tgoskits/apps/starry/embodied-runtime/`
集成测试：`tgoskits/test-suit/starryos/qemu/system/embodied-{sched,buffer,accel,e2e}/`

host 侧工具不在此树内，位于仓库根 `tools/embodied/`。
