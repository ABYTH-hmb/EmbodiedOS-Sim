# 每日进度日志

> 格式：日期 → 已完成 / 阻塞 / 明日第一件事。事实口径与方案一致，未验证的事不写成完成。

## 2026-11-15（第 1 天，D1）

**已完成**

- 按完整实施方案（1500 行版）重构仓库结构与全部文档；结构地图与注释见根 README。
- 上游冻结：TGOSKits `dev@3686ff71` 整树 vendor 入库（`1070b8b`），`source/UPSTREAM_COMMIT.txt` 记录 SHA。
- `scripts/diff-upstream.sh`：与上游逐文件对比，当前输出为空 = vendor 内容与上游一致，基线干净。
- 基线构建链路打通：依赖预检脚本 + rootfs（11m24s）+ 内核 release/fat-LTO（10m36s）均成功。
- musl 交叉工具链部署（arceos-org/setup-musl 预编译包），修复 lwprintf-rs 的 `print-sysroot` 报错。
- 三条个人分支 hmb/lcr/xmj 已推送；README 分支模型就绪（模块分工待 G0 后分配）。

**阻塞**

- **QEMU 启动失败**：自编译 QEMU 8.2.2 未编译 user 网络后端（`-netdev user` 报 "not compiled into this binary"）。内核与 initramfs 产物已就绪，仅差启动一步。修复需 sudo（装 `qemu-system-misc` 或给 QEMU 补 `--enable-slirp` 重编），见 `docs/implementation/environment.md` §3.3。
- `lcr`/`xmj` 未被邀请为仓库协作者，暂无法推代码。
- 组别/平台/提交格式等赛事章程要素尚未确认（要求 11-17 前完成）。

**明日第一件事**

1. 用户执行 sudo 修复 QEMU user 网络 → `run-baseline.sh` 拿到第一份启动串口日志 → Task 1 完全闭环。
2. 确认赛事章程要素，填入 `submission/README.md`。
