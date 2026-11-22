# Guest运行时基线与验收结论

更新日期：2026-11-22

本文合并lcr在2026-11-16至11-18期间的Controller、runner、SPSC、pipe/background、原生A/B、rootfs/G0和CSV交接记录。详细开发过程仍可从Git历史查看；本文件只保留最终代码边界、可复现入口、实测结论和未完成项。

## 1. 实现范围

代码集中在`source/tgoskits/apps/starry/embodied-runtime/`：

- `edge-agent/`：Bridge协议、任务/序号检查、分段动作、视觉颜色检测；
- `workloads/`：Controller、Sensor、Perception、Background、runner、SPSC ring和pipe对照；
- `telemetry/`：CSV v1、CPU校准和A/B导出；
- `tests/`：host契约、真实guest入口、G0和失败传播检查。

对应提交：

| 提交 | 内容 |
| --- | --- |
| `2c0f383` | 周期Controller、绝对释放、线程CPU时间和过载跳过 |
| `aae4857` | fork/exec runner、READY/GO共同起点和有界回收 |
| `5aff0d4` | 有界SPSC、回绕、满丢新帧和CSV v1 |
| `287f90e` | Background、真实pipe复制、CPU校准和失败回收 |
| `208d383` | 原生Deadline/affinity A/B、单CPU入口、feature与G0 |

这些是Guest负载和测量基线，不等于内核画像、buffer配额或accel联动已经接入。

## 2. 运行与数据契约

Controller使用`CLOCK_MONOTONIC`绝对周期释放和`CLOCK_THREAD_CPUTIME_ID`测量工作量。错过的计划点按规则标为skipped，不重置epoch或伪造赶跑。CPU时钟失败、倒退或无有界进展均非零退出。

Sensor与Perception通过WL04多槽SPSC传递固定payload。生产者只在空槽写入，消费者完成校验后释放；满时丢弃本次新帧，不覆盖在读数据。pipe组实际传递272字节packet，SPSC仅保留同容量准入和metadata，因此不是“纯pipe”或内核零拷贝证明。

runner只管理自己记录的直接子进程。失败时先TERM，短宽限后必要时KILL，再有界`waitpid`回收；禁止全局`pkill`。Background使用固定工作集和有限CPU工作，限制的是该程序的测试参数，不是内核强制RSS、地址空间或物理页配额。

CSV v1分别保存Controller job与frame记录。分析器校验源码身份、表头、序号、计划网格、CRC、时间区间、计数守恒和汇总；存在drop时不能只保留成功帧。

## 3. 最终定向验证

最终G0入口覆盖三种真实guest配置：

1. 单CPU、embodied feature关闭；
2. 单CPU、embodied feature开启；
3. 原4CPU、feature关闭并保留Deadline准入拒绝负例。

每次配置执行23个内部场景、4项合同检查和设备证明。五个正式程序均安装并检查可执行；feature关闭时`/dev/embodied`不存在，开启时只读GET_VERSION/GET_INFO核对ABI v1和结构长度。G0四项机器检查通过，但没有执行全仓库全部system用例，也没有完成缺少AArch64 musl工具链的完整跨架构Clippy矩阵。

单CPU主基线中A/B各运行100个Controller job和32帧，均无跳过、迟到或丢帧，子进程全部回收。单轮观察到A响应P99约5.0026ms、B约1.6198ms。A同时使用Fair+pipe，B同时使用原生Deadline+shm，因此该单轮不能把差异单独归因于调度，也不构成统计显著性或硬实时保证。

慢消费者场景中32个计划帧消费6帧、满丢26帧，已发布帧全部排空；这证明有界满丢规则可观察，不代表高服务质量。

## 4. 已知限制

- 默认1ms CPU目标没有稳定满足“每个样本误差均小于10%”；严格校准返回3并保留超差样本。
- 最终20ms探针31/32在10%内，最大误差约10.337%，仍不能宣称严格门禁通过。
- 原生A/B只有功能连通轮次，正式实验仍需固定变量、随机组序并进行每组至少30次独立run。
- 当前Sensor/Perception使用确定payload和CRC，不是真实摄像头或AI模型。
- 用户态SPSC/pipe不是受管buffer、DMA零拷贝、NPU或job lease实现。
- 单CPU拓扑用于满足上游root-domain Deadline准入，不等于IRQ、内存或设备隔离。

## 5. 复现入口

在仓库根目录加载Rust和交叉工具链后：

```bash
cd source/tgoskits

# 真实guest运行时、A/B和G0
python3 apps/starry/embodied-runtime/tests/run_guest.py \
  --single-cpu --embodied-feature off --log ../../build/logs/native-g0-off.log
python3 apps/starry/embodied-runtime/tests/run_guest.py \
  --single-cpu --embodied-feature on --log ../../build/logs/native-g0-on.log
python3 apps/starry/embodied-runtime/tests/run_guest.py \
  --embodied-feature off --log ../../build/logs/native-g0-smp.log

# Host定向检查
python3 apps/starry/embodied-runtime/tests/test_controller.py --build ../../build/controller-host -v
python3 apps/starry/embodied-runtime/tests/test_runner.py --build ../../build/controller-host -v
python3 apps/starry/embodied-runtime/tests/test_spsc.py --build ../../build/controller-host -v
python3 apps/starry/embodied-runtime/tests/test_loads.py --build ../../build/controller-host -v
```

正式原始日志、CSV、JSON和镜像放`build/`或比赛材料包，不提交Git。提交仓库只保存源码、校验器、少量关键evidence和如实的限制说明。

## 6. 下一步

合并hmb内核创新后，让真实Controller/Perception负载注册画像并使用buffer/accel接口；保持B组预算和场景不变，建立A=fair、B=原生Deadline/CBS、C=完整联动、C-S=关闭联动的正式对照。CPU精度问题必须单独报告，不能通过放宽阈值、删除样本或增加某一组预算制造优势。
