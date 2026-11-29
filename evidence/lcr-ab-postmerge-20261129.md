# lcr A/B/C/CS 四组数据（合并 hmb 新线之后，2026-11-29）

来源: build/exp/ab-lcr-20261129（一次 boot，5 run/组/档，每 run 100 job）
命令: FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
      bash scripts/run-tests.sh case embodied-ab-1cpu
结果: PASS rc=0 613s；40 个块全部 rc=0

R = finish - release（每周期可控时延），J = start - release（唤醒延迟），
E = exec（每 job 实际占用 CPU）。单位毫秒；miss_rate = (违约 + skipped) / planned。

| 组 | 有效 job | planned | skipped | 违约 | miss_rate | R p50 | R p95 | R p99 | R max | J p50 | E p50 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 483 | 500 | 17 | 17 | 6.80% | 4.391 | 9.205 | 12.930 | 21.670 | 1.234 | 1.005 |
| AO | 441 | 500 | 59 | 59 | 23.60% | 6.873 | 13.181 | 17.293 | 19.749 | 1.213 | 2.005 |
| B | 494 | 500 | 6 | 6 | 2.40% | 1.543 | 2.944 | 10.497 | 13.882 | 0.459 | 1.004 |
| BO | 500 | 500 | 0 | 0 | 0.00% | 2.491 | 3.221 | 4.196 | 9.234 | 0.453 | 2.003 |
| C | 492 | 500 | 8 | 6 | 2.80% | 1.573 | 3.070 | 10.646 | 33.008 | 0.433 | 1.003 |
| CO | 499 | 500 | 1 | 1 | 0.40% | 2.571 | 3.371 | 4.714 | 10.438 | 0.454 | 2.003 |
| CS | 485 | 500 | 15 | 15 | 6.00% | 1.569 | 3.215 | 11.556 | 13.305 | 0.431 | 1.004 |
| CSO | 497 | 500 | 3 | 3 | 1.20% | 2.526 | 3.478 | 4.805 | 12.557 | 0.416 | 2.003 |

A classes= ['unmanaged'] modes= ['NA']
AO classes= ['unmanaged'] modes= ['NA']
B classes= ['unmanaged'] modes= ['NA']
BO classes= ['unmanaged'] modes= ['NA']
C classes= ['HC'] modes= ['HI', 'LO', 'RECOVERING']
CO classes= ['HC'] modes= ['HI', 'LO', 'RECOVERING']
CS classes= ['HC'] modes= ['HI', 'LO', 'RECOVERING']
CSO classes= ['HC'] modes= ['LO']
