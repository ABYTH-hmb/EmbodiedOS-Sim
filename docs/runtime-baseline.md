# Guest Runtime与内核创新测试

更新日期：2026-11-25

本文只保留当前仍使用的代码边界、测试入口和表述限制。早期单CPU G0包装层已经删除；历史开发过程可从Git记录查看。

## 1. 代码边界

- `apps/starry/embodied-runtime/edge-agent/`：运行在StarryOS Guest中的常驻Agent，负责Bridge协议、任务序号、分段动作、Mission和视觉计算。
- `apps/starry/embodied-runtime/workloads/`：Sensor、Perception、Controller和Background负载，以及SPSC/pipe传输。
- `apps/starry/embodied-runtime/telemetry/`：CSV、CPU校准和A/B结果检查。
- `os/StarryOS/kernel/src/embodied/`：画像调度、模式切换、buffer和accel内核实现。

## 2. 保留的有效测试

| 测试 | 验证内容 |
| --- | --- |
| `qemu/system/embodied-sched` | HC/SC/AI/BE画像、准入、计账、LO/HI恢复，以及Linux Fair与EDF/CBS对比 |
| `qemu/system/embodied-buffer` | Linux malloc无类别配额与受管Buffer配额/HC预留对比，以及generation句柄和回滚 |
| `qemu/system/embodied-accel` | Linux FIFO与关键级+deadline队列对比，以及容量、取消、超时和软件后端 |
| `qemu/system/embodied-e2e` | 调度模式与buffer/accel联动、消融开关和恢复 |
| `qemu/system/embodied-runtime` | 真实Guest多进程负载、SPSC、pipe和失败回收 |
| `embodied-bridge` | Host Bridge与Guest Agent协议和重连 |

## 3. 运行方式

在仓库根目录执行：

```bash
# 顺序运行三个创新点的Linux A/B场景
bash scripts/run-tests.sh innovations

# 也可以单独运行
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-buffer
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-accel
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-runtime
```

需要校验Runtime源码指纹时：

```bash
cd source/tgoskits
FEATURES="starry-kernel/embodied" \
  python3 apps/starry/embodied-runtime/tests/run_guest.py \
  --log ../../build/logs/embodied-runtime.log
```

## 4. 当前证据

2026-11-25在同一个SMP=4 QEMU环境顺序完成三组对比：

- 创新点1调度：8个背景线程、每组120个控制Job。EDF/CBS相对Linux Fair的响应p95、p99和p99抖动分别降低75.77%、76.38%和84.03%。两组均有120次deadline miss，因此只证明尾延迟和抖动改善。
- 创新点2 Buffer：同样进行4次1 MiB Sensor申请。Linux malloc接受4次并越过逻辑预算，没有类别隔离；受管Buffer接受3次，第4次以`EDQUOT`拒绝，HC预留仍可用。
- 创新点3 Accel：BE 500 ms先占单槽，SC 250 ms先排队，HC 20 ms后排队。Linux FIFO按BE→SC→HC完成，HC响应779.56 ms并错过700 ms期限；受管队列按BE→HC→SC完成，HC响应526.37 ms、无miss。HC改善32.48%，代价是SC响应增加约3.64%。
- 三项联动：最近有效`embodied-e2e`记录为2026-11-23通过，精简后尚未重新回归。

本轮原始日志位于`build/logs/tests-20261124T185445Z/`（目录时间戳使用UTC）。

## 5. 表述限制

- QEMU结果用于相对比较，不代表真实硬实时保证。
- accel当前是软件模拟，不代表真实NPU加速。
- 用户态SPSC/pipe不能等同于DMA零拷贝。
- 当前测试中Fair与EDF/CBS均发生deadline miss，因此创新点1现阶段证明的是尾延迟和抖动改善，不宣称已经消除miss。
- 正式比赛数据仍需固定配置、交错顺序并进行多次独立运行。
