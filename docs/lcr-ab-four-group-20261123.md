# 四组对照实验报告（A / B / C / CS，lcr 侧）

日期：2026-11-23
实验目录：`build/exp/ab-lcr-20261123`（7 次 boot 累积，32 run/组）
用例：`qemu/system/embodied-ab`，入口 `test-suit/starryos/embodied-ab-1cpu`（`max_cpu_num = 1`、`-smp 1`）
基线提交：`429c97e`（用例与屏障修复）、`8eed94d`（K1/K2/K3 内核增量）
分析链：`tools/analyze/split_ab.py` → `tools/analyze/analyze.py --deadline-ns 10000000`

## 1. 组定义

| 组 | 调度（perception/controller） | 传输 | `/dev/embodied` | 说明 |
|----|------------------------------|------|------------------|------|
| A | Fair | pipe（每帧 272 B 复制，`pipe_write_bytes=8704`、`copied_payload_bytes=16384`/run） | 无 | 改动前的基线 |
| B | `SCHED_DEADLINE` runtime 4 ms、deadline = period = 10 ms | memfd 共享（`pipe_write_bytes=0`） | 无 | 原生实时调度 |
| C | 同 B | 同 B | REGISTER + 每周期 `JOB_BEGIN/JOB_END` + 2 ms 画像预算 + 配额对象 | 完整受管 |
| CS | 同 B | 同 B | 同 C + `ABLATION_SCHED_LINK` | 消融 |

- 负载档位：`nominal` = 控制器每周期 1 ms 忙等；`overload` = 2 ms（周期均为 10 ms，100 job/run）。
- 每 run 另含 sensor（fair，1 frame/10 ms）、background（1 MiB `calloc` + 每字节触碰 + pipe 发送，10 ms 周期）。
- 每组每档 32 个独立 run（7 次 boot × 2 或 5 轮；组顺序按轮次旋转 `(gi + run) % 4`，避免固定顺序偏置）。

## 2. 结果（32 run / 组，deadline = 10 ms）

| 组 | jobs | skipped | 违约 | miss_rate | R p50 | R p95 | R p99 | R max | J p50 | E p50 |
|----|------|---------|------|-----------|-------|-------|-------|-------|-------|-------|
| A（nominal） | 3177 | 23 | 22 | 1.41% | 3.923 ms | 6.965 ms | 9.320 ms | 22.49 ms | 1.137 ms | 1.005 ms |
| AO（overload） | 3050 | 150 | 148 | 9.31% | 6.342 ms | 9.961 ms | 13.277 ms | 26.01 ms | 1.170 ms | 2.005 ms |
| B（nominal） | 3196 | 4 | 3 | 0.22% | 1.473 ms | 1.907 ms | 2.397 ms | 21.42 ms | 0.433 ms | 1.003 ms |
| BO | 3196 | 4 | 4 | 0.25% | 2.439 ms | 2.752 ms | 3.138 ms | 11.86 ms | 0.404 ms | 2.003 ms |
| C（nominal） | 3199 | 1 | 1 | 0.06% | 1.536 ms | 1.971 ms | 2.472 ms | 11.93 ms | 0.436 ms | 1.003 ms |
| CO | 3200 | 0 | 0 | **0.00%** | 2.510 ms | 2.833 ms | 3.355 ms | 6.49 ms | 0.413 ms | 2.003 ms |
| CS（nominal） | 3200 | 0 | 0 | 0.00% | 1.537 ms | 1.956 ms | 2.460 ms | 9.17 ms | 0.433 ms | 1.003 ms |
| CSO | 3196 | 4 | 4 | 0.25% | 2.514 ms | 2.861 ms | 3.493 ms | 14.83 ms | 0.411 ms | 2.003 ms |

`R` = finish − release（响应时间），`J` = start − release（启动延迟），`E` = exec（线程 CPU 时间），单位均为 ns，表中换算为 ms。`miss_rate = (违约 + skipped) / planned`，`planned` 取自每次 run 的 `CONTROLLER_SUMMARY planned=100`。

