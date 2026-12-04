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

获取 [官方 Linux x86_64 发布包](https://github.com/insightos-community/quick-start/releases/tag/v0.1.4)，使用与其配套的 Linux glibc CPython 3.13 前缀。版本与归档完整性由 platform/guest 的安装脚本检查。

prepare 在制镜像时离线安装机器人 Python 依赖，使用 `patch` 调整 R1 Pro worker 的加载顺序，安装 Ability 启动脚本需要的 Bash，并检查 R1 Pro 的运动学与碰撞模型。补丁应用后，prepare 为标准库和机器人依赖生成基于内容哈希的字节码缓存。FUSE 复制镜像文件时可能改变源文件的时间戳，镜像中的固定源码仍可使用这些缓存。已经生成的镜像需要重新执行一次 prepare 才能应用这些变更。

制镜像需要 Git、Go、Node.js 22.12 或更新版本以及 npm，用于构建 Semantic Server 和 Studio。Studio 源码按 bundle.lock 固定版本获取。可通过 EMBODIED_STUDIO_REPO 指定该版本的镜像或本地 Git 仓库。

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

### VM101 软件仿真下的 Ability 启动试验

VM101 在无 KVM 的模式下运行 Guest。可从固定源码构建静态 AbilityFramework，应用启动等待和消息总线修复。旧的启动等待候选需要重新构建才能应用消息总线修复。在 Linux 环境获取源码并应用补丁，然后在 x86_64 Alpine 构建环境执行上游 `ci/build-musl.sh`。该脚本需要 xmake 3.0.8 或更新版本，以及 C++20 编译器、CMake、Ninja、pkg-config、Perl、Python 3 和静态系统库。

```bash
patch_file=$(realpath platform/guest/ability-framework-startup.patch)
git clone https://github.com/insightos-community/AbilityFramework.git build/ability-framework
git -C build/ability-framework checkout --detach d2dfd22410437f7fdbf72f247847e8fcab420ed9
git -C build/ability-framework apply "$patch_file"
```

在 `build/ability-framework` 内执行 `sh ci/build-musl.sh` 后，将绝对路径指向产生的 `build/linux/x86_64/release/AbilityFramework`，作为第 2 节 prepare 命令的 `--ability-framework-bin` 参数。prepare 会输出候选文件的 SHA-256。宿主保留另一套 MuJoCo 进程和场景，给 prepare、start-test、logs、stop 都设置相同的独立 `EMBODIED_GUEST_DIR`，并用独立的 `EMBODIED_STUDIO_PORT`，例如 13003。先进入第 6 项验证官方心跳、Running 和真实路线结果。

软件仿真可配合低频轮询的 `semantic-robot-instance`。用固定提交构建后，将产物的绝对路径作为 prepare 的 `--robot-instance-bin` 参数。该启动器在 Guest 内默认每 2 秒轮询一次激活状态，配置可用 `EMBODIED_ABILITY_POLL_INTERVAL` 调整。它沿用官方激活和就绪检查。

```bash
patch_file=$(realpath platform/guest/robot-instance-startup.patch)
git clone https://github.com/insightos-community/semantic-deployment.git build/semantic-deployment
git -C build/semantic-deployment checkout --detach 70c4a025c5995f8ad7b8770718b73932ef57febf
git -C build/semantic-deployment apply "$patch_file"
(cd build/semantic-deployment && CGO_ENABLED=0 go build -trimpath -tags netgo,osusergo \
    -ldflags '-s -w' -o semantic-robot-instance ./cmd/semantic-robot-instance)
```

## 3. 逐模块验收

正式链路启动前，按 [模块接入与验收](docs/模块接入与验收.md) 完成九项检查。先独立复测 Guest、Runtime、Server 与 Studio，再接 SDK、AbilityFramework、Pilot、Skill 和 DeepSeek。基线冻结后，按 [PLAN.md](PLAN.md) 接入内核能力并做对照测试。
