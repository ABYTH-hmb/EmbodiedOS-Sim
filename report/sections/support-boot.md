### 6.1 启动与持久存储

原生环境有两份需要区分的状态。Guest 的持久盘保存 Server 的项目、设备与配置；宿主 MuJoCo 独立保存场景状态。团队先在隔离 Guest 中创建项目、记下 ID，再正常关机并从同一持久盘重启。重启后登录并按原 ID 读到原项目，验证了存储；机器人是否已经启动还要另外检查。

**从“有进程”走到“可用”。** 12 月 6 日另一次部署创建第 1 代场景，Server 渲染实例配置并启动实例启动器，再由启动器拉起 Pilot。检查七项能力进入 Running 后，Server 继续等待三个 Skill 安装并启用。最后由 Runtime API 的 ready 确认这一部署完成。

| 同一次部署的取时边界 | 约用时 |
|---|---:|
| 提交场景启动 → Runtime API 报 ready | 217 s |
| Server 日志中等待受管机器人就绪（包含在上一行中） | 131 s |

这里的 217 秒不能与 131 秒相加。另一次四步搬运使用第 2 代场景，部署数字也不能作为它的执行耗时。[持久化与部署记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#managed-deployment-acceptance-20261206)
