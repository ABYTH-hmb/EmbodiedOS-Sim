# NOTES — 环境、坑、状态

## 环境（2026-11-15 实测）

- VMware 虚拟机 `101`：Ubuntu 22.04，`ssh abyth@192.168.138.128` 免密，4 核 / 12.9G 内存 / 磁盘 98G（可用 45G）。已决策用这台机，**不用 WSL**。
- Rust 1.99 stable + 上游工具链 `nightly-2026-09-04`；目标 `riscv64gc-unknown-none-elf` 已装。
- QEMU：**用 apt 版 6.2.0（`/usr/bin`，含 user 网络）**；自编译 8.2.2（`~/.local/bin`）缺 slirp，已弃用。musl 交叉 gcc 在 `~/toolchains/riscv64-linux-musl-cross`；`libudev-dev`、`gcc-riscv64-unknown-elf` 已装。

## 已修的坑

1. **rustup 镜像 403**：下载地址写死在 `~/.rustup/toolchains/<tc>/lib/rustlib/multirust-channel-manifest.toml`，改环境变量无效；把 tuna 地址批量换成 `rsproxy.cn/dist/` 后正常。镜像变量已写入 `~/.bashrc`。
2. **lwprintf-rs 报 "gcc -print-sysroot NotFound"**：它要的是 `riscv64-linux-musl-gcc`（Ubuntu 没有这个包），装 arceos-org/setup-musl 预编译包解决。上游 README 默认你在它的容器里，容器已预装同款。
3. **磁盘扩容**：VMware 扩的是虚拟盘，guest 里还要 `parted resizepart 3 100%` + `resize2fs`（parted 会问"分区正被使用"，答 yes）。

## 当前状态 / 阻塞

- ✅ 上游冻结 `dev@3686ff71`，vendor 入库；`diff-upstream.sh` 输出为空 = 与上游一致。
- ✅ rootfs 构建（11m24s）、内核构建（release + fat-LTO，10m36s）成功。
- ✅ **基线启动成功（2026-11-15）**：`Welcome to Starry OS!` + root shell，日志在 `build/logs/`。
  注意：换 QEMU 版本会让 axbuild 触发全量重编，首次 `starryos` fat-LTO 链接约 15 分钟，之后有缓存。
  脚本 PATH 已改为 musl 工具链在前、`/usr/bin` 在前于 `~/.local/bin`（防止坏 QEMU 遮蔽）。
- ✅ **P0 内核骨架已落地（2026-11-15）**：`kernel/src/embodied/{mod.rs,abi.rs}` + `pseudofs/dev/embodied.rs`，
  `/dev/embodied` 节点（DeviceId 240:2）启动可见；`cat` 输出计数快照，写入即计数（submissions/submission_bytes）。
  坑：字符设备 `read_at` **必须按 offset 切片并在越界返回 0**，否则 `cat` 读不到 EOF 会死循环刷屏。
- ⏳ `lcr`/`xmj` 还没被邀请为仓库协作者；赛事章程要素（组别/提交格式/截止时刻）11-17 前要确认。

## 验证内核行为（重要：axbuild 不转发 stdin）

`cargo xtask starry qemu` 拉起 QEMU 时**不转发标准输入**，管道喂命令进不去，只能看启动日志。
要在 guest 里跑命令，手动起 QEMU（参数照抄 axbuild 打印的那条）：

```bash
REL=~/rust/EmbodiedOS-Sim/source/tgoskits/target/riscv64gc-unknown-none-elf/release
{ sleep 540                       # TCG 下启动到 shell 约 9 分钟
  printf "ls -l /dev/embodied\n"; sleep 5
  printf "cat /dev/embodied\n"; sleep 5
} | timeout 1200 /usr/bin/qemu-system-riscv64 -machine virt -m 512M -nographic -cpu rv64 \
  -device nvme,drive=disk0,serial=tgoskits,max_ioqpairs=64,msix_qsize=65 \
  -drive id=disk0,if=none,format=raw,file=$HOME/rust/EmbodiedOS-Sim/source/tgoskits/target/axbuild/rootfs/rootfs-riscv64-alpine.img,snapshot=on \
  -device virtio-net-pci,netdev=net0 -netdev user,id=net0 \
  -kernel "$REL/starryos.bin" -initrd "$REL/starryos.initramfs.cpio"
```

