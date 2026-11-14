# source/

存放上游 TGOSKits 源码与冻结记录。

- `tgoskits/`：上游源码本体，**不入库**（体积大、含自身 `.git`），由 `scripts/sync-upstream.sh` 克隆与更新。
- `UPSTREAM_COMMIT.txt`：冻结的远端 URL、分支、完整 commit SHA、提交标题与时间，**必须入库**。

任何内核改动之前，先确认 `UPSTREAM_COMMIT.txt` 已存在且 SHA 非空。不得在未记录 SHA 的浮动分支上开发。
