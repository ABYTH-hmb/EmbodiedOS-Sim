# StarryOS Guest 平台运行指南

在 Linux x86_64 构建和运行。宿主使用原版 MuJoCo Runtime，Guest 使用官方 Semantic 0.1.4 发布包及配套 R1 Pro Robot Bundle。首次准备需要 TGOSKits 工具链、QEMU x86_64、OVMF、e2fsprogs、zstd，以及 CPython 3.13 glibc 运行环境。普通用户可用 fuse2fs 与 fusermount3 写入镜像，需能访问 /dev/fuse。未满足这个条件时，准备阶段使用 sudo 挂载 loop 设备。

x86_64 内核构建需要 PATH 中的 x86_64-linux-musl-gcc 和 libclang。在 Ubuntu 可从 musl-tools 和 libclang-dev 安装。

在 Ubuntu 安装宿主的 qemu-system-x86 和 ovmf 两个包。启动脚本默认使用宿主 OVMF 的 4 MiB 固件；其他发行版可通过 EMBODIED_OVMF_CODE 和 EMBODIED_OVMF_VARS 指定同一固件包中的代码和变量模板。

## 1. 启动宿主仿真

使用官方 [v0.1.4 版本清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) 中的 MuJoCo Runtime 与场景资产。仅运行 MuJoCo 服务，公开地址填 Guest 访问宿主用的地址，监听保持在宿主环回。

~~~bash
export MUJOCO_ASSET_ROOT="$(realpath /path/to/mujoco-assets)"
export MUJOCO_GL=egl
export PLUGIN_MUJOCO_HOST=127.0.0.1
export PLUGIN_MUJOCO_PORT=8036
export PLUGIN_MUJOCO_PUBLIC_ENDPOINT=http://10.0.2.2:8036
cd /path/to/mujoco-runtime
uv sync --frozen
uv run --frozen plugin-mujoco
~~~

另一个终端可用 curl 查询宿主 8036 端口的 /healthz、/api/v1/runtime 和 /api/v1/scenes。Runtime 须能加载 R1 Pro 测试场景。

## 2. 准备并启动 Guest