改内核后编译约 1.5 分钟（增量），启动验证约 10 分钟。`pkill -f 'qemu-system-[r]iscv64'` 可清理残留（方括号写法避免误杀自己的 shell）。

## 写报告的表述红线（防止答辩翻车）

- EDF、CBS、memfd、KPU 驱动都是上游已有的，**不能当原创**；我们的增量是 embodied 画像/准入/LO-HI、缓冲配额/在途引用、AI job 仲裁/取消。
- 强基线是"原生 Deadline + 同 HI 预留"（B 组），只有超过它的收益能归因本项目。
- QEMU 结果只谈相对比较，禁止写"保证硬实时/真实 NPU 加速 X 倍"。

## xmj：实验框架落地（P0，2026-11-16）

- `scripts/run-exp.sh` 可用（GUIDE 第 3 部分步骤 1）：`bash scripts/run-exp.sh <exp-id> <groups> [runs] [--deadline <ns>] [--case <用例>] [--cmd <命令>] [--seed <n>] [--timeout <s>]`。多组自动按种子随机化组序；失败/超时 run 保留日志并在 summary 标 `timeout/invalid`，聚合行只含成功 run；测试用例输出用 `===CSV-BEGIN===/===CSV-END===` 包裹时优先提取，否则抓数字开头的逗号行。`--selftest` 无需内核即可验证管线（已验证：A,B 各 3 run + 1 注入超时，三件套齐全）。
- `tools/analyze/analyze.py`：J/R/exec 分位数（线性插值，同 numpy 默认）、未按期服务率（skipped 计入分子与分母，不删，方案 §14.2）、per-run + AGG 行 summary.csv、report.md；`--figures` 输出 CDF（需 matplotlib）。
- 实验产物 `artifacts/embodied/**` 不进 git（PLAN §5：原始 CSV 只进提交材料包）；selftest 合成产物已清理。
- 踩坑两条，他人写 bash 脚本注意：`GROUPS` 是 bash 特殊变量不可赋值（`read -a GROUPS` 静默失败且 set -e 直接退出）；`((j=RANDOM%n))` 结果为 0 时算术命令返回非零，会被 set -e 杀死，须写 `j=$(( RANDOM % n ))`。

## xmj：Semantic 部署上线（阶段一，2026-11-20）

- `platform/semantic/` 已 vendor 固定（main@6ade97fb，Apache-2.0，749 文件，.output/ 产物忽略）。WSL Ubuntu 24.04 + apt golang-1.23 实测：`make build/init/run` 全通；**`go test ./...` 37 包全部通过、零失败**。
- 服务实测：healthz 200；登录成功（响应顶层 `token` 字段）；无 token 访问 401；Project 创建并幂等复用（embodied-baseline，`proj-e666cca0`）。
- 自动化：`bash tools/semantic/semantic-setup.sh [setup|status]`（构建→init→启动→健康检查→登录→Project 幂等→写本地 `tools/bridge/config.yaml`）。密码在 `platform/semantic/.env`（两级 gitignored），token 在 `.output/semantic.token`。
- 实测证据（token 打码）：`tools/bridge/testdata/01-07 + README`。scene-catalog/runtime-installations 当前为空、scene 启动报错——**预期边界**：等 lcr 的 plugin-mujoco 注册 runtime 后，重跑 `semantic-setup.sh status` 补齐 instance_id/robot_id/scene_generation。
- `.gitignore` 杂项区新增 `tools/bridge/config.yaml` 一行（GUIDE 规定仓库只提交 example；防止每日 `git add -A` 误提交本地 ID）——请 hmb 审核。
- `platform/VERSIONS.md` 已建：Semantic 行完整，mujoco-runtime 行留给 lcr。
- 踩坑：`make run | head` 会 SIGPIPE 杀 server；`pkill -f semantic-server` 会匹配到含 `semantic-server.yaml` 的自身命令行，须用 `pkill -f "semantic[-]server"` 且同命令行不再出现该文件名。
- run-exp.sh v2（§12.6 实验配置）：A/B/C/C-S 四组预设（C-S 带 ABLATION_SCHED_LINK=1）、多组按 run 交错执行、产物迁 build/exp/（原始数据天然不入库）、manifest 补上游 SHA/scene/target/负载参数；四组自测（×2 run + 注入超时）通过。B 组负载侧开关待 hmb 定稿后补。

