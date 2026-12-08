# 协作模板（11/15 xmj 首任务交付物）

本目录是方案 P0 阶段 xmj 任务"建立 GitHub Project 看板、PR 模板和每日记录模板"的完整交付物，共 4 件：

| 文件 | 用途 | 安装位置 |
| --- | --- | --- |
| `PULL_REQUEST_TEMPLATE.md` | PR 模板（含提交规范与共享文件自查） | 团队 fork 的 `.github/PULL_REQUEST_TEMPLATE.md` |
| `看板导入.csv` | 114 条任务（36 天 × 3 人 + 6 门禁），GitHub Projects 可直接 CSV 导入 | GitHub Project → ⋯ → Import from CSV |
| `看板结构说明.md` | 看板字段、视图、自动化和分支保护的配置步骤 | 照着做一遍 |
| `每日记录模板.md` | 每天 22:30 前贴看板评论的固定格式 | 不装文件，贴评论用 |

## 安装 PR 模板

在团队 fork（上游 `rcore-os/tgoskits`）的 `xmj` 分支上：

```bash
git switch xmj
mkdir -p .github
# 把本文件的 PULL_REQUEST_TEMPLATE.md 复制进去
git add .github/PULL_REQUEST_TEMPLATE.md
git commit -m "docs: add pull request template"
git push origin xmj
```

合入 `main` 后，之后所有新建 PR 的描述框会自动预填模板字段。

## 建看板

按 `看板结构说明.md` 的 6 步操作：先配好 Status 选项（Todo / In Progress / In Review / Blocked / Done），再导入 `看板导入.csv`，最后加阶段字段、按人视图和 main 分支保护。

## 状态

- [x] PR 模板（字段与方案 2.2 节一致，含共享文件自查）
- [x] 看板任务数据（逐日任务表 108 条 + 门禁 G0–G5 共 6 条，body 含当日验收）
- [x] 每日记录模板（对应方案 1.3 节 3 小时节奏，贴评论制、不建日志文件）
- [ ] 待三人 fork 仓库建立后：安装 PR 模板、导入看板、开分支保护（需要 GitHub 仓库权限，本机无法代办）
