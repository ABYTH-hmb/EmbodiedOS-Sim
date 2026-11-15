# vendor 模式内核开发流程

> 本仓库采用 **vendor 模式**：整棵 TGOSKits 树（无 `.git`）作为普通文件入库。所有内核改动都在 `source/tgoskits/` 内进行，与本仓库一起提交、review、回滚。

## 1. 为什么是 vendor 而不是 submodule/gitignore

- 方案要求直接在 StarryOS 上改内核；改动必须可提交、可 review、可 diff。
- 如果 `source/tgoskits/` 被 gitignore，改一个月内核后 `git log` 里不会出现任何内核代码，交付物为空——这是已修复的历史 bug。
- submodule 需要每人维护本地 fork 与 push 权限，团队三人协作下 vendor 更简单；上游升级用 `scripts/sync-upstream.sh` 整树替换。

## 2. 日常开发循环

```bash
# 1) 从自己的分支开始
git checkout hmb   # 或 lcr / xmj

# 2) 改内核：全部落在 source/tgoskits/ 内
#    新增 [N]：os/StarryOS/kernel/src/embodied/{sched,buffer,accel}/...
#    修改 [M]：root.rs、task/{thread,scheduler_task,ops}.rs、pseudofs/dev/mod.rs 等
$EDITOR source/tgoskits/os/StarryOS/kernel/src/embodied/sched/profile.rs

# 3) 构建 + 启动验证
bash scripts/build-baseline.sh && bash scripts/run-baseline.sh 600

# 4) 与上游对账：确认改动范围与预期一致（这是贡献地图，也是自查）
bash scripts/diff-upstream.sh

# 5) 提交并推自己的分支；合入 main 走 PR/merge，需附测试命令与影响清单
git add -A && git commit && git push origin hmb
```

## 3. 内核改动落点速查

| 类型 | 路径（相对 `source/tgoskits/`） | 说明 |
|---|---|---|
| [N] 新增 | `os/StarryOS/kernel/src/embodied/` | 三项创新全部逻辑（见 design/architecture.md §3） |
| [N] 新增 | `os/StarryOS/kernel/src/pseudofs/dev/embodied.rs` | `/dev/embodied`，复用 `DeviceOps::ioctl(&self, current, cmd, arg)` |
| [M] 修改 | `os/StarryOS/kernel/src/root.rs` | `mod embodied`，受 feature 门控；关闭时保留基线行为 |
| [M] 修改 | `os/StarryOS/kernel/Cargo.toml` | 定义 `embodied` feature 与可选依赖 |
| [M] 修改 | `.../task/{thread,scheduler_task,ops}.rs` | 画像关联、调度适配、退出注销 |
| [M] 修改 | `.../pseudofs/dev/mod.rs` | 注册设备节点（参考 kpu.rs 的 feature 条件注册模式） |
| [M] 修改 | `.../syscall/task/schedule.rs` | 受管线程改策略须拒绝或重走准入；不改 Linux ABI 编号 |
| [N] 新增 | `test-suit/starryos/qemu/system/embodied-{sched,buffer,accel,e2e}/` | C11 测试，继承 `qemu/system` 既有配置 |
| [N] 新增 | `apps/starry/embodied-runtime/` | Edge Agent 与样例负载 |
| [N] 新增 | 仓库根 `tools/embodied/{bridge,replay,analyze}` | host 侧（不在 vendor 树内，跟随本仓库） |

红线：**不重写** `components/ax-task` 的 EDF/CBS/准入、memfd、KPU 驱动；`components/` 下的修改必须评估对 ArceOS/AxVisor 的影响。

## 4. 上游升级流程（原则上冻结期内不升级）

1. 确认实验不在中途；记录当前 `source/UPSTREAM_COMMIT.txt`。
2. `bash scripts/sync-upstream.sh`（本地有未提交改动时脚本会拒绝执行）。
3. 检查脚本输出的五个关键路径存在性；跑全量回归。
4. 更新 `UPSTREAM_COMMIT.txt` 并单独提交，注明升级原因。

## 5. .gitignore 注意事项

`!source/tgoskits/**` 必须位于文件**末尾**：前部通配规则（`*.o`、`id_*`、`.vscode/` 等）会误伤上游真实源码（如 `id_allocator.rs`、9 个 `.vscode` 配置目录）。`source/tgoskits/target/` 在其后单独排除。