获取 [官方 Linux x86_64 发布包](https://github.com/insightos-community/quick-start/releases/tag/v0.1.4)，使用与其配套的 Linux glibc CPython 3.13 前缀。版本与归档完整性由 `platform/guest/prepare.py` 检查，它由 `prepare.sh` 调用。镜像只装配 `bundle.lock` 锁定的 Robot Bundle。内容及权限相同的 Pilot 和本地库别名使用硬链接共享文件内容，保留原有路径。

默认使用发行包内的 Semantic Server、Studio 网页、网关、Pilot 与 Ability worker。制镜像时按 Guest 的路径离线安装 Python 依赖和 Bash，检查 R1 Pro 的运动学与碰撞模型，并生成按内容哈希校验的 Python 字节码。这样通过 FUSE 复制文件后仍可复用缓存。

Studio 模式下，浏览器和 Pilot 的 WebSocket 共用 Guest 内的原版 Gateway。以默认端口为例，Pilot 连接 `ws://127.0.0.1:3000/ws/pilot`，Gateway 转发到 Server 的 8035 端口。Pilot 的 HTTP 请求直连 Server 的 8034 端口。启动脚本根据监听配置生成这两个地址。

复测某个已定位的问题时，在下方的 `prepare` 命令中加入对应选项。可重复传入 `--compat` 来组合实验。

| 选项 | 影响范围 | 额外构建依赖 |
| --- | --- | --- |
| `--compat server` | 从仓库构建 Guest 用户态 Server，适配 GLB 下载与出站 TLS 时限。独立配对的 Pilot 可用已注册的 SDK 场景同步地图，断线或 Server 重启后可按原执行回执恢复工作流。MuJoCo 场景冷启动默认等待 10 分钟，可用 `EMBODIED_MUJOCO_SCENE_START_TIMEOUT_SECONDS` 调整。场景就绪后，受管实例默认等待 8 分钟，带静态 AbilityFramework 候选时为 12 分钟。 | Go、patch、x86_64 musl C 编译器 |
| `--compat studio` | 按 `bundle.lock` 的固定提交构建前端，登录请求最多等待 300 秒。VM101 实测登录耗时 190 秒，Windows Chrome 成功进入项目页。可用 `EMBODIED_STUDIO_REPO` 指定本地源码镜像。 | Git、Node.js 22.12 或更新版本、npm |
| `--compat pilot` | 复测 Guest 原生搬运时使用。已有 Ability Task 的状态查询遇到连接超时可有限重试，并沿用原任务号。独立配对入口和受管 Bundle 使用同一构建产物。 | Go、patch |
| `--compat ability-worker` | 延迟导入 Ability 依赖，SDK 运动学初始化只加载规划使用的碰撞网格，保留碰撞检查。 | patch |

从 platform/guest/config.env.example 复制实际配置到 build/ 下。填写 SIM_BASE_URL 和宿主 MuJoCo 真实资产路径 SIM_ASSET_ROOT。后者用于让 Guest 中的 IK 读取原版实例描述所引用的模型。模型密钥经 Studio 管理。

~~~bash
mkdir -p build
cp platform/guest/config.env.example build/guest.env
# 编辑 build/guest.env，确认 Runtime 地址和资产路径
bash scripts/democtl.sh prepare \
  --archive /path/to/semantic-0.1.4-linux-x86_64.tar.gz \
  --python-root /path/to/cpython-3.13-linux-x86_64-gnu \
  --config build/guest.env
bash scripts/democtl.sh start
bash scripts/democtl.sh status
bash scripts/democtl.sh logs
~~~

浏览器打开宿主的 Studio 3000 端口。默认账号为 admin，首次准备生成的口令保存在宿主 build/guest/admin-password，文件权限为 0600。通过远程 VM 运行时，用 SSH 本地转发访问宿主环回端口。日常 start 复用内核、镜像和持久状态。start-test 使用独立写时快照，停止后丢弃测试修改。用 bash scripts/democtl.sh stop 停止 Guest。

### 网页搬运联调配置

这一配置使用 StarryOS Guest 的 Studio、Server、Pilot 和 Skill worker，以及 Linux 宿主的 MuJoCo 和 AbilityFramework。用独立 Guest 和 `layout_smoke` 场景复测。复制第 2 节配置，令 `SEMANTIC_ROBOT_RUNTIME_ENABLED=false`，并为慢启动或慢模型传输设置 `SEMANTIC_SERVER_WRITE_TIMEOUT=600s`。在第 2 节的 `prepare` 命令追加 `--compat server --compat studio`。`server` 兼容项可让独立配对的 Pilot 在抓取完成后继续同步同一场景的地图。

在 Linux 宿主使用同版发行包的 `semantic-robot-instance render` 生成 R1 Pro 完整实例，再用 `debug-stack --instance <渲染目录>` 启动七项能力。两端配置使用同一场景实例、机器人 ID 和场景代次。若 Linux AbilityFramework 监听 `127.0.0.1:18196`，同机 QEMU Guest 的 Pilot 配置把能力地址填成 `http://10.0.2.2:18196`。Linux 侧优先确认 `/api/instance` 和 `/api/ability-heartbeat` 都能看到七项能力。

在 Studio 设备中心给独立 Pilot 配对，保存同一 Pilot ID 和数据目录。使用 [第 7 项](docs/模块接入与验收.md#7-guest-内的-semantic-pilot) 的 Server HTTP 地址、Gateway WebSocket 地址和 `pilot-registration` 探针，并按[第 8 项](docs/模块接入与验收.md#8-固定参数的导航抓取和放置-skill)检查三个 Skill 的安装版本。真实 DeepSeek 端点和密钥在 Studio 内配置。Guest 到模型的 TLS 握手超时时，按第 3 节加入可选 Nginx 转发。

固定参数和自然语言分别在专属场景复位后运行。确认四步均为 `completed`，同时核对 MuJoCo 的抬升、持物、落点和双夹爪释放。原生 AbilityFramework 验收和当前缺口见[第 6 项](docs/模块接入与验收.md#原生-abilityframework-复测2026-12-05)；此联调路径未启用 `starry-kernel/embodied`。

#### Linux Ability 相机附件

Linux AbilityFramework 和 Guest Pilot 使用不同磁盘时，在两边各启动附件传输程序。宿主传入 AbilityFramework 的实际工件交换目录。Guest 传入 Pilot 可读的本地目录，并把 Pilot 的 `SEMANTIC_ABILITY_ARTIFACT_ROOT` 设置为该目录。两边用各自受限的文件保存同一个随机令牌。

```bash
# Linux 宿主
python3 platform/guest/ability_exchange.py serve \
  --root "$LINUX_ABILITY_EXCHANGE" --token-file "$HOST_EXCHANGE_TOKEN"
```

```sh
# StarryOS Guest
export LD_LIBRARY_PATH=/opt/embodied-platform/glibc
export SEMANTIC_ABILITY_ARTIFACT_ROOT=/var/lib/embodied-platform/capture-exchange
/opt/embodied-platform/python/bin/python3.13 /opt/embodied-platform/ability_exchange.py proxy \
  --root "$SEMANTIC_ABILITY_ARTIFACT_ROOT" --token-file "$GUEST_EXCHANGE_TOKEN" \
  --ability-url http://10.0.2.2:18196 --exchange-url http://10.0.2.2:18198
```

把独立 Pilot 的 `abilityFramework.endpoint` 指向 `http://127.0.0.1:18199`，在同一环境中启动 Pilot。代理在转交已完成的状态回执前，把 `captures/` 下的相机文件写到本地交换目录。用同一次相机调用核对 Pilot 的附件引用和 Studio 读回结果。

### VM101 软件仿真下的 Ability 启动试验

VM101 在无 KVM 的模式下运行 Guest。可从固定源码构建静态 AbilityFramework，应用启动等待和消息总线修复。旧的启动等待候选需要重新构建才能应用消息总线修复。在 Linux 环境获取源码并应用补丁，然后在 x86_64 Alpine 构建环境执行上游 `ci/build-musl.sh`。该脚本需要 xmake 3.0.8 或更新版本，以及 C++20 编译器、CMake、Ninja、pkg-config、Perl、Python 3 和静态系统库。

```bash
patch_file=$(realpath platform/guest/patches/ability/ability-framework-startup.patch)
git clone https://github.com/insightos-community/AbilityFramework.git build/ability-framework
git -C build/ability-framework checkout --detach d2dfd22410437f7fdbf72f247847e8fcab420ed9
git -C build/ability-framework apply "$patch_file"
```

在 `build/ability-framework` 内执行 `sh ci/build-musl.sh` 后，将绝对路径指向产生的 `build/linux/x86_64/release/AbilityFramework`，作为第 2 节 prepare 命令的 `--ability-framework-bin` 参数。prepare 会输出候选文件的 SHA-256。宿主保留另一套 MuJoCo 进程和场景，给 prepare、start-test、logs、stop 都设置相同的独立 `EMBODIED_GUEST_DIR`，并用独立的 `EMBODIED_STUDIO_PORT`，例如 13003。先进入第 6 项验证官方心跳、Running 和真实路线结果。

软件仿真可配合低频轮询的 `semantic-robot-instance`。用固定提交构建后，将产物的绝对路径作为 prepare 的 `--robot-instance-bin` 参数。该启动器在 Guest 内默认每 2 秒轮询一次激活状态，配置可用 `EMBODIED_ABILITY_POLL_INTERVAL` 调整。它沿用官方激活和就绪检查。

```bash
patch_file=$(realpath platform/guest/patches/ability/robot-instance-startup.patch)
git clone https://github.com/insightos-community/semantic-deployment.git build/semantic-deployment
git -C build/semantic-deployment checkout --detach 70c4a025c5995f8ad7b8770718b73932ef57febf
git -C build/semantic-deployment apply "$patch_file"
(cd build/semantic-deployment && CGO_ENABLED=0 go build -trimpath -tags netgo,osusergo \
    -ldflags '-s -w' -o semantic-robot-instance ./cmd/semantic-robot-instance)
```

## 3. 逐模块验收

在 VM101 使用原版 Server 调用 DeepSeek 时，若 Trace 出现 `net/http: TLS handshake timeout`，可在 `prepare` 时加入 `--deepseek-nginx-dir DIR`。该目录放发行版的 x86_64 glibc `nginx` 可执行文件和它额外需要的 `lib/*.so*`。VM101 已验证的输入为 `build/module-check/provider-interface-1eu44jnf/payload`，包含 Ubuntu 的 `nginx-core`、`libcrypt.so.1` 和 `libpcre.so.3`。构建会检查依赖是否收齐。启动后在 Studio 的 DeepSeek Provider 中填入 `http://127.0.0.1:18844/v1`，从 Studio 托管密钥，并将端点绑定到会话。Guest 内的 Nginx 用 QEMU DNS 解析 `api.deepseek.com`，校验提供方证书，转发模型列表和聊天请求。

正式链路启动前，按 [模块接入与验收](docs/模块接入与验收.md) 完成九项检查。先独立复测 Guest、Runtime、Server 与 Studio，再接 SDK、AbilityFramework、Pilot、Skill 和 DeepSeek。基线冻结后，按 [PLAN.md](PLAN.md) 接入内核能力并做对照测试。

## 独立原生实例与 RISC-V Bridge

如需保留已有 Guest 的状态，可使用 `bash scripts/native-democtl.sh` 单独准备、启动和停止第二套原生实例。它默认使用 `build/native-guest`，并将 Studio 转发到宿主环回端口 `13101`。准备参数沿用上文，加入 `--vision-gate` 后，原生 Worker 会在机械臂或夹爪动作前调用 `IOC_VISION_CHECK`，过期帧会阻止动作下发。用 `python3 scripts/verify_native_platform.py --stage 3` 检查该实例。

Guest 直连 DeepSeek 出现 TLS 握手超时时，可在 VM101 运行 `bash scripts/native-democtl.sh deepseek-proxy`。使用独立 Nginx 包时，将包含 `nginx` 和 `lib/` 的目录作为参数。Studio 的 DeepSeek Provider 填写 `http://10.0.2.2:18844/v1`，访问凭据继续由 Studio 托管。

RISC-V Edge Agent 使用 `scripts/bridge-democtl.sh` 单独运行。其依赖和验证方式见 [Bridge 指南](tools/bridge/README.md)。
