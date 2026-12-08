# D2 Benchmark Summary: D2-main-5a306d97

## Exp-A: Scheduling Latency & TTFM

| Load | S1 `T_Ability` P50 (s) | S1 `T_Ability` P99 (s) | S2 `T_Local` P50 (s) | S2 `TTFM` P50 (s) |
|---|---:|---:|---:|---:|
| idle | 0.440 | 4.086 | 17.702 | 7.089 |
| s4   | 0.572 | 0.770 | 25.490 | 9.074 |

## Exp-D: Mixed-Criticality Concurrency & Kernel

- `idle`: ok=6/15, `AI-DHR`=0.600, `T_Ability` P50/P99=460.9 / 476.5 ms
- `s4`: ok=3/15, `AI-DHR`=0.867, `T_Ability` P50/P99=731.9 / 2113.3 ms

## Exp-E: Control Smoothness & Precision

| Load | Nav Err P50 (mm) | RMS Jerk P50 (m/s^3) | Sample dt P99 (ms) |
|---|---:|---:|---:|
| idle | 0.00 | 21.652 | 176.13 |
| s4 | 0.00 | 15.373 | 330.13 |

