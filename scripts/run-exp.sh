#!/usr/bin/env bash
# run-exp.sh — EmbodiedOS 实验运行器（owner: xmj；方案 §14.4 / GUIDE 第 3 部分步骤 1）
#
# 用法:
#   bash scripts/run-exp.sh <exp-id> <groups> [runs] [选项]
#     <exp-id>   实验标识，产物落 artifacts/embodied/<exp-id>/
#     <groups>   组别：单组 "A"，或多组逗号分隔 "A,B,C"（多组自动随机化执行顺序）
#     [runs]     每组独立 run 次数，默认 10
# 选项:
#   --case <case>    axbuild 测试用例名，默认 qemu/system/embodied-ab
#   --cmd <cmd>      自定义运行命令，优先于 --case（在 source/tgoskits 内执行）
#   --seed <n>       随机种子；缺省自动生成并记录进 manifest
#   --timeout <sec>  单 run 超时秒数，默认 1200
#   --deadline <ns>  相对截止时间（纳秒），透传给 analyze 计算违约率
#   --selftest       空转自测：不启动 QEMU/内核，用合成数据走通三件套管线
#
# 产物（artifacts/embodied/<exp-id>/）:
#   manifest.json    git SHA、rustc/QEMU 版本、组别、种子、命令、起止时间
#   raw/run-XX.csv   每 run 原始样本；失败 run 保留日志并在 summary 标 invalid
#   raw/run-XX.meta  从日志尾部解析的 executed/skipped/late/planned 计数（若有）
#   logs/run-XX.log  每 run 完整控制台输出（失败时的关键证据）
#   summary.csv      每 run 一行汇总 + 每组聚合行（由 tools/analyze 生成）
#
# CSV 约定（列名与 lcr 冻结的负载格式一致）:
#   release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
#   测试用例用 ===CSV-BEGIN=== / ===CSV-END=== 包裹数据块时优先采用；
#   否则回退抓取"数字开头的逗号分隔行"。负载结束行 executed=a skipped=b late=c
#   planned=d 会被解析进 .meta（skipped 计入未按期服务率，不得从分母删除）。
set -euo pipefail

EXP_ID=${1:?用法: run-exp.sh <exp-id> <groups> [runs] [选项]}
EXP_GROUPS_ARG=${2:?缺少组别，例如 A 或 A,B,C}
shift 2
RUNS=10
if [[ $# -gt 0 && $1 =~ ^[0-9]+$ ]]; then RUNS=$1; shift; fi

CASE=qemu/system/embodied-ab
RUN_CMD=""
SEED=""
TIMEOUT=1200
DEADLINE=""
SELFTEST=0
while [[ $# -gt 0 ]]; do
  case $1 in
    --case)    CASE=$2; shift 2 ;;
    --cmd)     RUN_CMD=$2; shift 2 ;;
    --seed)    SEED=$2; shift 2 ;;
    --timeout) TIMEOUT=$2; shift 2 ;;
    --deadline) DEADLINE=$2; shift 2 ;;
    --selftest) SELFTEST=1; shift ;;
    *) echo "未知选项: $1（--case/--cmd/--seed/--timeout/--deadline/--selftest）" >&2; exit 2 ;;
  esac
done
[[ $SEED =~ ^[0-9]+$ ]] || SEED=$(( $(od -An -N4 -tu4 /dev/urandom | tr -d ' ') % 1000000 ))

IFS=',' read -r -a EXP_GROUPS <<< "$EXP_GROUPS_ARG"
OUT="artifacts/embodied/$EXP_ID"
mkdir -p "$OUT/raw" "$OUT/logs"

