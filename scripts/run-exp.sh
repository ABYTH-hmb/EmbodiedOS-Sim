#!/usr/bin/env bash
# run-exp.sh — EmbodiedOS 实验运行器 v2（owner: xmj；GUIDE §12.6 实验配置 + 方案 §14.4）
#
# 用法:
#   bash scripts/run-exp.sh <exp-id> <groups> [runs] [选项]
#     <exp-id>   实验标识，产物落 build/exp/<exp-id>/（build/ 已 gitignore，原始数据不入库）
#     <groups>   A / B / C / C-S 之一或逗号组合（如 A,B,C,C-S；多组自动交错执行+种子化随机组序）
#     [runs]     每组独立 run 次数（正式实验 ≥30，GUIDE §12.6）
#
# 四组预设（定义唯一来源，严禁各组参数漂移；B 组额外的负载侧开关待 hmb 定稿后补）:
#   A    embodied feature 关闭，Fair 调度
#   B    FEATURES=starry-kernel/embodied；上游 Deadline/CBS + runtime_hi 预留，不开 LO/HI 联动
#   C    同 B feature + 画像准入 + LO/HI 恢复 + buffer/accel 联动
#   C-S  同 C，另设 ABLATION_SCHED_LINK=1 屏蔽下游联动
#
# 选项:
#   --case <case>    测试用例（默认 qemu/system/embodied-e2e）；实际命令优先 scripts/run-tests.sh
#   --cmd <cmd>      自定义运行命令（覆盖 --case；在 source/tgoskits 内执行）
#   --seed <n>       随机种子（缺省自动生成并记录）
#   --timeout <sec>  单 run 超时，默认 1200
#   --deadline <ns>  相对截止时间（纳秒），透传 analyze 计算违约率
#   --scene <name>   场景名/键（记入 manifest；正式实验四组必须同场景）
#   --target <desc>  目标描述（记入 manifest）
#   --load <params>  负载参数串（记入 manifest）
#   --selftest       空转自测（合成数据，不依赖内核/QEMU）
#
# 产物（build/exp/<exp-id>/）:
#   manifest.json    git SHA、上游 SHA、组别+feature+消融开关、scene/target/负载参数、
#                    seed、QEMU 版本、起止时间（GUIDE §12.6 manifest 最低清单）
#   raw/run-<G>-<NN>.csv/.meta/.status   每 run 原始样本与状态
#   logs/run-<G>-<NN>.log                每 run 完整控制台输出
#   summary.csv / report.md              tools/analyze 生成；定稿后拷关键文件进 evidence/
#
# CSV 约定不变：release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
#   测试用例输出用 ===CSV-BEGIN=== / ===CSV-END=== 包裹时优先采用，否则抓数字开头逗号行。
set -euo pipefail

EXP_ID=${1:?用法: run-exp.sh <exp-id> <A|B|C|C-S 的组合> [runs] [选项]}
EXP_GROUPS_ARG=${2:?缺少组别，例如 C 或 A,B,C,C-S}
shift 2
RUNS=10
if [[ $# -gt 0 && $1 =~ ^[0-9]+$ ]]; then RUNS=$1; shift; fi

CASE=qemu/system/embodied-e2e
RUN_CMD=""; SEED=""; TIMEOUT=1200; DEADLINE=""; SELFTEST=0
SCENE=${SEMANTIC_SCENE:-}; TARGET=""; LOADPARAMS=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --case)    CASE=$2; shift 2 ;;
    --cmd)     RUN_CMD=$2; shift 2 ;;
    --seed)    SEED=$2; shift 2 ;;
    --timeout) TIMEOUT=$2; shift 2 ;;
    --deadline) DEADLINE=$2; shift 2 ;;
    --scene)   SCENE=$2; shift 2 ;;
    --target)  TARGET=$2; shift 2 ;;
    --load)    LOADPARAMS=$2; shift 2 ;;
    --selftest) SELFTEST=1; shift ;;
    *) echo "未知选项: $1" >&2; exit 2 ;;
  esac
done
[[ $SEED =~ ^[0-9]+$ ]] || SEED=$(( $(od -An -N4 -tu4 /dev/urandom | tr -d ' ') % 1000000 ))

