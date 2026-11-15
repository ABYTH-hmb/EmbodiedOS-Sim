#!/usr/bin/env bash
# 生成「本仓库相对冻结上游」的改动清单。
#
# 用途：比赛材料里的贡献地图、diffstat、以及每次合并前确认到底改了哪些上游文件。
# 原理：按 source/UPSTREAM_COMMIT.txt 的记录重新取一份上游快照，与 source/tgoskits 逐文件对比。
#
# 用法：
#   bash scripts/diff-upstream.sh                 # 打印 diffstat 与文件清单
#   bash scripts/diff-upstream.sh -o docs/licenses/contribution-diffstat.txt
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/source/tgoskits"
RECORD="$ROOT/source/UPSTREAM_COMMIT.txt"
OUT=""

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT="${2:-}"; shift 2 ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
done

[ -f "$RECORD" ] || { echo "缺少 $RECORD" >&2; exit 1; }
URL="$(sed -n 's/^url=//p' "$RECORD")"
SHA="$(sed -n 's/^commit=//p' "$RECORD")"
[ -n "$URL" ] && [ -n "$SHA" ] || { echo "冻结记录不完整" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

SLUG="$(printf '%s' "$URL" | sed -E 's#https://github.com/##; s#\.git$##')"
echo "取上游 $SLUG@${SHA:0:12} 快照 ..." >&2
mkdir -p "$TMP/up"
curl -fsSL --retry 3 "https://codeload.github.com/$SLUG/tar.gz/$SHA" -o "$TMP/up.tar.gz"
tar -xzf "$TMP/up.tar.gz" -C "$TMP/up" --strip-components=1
mkdir -p "$TMP/base" "$TMP/cur"
rsync -a --exclude '.git' --exclude 'target' "$TMP/up/" "$TMP/base/"
rsync -a --exclude '.git' --exclude 'target' "$DEST/" "$TMP/cur/"

report() {
  echo "# 相对上游的改动（基线 commit ${SHA:0:12}）"
  echo
  echo "## diffstat"
  echo '```'
  git diff --no-index --stat "$TMP/base" "$TMP/cur" 2>/dev/null | sed "s#$TMP/base#upstream#g; s#$TMP/cur#ours#g" || true
  echo '```'
  echo
  echo "## 新增文件"
  echo '```'
  git diff --no-index --diff-filter=A --name-status "$TMP/base" "$TMP/cur" 2>/dev/null \
    | sed "s#$TMP/base/##g; s#$TMP/cur/##g" || true
  echo '```'
  echo
  echo "## 修改或删除的上游原有文件"
  echo '```'
  git diff --no-index --diff-filter=MD --name-status "$TMP/base" "$TMP/cur" 2>/dev/null \
    | sed "s#$TMP/base/##g; s#$TMP/cur/##g" || true
  echo '```'
  echo
  echo "> 未修改的上游文件不出现在本清单中。上游来源与许可证见 docs/licenses/upstream.md。"
}

if [ -n "$OUT" ]; then
  mkdir -p "$(dirname "$OUT")"
  report > "$OUT"
  echo "已写入 $OUT" >&2
else
  report
fi