# 多组时用种子做 Fisher-Yates 洗牌，固定 seed 可复现组序
if (( ${#EXP_GROUPS[@]} > 1 )); then
  RANDOM=$SEED
  for ((i=${#EXP_GROUPS[@]}-1; i>0; i--)); do
    # 注意不能用 ((j=...))：算术结果为 0 时返回非零状态，会被 set -e 杀死
    j=$(( RANDOM % (i + 1) )); t=${EXP_GROUPS[i]}; EXP_GROUPS[i]=${EXP_GROUPS[j]}; EXP_GROUPS[j]=$t
  done
fi
ORDER="${EXP_GROUPS[*]}"

# manifest.json：复现基准（方案 §14.4）
GIT_SHA=$(git rev-parse HEAD 2>/dev/null || echo unknown)
{
  printf '{\n'
  printf '  "exp_id": "%s",\n' "$EXP_ID"
  printf '  "started_utc": "%s",\n' "$(date -u +%FT%TZ)"
  printf '  "git_sha": "%s",\n' "$GIT_SHA"
  printf '  "rustc": "%s",\n' "$(rustc -V 2>/dev/null | head -1 || echo unknown)"
  printf '  "qemu": "%s",\n' "$(qemu-system-riscv64 --version 2>/dev/null | head -1 || echo unknown)"
  printf '  "groups": "%s",\n' "$EXP_GROUPS_ARG"
  printf '  "group_order": "%s",\n' "$ORDER"
  printf '  "runs_per_group": %d,\n' "$RUNS"
  printf '  "seed": %d,\n' "$SEED"
  printf '  "timeout_s": %d,\n' "$TIMEOUT"
  printf '  "selftest": %s,\n' "$SELFTEST"
  printf '  "run_command": "%s"\n' "${RUN_CMD:-cargo xtask starry test qemu --arch riscv64 -c $CASE}"
  printf '}\n'
} > "$OUT/manifest.json"

echo "== run-exp: exp=$EXP_ID groups=[$ORDER] runs/group=$RUNS seed=$SEED selftest=$SELFTEST"

HDR="release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag"
RUN_NO=0
for G in "${EXP_GROUPS[@]}"; do
  for ((r=1; r<=RUNS; r++)); do
    RUN_NO=$((RUN_NO+1))
    ID=$(printf "%s-%03d" "$G" "$r")
    LOG="$OUT/logs/run-$ID.log"
    CSV="$OUT/raw/run-$ID.csv"
    META="$OUT/raw/run-$ID.meta"
    echo "-- run $RUN_NO: group=$G id=$ID"

    if (( SELFTEST )); then
      # 合成数据：group B 的第 2 个 run 故意制造超时，验证失败路径标记
      if [[ $G == B && $r == 2 ]]; then
        echo "[selftest] synthetic timeout" > "$LOG"
        echo "executed=80 skipped=20 late=10 planned=100" >> "$LOG"
        echo "$HDR" > "$CSV"
        STATUS=timeout
      else
        python3 - "$CSV" "$G" "$RUN_NO" "$SEED" <<'PYEOF'
import sys, random
csv_path, group, run_no, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
rng = random.Random(f"{seed}:{group}:{run_no}")
T = 10_000_000; base = 1_000_000_000
rows = []
k = 0
for k in range(100):
    rel = base + k * T
    jit = rng.randint(0, 400_000)
    st = rel + jit
    ex = rng.randint(700_000, 1_600_000)
    fin = st + ex + rng.randint(0, 300_000)
    rows.append(f"{rel},{st},{fin},{ex},{k},HC,LO,0")
open(csv_path, "w").write(
    "release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag\n" + "\n".join(rows) + "\n")
PYEOF
        echo "[selftest] synthetic run ok (100 samples)" > "$LOG"
        echo "executed=100 skipped=0 late=0 planned=100" >> "$LOG"
        STATUS=success
      fi
    else
      CMD=${RUN_CMD:-cargo xtask starry test qemu --arch riscv64 -c "$CASE"}
      set +e
      ( cd source/tgoskits && timeout "$TIMEOUT" bash -c "$CMD" ) > "$LOG" 2>&1
      RC=$?
      set -e
      if (( RC == 124 )); then STATUS=timeout
      elif (( RC != 0 )); then STATUS=invalid
      else STATUS=success
      fi
      # CSV 提取：优先标记块，回退数字开头的逗号行
      if grep -q '===CSV-BEGIN===' "$LOG" 2>/dev/null; then
        awk '/===CSV-BEGIN===/{f=1;next} /===CSV-END===/{f=0} f' "$LOG" > "$CSV"
      else
        grep -E '^[0-9]+(,[^,]+)+[[:space:]]*$' "$LOG" > "$CSV" || true
      fi
    fi

    # 统一补 CSV 头（提取块无表头时），空文件也留表头便于对齐
    if [[ -s $CSV ]] && ! head -1 "$CSV" | grep -q '^release_ns'; then
      printf '%s\n%s\n' "$HDR" "$(cat "$CSV")" > "$CSV.tmp" && mv "$CSV.tmp" "$CSV"
    elif [[ ! -s $CSV ]]; then
      echo "$HDR" > "$CSV"
    fi

    # 解析负载结束计数行（executed=.. skipped=.. late=.. planned=..）
    grep -E 'executed=[0-9]+ +skipped=[0-9]+.*planned=[0-9]+' "$LOG" | tail -1 > "$META" || \
      echo "executed=? skipped=? late=? planned=?" > "$META"

    echo "   status=$STATUS samples=$(( $(wc -l < "$CSV") - 1 ))"
    echo "$STATUS" > "$OUT/raw/run-$ID.status"
  done
done

# 汇总交给 analyze（存在则生成 summary.csv 与 report.md）
ANALYZE=tools/analyze/analyze.py
if [[ -f $ANALYZE ]]; then
  ARGS=( "$OUT" )
  [[ -n $DEADLINE ]] && ARGS+=( --deadline-ns "$DEADLINE" )
  python3 "$ANALYZE" "${ARGS[@]}" || echo "警告: analyze 失败，summary.csv 未生成（原始数据仍在 raw/）" >&2
else
  echo "提示: 未找到 $ANALYZE，跳过汇总。" >&2
fi

echo "== 完成: $OUT（manifest + raw + logs$( [[ -f $OUT/summary.csv ]] && echo ' + summary' )）"
echo "   git_sha=$GIT_SHA seed=$SEED"