IFS=',' read -r -a EXP_GROUPS <<< "$EXP_GROUPS_ARG"

# ---- 四组预设（文件名用无连字符 token：C-S -> CS）----
group_preset() {  # 输出: "<display>|<FEATURES>|<额外环境变量>"
  case $1 in
    A)   echo "A||" ;;
    B)   echo "B|starry-kernel/embodied|" ;;
    C)   echo "C|starry-kernel/embodied|" ;;
    C-S) echo "C-S|starry-kernel/embodied|ABLATION_SCHED_LINK=1" ;;
    *)   return 1 ;;
  esac
}
TOKENS=(); PRESET_ENVS=()
for g in "${EXP_GROUPS[@]}"; do
  PRESET=$(group_preset "$g") || { echo "非法组别: $g（只允许 A / B / C / C-S）" >&2; exit 2; }
  DISP=${PRESET%%|*}; REST=${PRESET#*|}
  FEAT=${REST%%|*}; EXTRA=${REST#*|}
  if [[ $DISP == C-S ]]; then TOKENS+=(CS); else TOKENS+=("$DISP"); fi
  PRESET_ENVS+=("FEATURES=$FEAT${EXTRA:+ $EXTRA}")
done

# 多组：种子化 Fisher-Yates 洗牌组序；执行按 run 轮转交错（防温度/缓存趋势偏置）
if (( ${#TOKENS[@]} > 1 )); then
  RANDOM=$SEED
  for ((i=${#TOKENS[@]}-1; i>0; i--)); do
    # 注意不能用 ((j=...))：算术结果为 0 时返回非零，会被 set -e 杀死
    j=$(( RANDOM % (i + 1) ))
    t=${TOKENS[i]}; TOKENS[i]=${TOKENS[j]}; TOKENS[j]=$t
    t=${PRESET_ENVS[i]}; PRESET_ENVS[i]=${PRESET_ENVS[j]}; PRESET_ENVS[j]=$t
  done
fi
ORDER="${TOKENS[*]}"

# ---- manifest（GUIDE §12.6 最低清单）----
OUT="build/exp/$EXP_ID"
mkdir -p "$OUT/raw" "$OUT/logs"
GIT_SHA=$(git rev-parse HEAD 2>/dev/null || echo unknown)
UP_SHA=$(sed -n 's/^commit=//p' source/UPSTREAM_COMMIT.txt 2>/dev/null | head -1)
UP_SHA=${UP_SHA:-unknown}
{
  printf '{\n'
  printf '  "exp_id": "%s",\n' "$EXP_ID"
  printf '  "started_utc": "%s",\n' "$(date -u +%FT%TZ)"
  printf '  "git_sha": "%s",\n' "$GIT_SHA"
  printf '  "upstream_sha": "%s",\n' "$UP_SHA"
  printf '  "groups": "%s",\n' "$EXP_GROUPS_ARG"
  printf '  "group_order": "%s",\n' "$ORDER"
  printf '  "group_presets": {\n'
  for idx in "${!TOKENS[@]}"; do
    comma=","; [[ $((idx+1)) -eq ${#TOKENS[@]} ]] && comma=""
    printf '    "%s": "%s"%s\n' "${TOKENS[idx]}" "${PRESET_ENVS[idx]}" "$comma"
  done
  printf '  },\n'
  printf '  "runs_per_group": %d,\n' "$RUNS"
  printf '  "seed": %d,\n' "$SEED"
  printf '  "scene": "%s",\n' "${SCENE:-<未指定>}"
  printf '  "target": "%s",\n' "${TARGET:-<未指定>}"
  printf '  "workload_params": "%s",\n' "${LOADPARAMS:-<未指定>}"
  printf '  "timeout_s": %d,\n' "$TIMEOUT"
  printf '  "selftest": %s,\n' "$SELFTEST"
  printf '  "qemu": "%s",\n' "$(qemu-system-riscv64 --version 2>/dev/null | head -1 || echo unknown)"
  printf '  "run_command": "%s"\n' "${RUN_CMD:-auto: scripts/run-tests.sh case $CASE (无则 cargo xtask)}"
  printf '}\n'
} > "$OUT/manifest.json"

echo "== run-exp v2: exp=$EXP_ID groups=[$ORDER] runs/group=$RUNS seed=$SEED scene=${SCENE:-?} selftest=$SELFTEST"

HDR="release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag"
finish_run_files() {  # $1=csv $2=meta $3=log $4=status
  local CSV=$1 META=$2 LOG=$3 STATUS=$4
  if [[ -s $CSV ]] && ! head -1 "$CSV" | grep -q '^release_ns'; then
    printf '%s\n%s\n' "$HDR" "$(cat "$CSV")" > "$CSV.tmp" && mv "$CSV.tmp" "$CSV"
  elif [[ ! -s $CSV ]]; then
    echo "$HDR" > "$CSV"
  fi
  grep -E 'executed=[0-9]+ +skipped=[0-9]+.*planned=[0-9]+' "$LOG" | tail -1 > "$META" || \
    echo "executed=? skipped=? late=? planned=?" > "$META"
  echo "$STATUS" > "${META%.meta}.status"
}

# ---- 交错执行：外层 run 序号，内层组 ----
for ((r=1; r<=RUNS; r++)); do
  for idx in "${!TOKENS[@]}"; do
    G=${TOKENS[idx]}; GENV=${PRESET_ENVS[idx]}
    ID=$(printf "%s-%03d" "$G" "$r")
    LOG="$OUT/logs/run-$ID.log"; CSV="$OUT/raw/run-$ID.csv"; META="$OUT/raw/run-$ID.meta"
    echo "-- run $ID (env: $GENV)"

    if (( SELFTEST )); then
      if [[ $G == B && $r == 2 ]]; then
        echo "[selftest] synthetic timeout" > "$LOG"
        echo "executed=80 skipped=20 late=10 planned=100" >> "$LOG"
        echo "$HDR" > "$CSV"
        STATUS=timeout
      else
        python3 - "$CSV" "$G" "$r" "$SEED" <<'PYEOF'
import sys, random
csv_path, group, run_no, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
rng = random.Random(f"{seed}:{group}:{run_no}")
T = 10_000_000; base = 1_000_000_000
rows = []
for k in range(100):
    rel = base + k * T
    st = rel + rng.randint(0, 400_000)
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
      # 真实命令：优先 scripts/run-tests.sh（hmb/lcr 分支），无则回退 cargo xtask
      if [[ -n $RUN_CMD ]]; then CMD=$RUN_CMD
      elif [[ -x scripts/run-tests.sh ]]; then CMD="bash scripts/run-tests.sh case $CASE"
      else CMD="cargo xtask starry test qemu --arch riscv64 -c $CASE"; fi
      set +e
      ( cd source/tgoskits && env $GENV timeout "$TIMEOUT" bash -c "$CMD" ) > "$LOG" 2>&1
      RC=$?
      set -e
      if (( RC == 124 )); then STATUS=timeout
      elif (( RC != 0 )); then STATUS=invalid
      else STATUS=success
      fi
      if grep -q '===CSV-BEGIN===' "$LOG" 2>/dev/null; then
        awk '/===CSV-BEGIN===/{f=1;next} /===CSV-END===/{f=0} f' "$LOG" > "$CSV"
      else
        grep -E '^[0-9]+(,[^,]+)+[[:space:]]*$' "$LOG" > "$CSV" || true
      fi
    fi
    finish_run_files "$CSV" "$META" "$LOG" "$STATUS"
    echo "   status=$STATUS samples=$(( $(wc -l < "$CSV") - 1 ))"
  done
done

ANALYZE=tools/analyze/analyze.py
if [[ -f $ANALYZE ]]; then
  ARGS=( "$OUT" )
  [[ -n $DEADLINE ]] && ARGS+=( --deadline-ns "$DEADLINE" )
  python3 "$ANALYZE" "${ARGS[@]}" || echo "警告: analyze 失败（原始数据仍在 raw/）" >&2
else
  echo "提示: 未找到 $ANALYZE" >&2
fi

echo "== 完成: $OUT（正式定稿后把 summary.csv/report.md/关键日志拷入 evidence/<exp-id>/）"
echo "   git=$GIT_SHA upstream=$UP_SHA seed=$SEED"
