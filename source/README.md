# source/

上游 TGOSKits 源码，以 **vendor 形式纳入本仓库**（不是 submodule，也不是 gitignore 掉的外部克隆）。

- `tgoskits/`：上游源码本体，**已入库**。里面没有 `.git`，所有文件都由本仓库跟踪。
- `UPSTREAM_COMMIT.txt`：冻结的远端 URL、分支、完整 commit SHA、提交标题与冻结时间。

## 为什么入库而不是外部克隆

方案是在 StarryOS 上改内核，内核改动必须可提交、可 review、可回溯。如果 `source/tgoskits` 被 `.gitignore` 排除，改了一整月的内核代码在提交里根本不存在，作品就是空的。所以：

- 上游树作为普通文件提交（一次性导入，之后正常 diff）；
- 相对上游改了哪些文件，用 `scripts/diff-upstream.sh` 生成，用于贡献地图；
- 上游升级用 `scripts/sync-upstream.sh` 整树替换，再由人工提交。

## 目录约定

- `source/tgoskits/os/StarryOS/kernel/src/` —— 我们真正改的地方，新增 `embodied/` 子目录；
- `source/tgoskits/target/` —— 构建产物，已被 `.gitignore` 排除；
- `apps/starry/cpu-video-test/assets`、`apps/starry/cpu-audio-test/assets` —— 上游的两个素材 submodule，与本作品无关，导入时未拉取，目录为空，不影响 StarryOS 构建。

## 两条硬规则

1. 任何内核改动之前，先确认 `UPSTREAM_COMMIT.txt` 存在且 SHA 非空。
2. 不要手工把上游 `.git` 放回来；需要升级就整树替换，保持“一份来源、一个 SHA”。
