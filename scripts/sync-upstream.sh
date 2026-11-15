#!/usr/bin/env bash
# 同步上游 TGOSKits，并冻结当前提交 SHA。
# 用法：
#   bash scripts/sync-upstream.sh            # 首次克隆或更新到远端最新
#   TGOSKITS_BRANCH=main bash scripts/sync-upstream.sh
#   bash scripts/sync-upstream.sh <commit-sha>   # 切换到指定提交（可复现实验用）
#   TGOSKITS_DEPTH=1 bash scripts/sync-upstream.sh   # 浅克隆，省磁盘（默认全量）
set -euo pipefail

REPO_URL="${TGOSKITS_URL:-https://github.com/rcore-os/tgoskits.git}"
BRANCH="${TGOSKITS_BRANCH:-dev}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/source/tgoskits"
RECORD="$ROOT/source/UPSTREAM_COMMIT.txt"
TARGET="${1:-}"
DEPTH="${TGOSKITS_DEPTH:-}"

command -v git >/dev/null 2>&1 || { echo "缺少依赖：git" >&2; exit 1; }
# rg 仅用于后续人工排查，缺失不阻断
command -v rg >/dev/null 2>&1 || echo "[warn] 未安装 ripgrep(rg)，不影响克隆与冻结" >&2

if [ -d "$DEST/.git" ]; then
  echo "==> 复用已有仓库：$DEST"
  git -C "$DEST" fetch --all --tags --prune
else
  echo "==> 克隆 $REPO_URL（分支 $BRANCH）"
  mkdir -p "$ROOT/source"
  if [ -n "$DEPTH" ]; then
    git clone --depth "$DEPTH" --branch "$BRANCH" "$REPO_URL" "$DEST"
  else
    git clone --branch "$BRANCH" "$REPO_URL" "$DEST"
  fi
fi

if [ -n "$TARGET" ]; then
  echo "==> 检出指定提交 $TARGET"
  git -C "$DEST" checkout --detach "$TARGET"
else
  git -C "$DEST" checkout "$BRANCH"
  git -C "$DEST" pull --ff-only
fi

SHA="$(git -C "$DEST" rev-parse HEAD)"
SUBJECT="$(git -C "$DEST" log -1 --pretty=%s)"
DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

{
  echo "url=$REPO_URL"
  echo "branch=$BRANCH"
  echo "commit=$SHA"
  echo "subject=$SUBJECT"
  echo "frozen_at=$DATE"
} > "$RECORD"

echo "==> 已冻结：$SHA"
echo "==> 记录写入：$RECORD"

echo "==> 路径核验（计划中的路径若不存在需更新映射）"
for p in \
  os/StarryOS/kernel/src/root.rs \
  os/StarryOS/kernel/src/task/thread.rs \
  os/StarryOS/kernel/src/task/scheduler_task.rs \
  os/StarryOS/kernel/src/pseudofs/dev/mod.rs \
  test-suit/starryos/qemu/system ; do
  if [ -e "$DEST/$p" ]; then echo "  [OK]   $p"; else echo "  [MISS] $p"; fi
done
