# D2 Benchmark Summary: L0-014

## Exp-A: Scheduling Latency & TTFM

| Load | S1 `T_Ability` P50 (s) | S1 `T_Ability` P99 (s) | S2 `T_Local` P50 (s) | S2 `TTFM` P50 (s) |
|---|---:|---:|---:|---:|
| idle | 0.240 | 4.333 | 13.522 | 3.969 |
| s4   | 0.245 | 0.479 | 21.211 | 4.342 |

## Exp-C: Vision AoI & Freshness Gate

- Pipeline `P2A` P50: `0.596s`, `AoI` P50/P99: `0.560s / 4.260s`

| Gate Mode | Status | SAR | Stale Drift P50 (mm) |
|---|---|---:|---:|
| none | completed | 0.00 | 500.00 |
| user | completed | 1.00 | 0.00 |

## Exp-D: Mixed-Criticality Concurrency & Kernel

- `idle`: ok=5/15, `AI-DHR`=0.667, `T_Ability` P50/P99=245.1 / 303.3 ms
- `s4`: ok=5/15, `AI-DHR`=0.667, `T_Ability` P50/P99=262.2 / 308.2 ms

## Exp-E: Control Smoothness & Precision

| Load | Nav Err P50 (mm) | RMS Jerk P50 (m/s^3) | Sample dt P99 (ms) |
|---|---:|---:|---:|
| idle | 0.00 | 31.950 | 61.39 |
| s4 | 0.00 | 21.609 | 74.75 |

## Exp-F: Safety Interception & Fault Tolerance

- `Safe-Stop Rate`: `1.00`, `stop_ack`: `8.2 ms`, `stopping_dist`: `0.40 mm`
- `Duplicate Violations`: `0`, `Invalid Contract Rejected`: `True`