## 3. 结论

1. **原生实时调度是主导项**：B 相对 A，p50 响应 3.923 → 1.473 ms（−62.5%），p99 9.320 → 2.397 ms（−74.3%），启动延迟 1.137 → 0.433 ms（−61.9%），违约率 1.41% → 0.22%。
2. **过载下差距扩大**：A 组在 2 倍负载时 9.31% 违约、p99 13.28 ms（超过 10 ms 截止期）；B/BO 与 C/CO 的违约率 ≤0.25%，p99 ≤3.5 ms。
3. **受管机制的开销可忽略**：C 相对 B，p50 +4.3%（+63 µs）、p99 +3.1%（+75 µs），换来的是每周期 2 次记账 ioctl、画像准入、配额对象与代际句柄；且 CO 组（2 倍负载 + 受管）实现 **0/3200 违约**，是所有组里最好的。
4. **消融组符合预期**：CS/CSO 与 C/CO 的时延分布基本重合（p50 1.537 vs 1.536 ms），说明 `ABLATION_SCHED_LINK` 只影响降级观测面、不影响调度路径——消融开关本身没有副作用。

## 4. 口径与限制（答辩必须说明）

1. **不是硬实时证明**：`R p99` 是 3200 个样本的分位数，`R max` 是观测最大值，不等于 WCET；没有做最坏执行时间分析。
2. **Deadline 的 `runtime` 是预约参数**（4 ms），不是实测执行量上界；B 组的 `E p50` 仍是 1.003 ms（nominal）说明负载远小于预约。
3. **单 CPU 入口**：4 vCPU 入口下 `sched_setattr(SCHED_DEADLINE)` 返回 `EBUSY`（上游 root domain 要求 Deadline 的 affinity 覆盖全部在线 CPU），因此 B/C/CS 只能在 `max_cpu_num = 1` 的入口跑；A 组同样在该入口，四组可比。
4. **QEMU/TCG 环境**：所有数字是虚拟化环境（QEMU 8.2.2 + RISC-V TCG，`AX_SCHEDULER_TICK_MS=10`）下的相对比较，绝对值不代表真机；比较的是同一环境内的组间差异。
5. **A 组的 skipped**：Fair 组在 `expired=(finish-epoch)/period` 落后时会跳帧（这是被测负载自身的契约，不是机制缺陷），因此 AO 只有 3050 个样本。
6. **C 组的降级未在本实验触发**：C 的画像预算 2 ms、实际 work 1–2 ms，`mode_final=LO` 恒定；LO→HI→RECOVERING 的降级证据来自 `qemu/system/embodied-runtime` 的 `managed_case`（`MODE_OBSERVED controller-hi mode=1`）与 hmb 的 `g3-embodied-e2e.log`（BE 在 HI 下 `EDQUOT`）。

## 5. 复现

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
export FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1
bash scripts/run-tests.sh case embodied-ab-1cpu          # 单次 boot ~8 min（含 360 s 内核重编）
L=build/logs/tests-<ts>/embodied-ab-1cpu.log
python3 tools/analyze/split_ab.py "$L" build/exp/my-exp --run-offset 0
python3 tools/analyze/analyze.py build/exp/my-exp --deadline-ns 10000000
```

多次 boot 累积时把 `--run-offset` 依次设为 0、5、10…（每次 boot 每组每档 5 run）。

## 6. 产物

- `build/exp/ab-lcr-20261123/raw/run-<G>-<NN>.csv`：256 个 job 级 CSV（8 序列 × 32 run）。
- `build/exp/ab-lcr-20261123/summary.csv`、`report.md`：`analyze.py` 输出（每 run 一行 + 每组聚合行）。
- `build/exp/ab-lcr-20261123/logs/boot-00..07.log`：7 次 boot 的完整 guest 日志。
- 仓库内快照：`evidence/lcr-ab-summary-20261123.csv`、`evidence/lcr-ab-report-20261123.md`。
