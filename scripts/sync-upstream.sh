#!/usr/bin/env bash
# 上游 TGOSKits 同步脚本（vendor 模式）
#
# 本仓库把上游源码作为普通文件纳入版本控制，source/tgoskits 里没有 .git。
# 本脚本的唯一职责：把干净的上游树整体替换进 source/tgoskits，并写入冻结记录。
#
# 用法：
#   bash scripts/sync-upstream.sh                 # 同步 dev 分支最新提交
#   bash scripts/sync-upstream.sh <commit-sha>    # 同步到指定提交
#   FORCE=1 bash scripts/sync-upstream.sh <sha>   # 丢弃 source/tgoskits 未提交改动后同步
#
# 注意：同步会覆盖 source/tgoskits 下的所有本地修改，执行前必须先 git commit。
set -euo pipefail

REPO_URL="${TGOSKITS_URL:-https://github.com/rcore-os/tgoskits.git}"
BRANCH="${TGOSKITS_BRANCH:-dev}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/source/tgoskits"
RECORD="$ROOT/source/UPSTREAM_COMMIT.txt"
TARGET="${1:-}"

command -v git >/dev/null 2>&1 || { echo "缺少依赖：git" >&2; exit 1; }
command -v rsync >/dev/null 2>&1 || { echo "缺少依赖：rsync" >&2; exit 1; }

if [ -d "$DEST" ] && [ -n "$(git -C "$ROOT" status --porcelain -- source/tgoskits 2>/dev/null)" ]; then
  if [ "${FORCE:-0}" != "1" ]; then
    echo "拒绝执行：source/tgoskits 存在未提交改动，同步会覆盖它们。" >&2
    echo "请先 git commit，或确认放弃后加 FORCE=1 重跑。" >&2
    exit 1
  fi
  echo "[warn] FORCE=1：source/tgoskits 的未提交改动将被丢弃" >&2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "[1/4] 克隆上游 $BRANCH ..."
if [ -n "$TARGET" ]; then
  git clone --quiet --branch "$BRANCH" "$REPO_URL" "$TMP/tgoskits"
  git -C "$TMP/tgoskits" checkout --quiet "$TARGET"
else
  git clone --quiet --depth 1 --branch "$BRANCH" "$REPO_URL" "$TMP/tgoskits"
fi

SHA="$(git -C "$TMP/tgoskits" rev-parse HEAD)"
SUBJECT="$(git -C "$TMP/tgoskits" log -1 --pretty=%s)"

echo "[2/4] 覆盖 source/tgoskits ..."
mkdir -p "$DEST"
rsync -a --delete --exclude '.git' --exclude 'target' "$TMP/tgoskits/" "$DEST/"

echo "[3/4] 写冻结记录 ..."
{
  echo "url=$REPO_URL"
  echo "branch=$BRANCH"
  echo "commit=$SHA"
  echo "subject=$SUBJECT"
  echo "frozen_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$RECORD"

echo "[4/4] 核验方案依赖的路径 ..."
MISS=0
for p in \
  os/StarryOS/kernel/src/root.rs \
  os/StarryOS/kernel/src/task/thread.rs \
  os/StarryOS/kernel/src/task/scheduler_task.rs \
  os/StarryOS/kernel/src/pseudofs/dev/mod.rs \
  test-suit/starryos/qemu/system
do
  if [ -e "$DEST/$p" ]; then
    echo "  [OK]   $p"
  else
    echo "  [MISS] $p"
    MISS=1
  fi
done
[ "$MISS" -eq 0 ] || echo "[warn] 部分路径不存在，需更新方案中的路径映射" >&2

cat <<EOF

完成。冻结 commit: $SHA
$SUBJECT

下一步：
  git -C "$ROOT" status --short source/ | head
  git -C "$ROOT" add source && git -C "$ROOT" commit -m "vendor: bump tgoskits to ${SHA:0:8}"
EOF
