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

prepare 在制镜像时离线安装机器人 Python 依赖，包含 Ability 启动脚本需要的 Bash，并检查 R1 Pro 的运动学与碰撞模型。StarryOS 启动后直接加载已准备的资源。升级前生成的镜像可重新执行一次 prepare。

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

## 3. 验收原生抓取

1. 登录 Guest 的 Studio，配置 DeepSeek 或已有的兼容模型。启动原版 R1 Pro 拆码垛场景。等机器人在线并显示实际 MuJoCo 画面。
2. 发出针对指定箱子的导航、抓取、持物检查与放置指令。按 Studio 的审批流程执行。依据原技能返回、实际抬升和稳定持物判断抓取结果。放置后核对目标位置和夹爪状态。
3. 用 Guest 的序列日志和原平台的执行详情对齐实际规划、命令 ID 和动作终态。在 Linux 进程列表核对 MuJoCo Runtime 和 QEMU，各业务进程由 Guest 启动。
4. 用不同的测试场景验证取消、场景重置、断线后回查、Guest 重启后的 SQLite 及项目恢复。再按 [PLAN.md](PLAN.md) 完成受管资源和性能对照。