## xmj：平台连接全链路打通（阶段一，2026-11-21）

- **Semantic → plugin-mujoco → MuJoCo 物理闭环在本机 WSL 跑通**。GUIDE §6 六端点 + 两反例全部实测（证据 `tools/bridge/testdata/08-16`）：base_trajectory 命令 accepted→running→succeeded，底盘真实位移 [0,0]→[0.4996,0]（命令 0.5m/4s）；hold 成功 in_hold=true；错误 generation 拒绝；重复 command_id 幂等。
- 关键步骤（已固化进 `tools/semantic/semantic-setup.sh connect`，幂等可复现）：① mujoco-runtime + mujoco-asset 仓库外克隆（**资产是 git-lfs，必须 `git lfs pull`，否则 STL 是指针存根、场景编译报 faces 错误**）；② plugin-mujoco 以 `MUJOCO_ASSET_ROOT` 指资产根起在 8090；③ Semantic 侧 `.output/content/scene-catalogs/` 放 scenes.d（yaml+authoring 必须一起）、`.output/runtimes.d/native-mujoco.yaml` 注册、`POST /simulation/runtime-installations/reload`；④ `PUT /projects/{p}/simulation/runtime-preference`（字段 `runtime_profile_id`）——**不设 preference 报"Project 尚未选择 Runtime Profile"**；⑤ 启动实例要用 **runtime_scene_key**（`palletizing_depalletizing_tote_v1`），不是 catalog 的 scene_id；⑥ 命令字段：base_trajectory.points[].positions 用 `x/y/yaw`。
- 版本记录进 `platform/VERSIONS.md`（mujoco-asset 行新增）。lcr 的 platform/mujoco 正式导入仍按分工由他做，本机克隆仅为 xmj 侧验证。
- 踩坑：实例失败后 plugin 持有"活动场景"锁，Semantic 侧 release 也报冲突，重启 plugin 进程最干净；Semantic reload 在有活动场景时会被拒（connect 脚本已做"已注册跳过"）。

## xmj：4B 完整闭环本机跑通 + 全链路自启动（2026-11-21）

- **`verify.py --semantic` 在 xmj 的 WSL 通过：`BRIDGE_PASSED mode=semantic_mujoco`**（lcr 分支 worktree，7.5 分钟）。证据：23 次协议交换、4 条物理命令全 succeeded（guest 分段决策 ≤125mm，决策与 MuJoCo 实测位移零误差，往返 [-220,0] 后 hold 不动、回到 [0,0]）、qemu.log 含 `Welcome to Starry OS!` 与 `EDGE_AGENT_PASSED`。命令：`cd <lcr worktree> && python3 tools/bridge/verify.py --out build/verify-4b-final --semantic --api http://127.0.0.1:8080/api/v1`。
- **本机 WSL 内核构建补齐的依赖**（GUIDE 第 0 部分之外）：`libclang-dev`（bindgen）、`cargo install cargo-binutils` + `rustup component add llvm-tools`（rust-objcopy）、`gcc-riscv64-unknown-elf`、musl 工具链。供后来者参考。
- **全链路自启动**：systemd 三服务 `embodied-{semantic,plugin-mujoco,connect}`（enabled，开机自起、崩溃自重启）；Windows 启动文件夹 VBS 拉起 WSL；`~/EmbodiedOS/start-all.sh {start|stop|restart|status}` 管理。semantic-semantic 服务直接跑 `.output/bin/semantic-server`（服务路径不重编译，且必须带 HOME 环境变量）。
- **WSL 空闲关机坑**：前台会话全部结束后 VM 会下线，重启后 plugin 内存态清空而 Semantic 留有陈旧 running 实例记录。semantic-setup.sh 的实例复用逻辑已改为**双端核实**（Semantic state=running 且 plugin active_instance 一致才复用，否则 recover-interrupted 后重启实例）；跑长任务（verify/构建）必须与 connect 恢复放在同一会话。
