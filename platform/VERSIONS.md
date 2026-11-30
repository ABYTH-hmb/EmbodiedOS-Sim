# platform/VERSIONS.md — 第三方平台源码与资产固定清单

> 依据 GUIDE §4.3：只记录名称、URL、commit、许可证、用途和资产校验值。
> 验收口径：其他成员全新 clone 后凭本文件获得源码与准确安装说明，不依赖个人 HOME 中的隐藏仓库。
> 维护：Semantic（xmj）、mujoco-runtime（lcr）；hmb 审核。

## Semantic-Framework

| 项 | 值 |
| --- | --- |
| 名称 | Semantic-Framework（Semantic Server / Pilot / CLI） |
| URL | https://github.com/insightos-community/Semantic-Framework |
| 分支 | main |
| commit | `6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7` |
| 许可证 | Apache-2.0（仓库内 `LICENSE`、`NOTICE`；vendor 树随附） |
| 用途 | 任务理解与场景编排：登录/Project/scene/Robot API，是 Bridge 的唯一上游（8080 端口） |
| 入库方式 | vendor 快照（`platform/semantic/`，不含 `.git`；`.output/` 构建产物被 gitignore） |
| 导入日期 | 2026-11-20 |
| 导入人 | xmj |

安装与验证（GUIDE §4.1/§5.2）：

```bash
# go 1.23+（Ubuntu 24.04: sudo apt install golang-1.23; 22.04 需 tarball）
cd platform/semantic
go env -w GOPROXY=https://goproxy.cn,direct   # 国内网络
make build && make init
test -f go.mod && echo vendor-integrity-ok
```

运行与登录（自动化：`bash tools/semantic/semantic-setup.sh`）：

```bash
make run &                                    # 或 bash tools/semantic/semantic-setup.sh
curl -f http://127.0.0.1:8080/api/v1/system/healthz
# POST /api/v1/auth/login {"username":"admin","password":<SEMANTIC_ADMIN_PASSWORD>}
# 密码存 platform/semantic/.env（gitignored）；token 存 .output/semantic.token
```


## mujoco-asset（场景与机器人资产）

| 项 | 值 |
| --- | --- |
| 名称 | mujoco-asset（depalletizing 场景、R1 Pro 模型与 mesh） |
| URL | https://github.com/insightos-community/mujoco-asset |
| 分支 | main |
| commit | `9dab3726d7a44b72c68f15e4097331c871e3d8ae` |
| 许可证 | 见仓库 LICENSE / LICENSE_SCOPE.md（ASSET_PROVENANCE.md 记录来源） |
| 用途 | plugin-mujoco 的资产根：scene/（scene_info+layout）、robot/（URDF+mesh，git-lfs，拉取后约 326M）、assets/objects/ |
| 入库方式 | 仓库外独立克隆（资产不进本仓库）；拉取需 git-lfs |
| 导入日期 | 2026-11-21 |
| 导入人 | xmj（连接验证用；正式版本固定由 lcr 复核） |

克隆与拉取：
```bash
git clone https://github.com/insightos-community/mujoco-asset.git
cd mujoco-asset && git lfs install --skip-repo && git lfs pull   # 3.8M -> ~326M
```

## mujoco-runtime（plugin-mujoco）

| 项 | 值 |
| --- | --- |
| 名称 | mujoco-runtime（plugin-mujoco） |
| URL | https://github.com/insightos-community/mujoco-runtime |
| commit | `待 lcr 固定（按 Semantic 兼容清单选择后填入）` |
| 许可证 | 待 lcr 按仓库实际 LICENSE 填写 |
| 用途 | 仿真 Runtime：执行 Robot Command、产出 RobotState；由 lcr 导入 `platform/mujoco/` |
| 场景/模型资产 | 不普通提交；用下载脚本记录 URL 与 SHA-256（待 lcr 提供） |
| 状态 | ⏳ 未导入（lcr 主责，GUIDE §4.2） |

## 版本核对基准

- 本文件与 `source/UPSTREAM_COMMIT.txt`（TGOSKits `dev@3686ff71`）共同构成实验复现的第三方基准。
- 任何 commit 变更需在 PLAN.md 允许的窗口内进行，并同步更新本文件与导入日期。
