# lcr 原生 sched_setattr / affinity 与同 HI 预算 A/B 实现报告

开发开始：2026-11-17；验证与交付：2026-11-18（北京时间）。目录：`/home/oslab/core_race/EmbodiedOS-Sim`；本次基线提交`287f90e`，分支lcr。按会话约定只保留本地提交，不推送、不向队友发送消息。

## 1. 结论与实现边界

已完成真实原生调度/亲和性接入，并在合法的单CPU拓扑中取得A与B各一轮数据；相同HI预算、完整画像、原生回读、帧完整性和回收检查通过。**CPU目标1ms的全样本10%精度仍未稳定达标**，本次没有把该保留项改成通过。

这一步把前面已完成的Controller测量、四进程启动、SPSC共享与pipe复制、Background干扰接到**真实原生调度接口**。B调用现有内核SCHED_DEADLINE，未接入Embodied注册、LO/HI状态机或关键级授权；CSV中的unmanaged/NA因此仍然准确。

本次内核代码的变化仅是用户额外授权的最小embodied feature门控，详见另一份rootfs/G0报告。没有修改上游EDF/CBS、调度热路径、计账或准入规则，没有用用户态模拟Deadline成功。

## 2. 为什么前面几步之后需要做这一步

此前四个工作负载可以同时运行，但默认都是Fair。仅有“所有进程正常退出”，不能证明Deadline策略已设置，也不能把共享内存收益归给新内核管理机制。

A提供基础对照，B利用上游原生Deadline和共享内存，未来C再接入Embodied三项机制。B是必要的强基线：若将来只比较A和C，可能把上游已有调度或共享内存的效果算成我们的创新。

本轮仍是可核验的负载烟测；Perception目前处理固定payload并核对CRC，不是真实神经网络推理，Controller还未读取Perception摘要，尚未形成机器人闭环。数据队列按FIFO顺序消费，但后续AI job队列和关键性仲裁没有在本轮实现。

## 3. A/B具体怎样配置

| 项目 | A组 | B组 |
| --- | --- | --- |
| Sensor | Fair，CPU0 | Fair，CPU0 |
| Perception（必要SC角色） | Fair，CPU0 | 原生Deadline，CPU0，runtime=2ms、D=T=10ms |
| Controller（HC角色） | Fair，CPU0 | 原生Deadline，CPU0，runtime=2ms、D=T=10ms |
| Background | Fair，CPU0 | Fair，CPU0 |
| 数据内容通路 | 实际pipe write/read | 原生memfd共享payload |
| 共同逻辑容量 | SPSC 4槽、256B payload、32个计划帧 | 相同 |
| Controller实际工作画像 | 100个计划job，目标1ms、周期10ms | 相同 |
| Background画像 | 1MiB工作集，目标1ms/10ms，上限1000周期、可提前停止 | 相同 |
| 整轮期限 | 3000ms | 相同 |
| Embodied管理/模式 | 不注册，NA | 不注册，NA |

`--runtime-hi-ns`默认2000000。**A记录同一HI预算画像，但Fair没有CBS预约；B才把该数值提交为原生runtime。** 保持同预算不是把Fair变成Deadline，更不是把执行目标、预约预算和截止时间混成同一个数值。

B两个预约各为2ms/10ms，名义合计预约40%单核容量；仍由原生准入决定是否接受。本次没有实现项目层U_cap/双层准入，也不以40%算式替代完整可调度性证明。HC/SC只是解释这两个实验角色的标签，不是内核已认证的受管画像。Sensor本轮是Fair采集源，没有单独的SC预约。

Perception的2ms/10ms是服务器预约参数，**不是**其CRC消费循环被改成每10ms一次，也不是WCET。两组相同预触碰/工作集行为；没有额外声称mlock、设备DMA或端到端零拷贝。

## 4. 实际设置和核验的流程

```mermaid
flowchart TD
    R[runner创建共享配置与四个child] --> I[每个peer打开fd并完成初始化]
    I --> P[绑定CPU并调用sched_setattr]
    P --> V[回读sched_attr与affinity]
    V -->|全部匹配| READY[发布READY]
    V -->|错误或不匹配| FAIL[非零退出，父终止并回收整轮]
    READY --> GO[共同epoch与GO]
    GO --> W[原有CPU工作与Sensor到Perception数据流]
    W --> END[前台结束后停止Background并回收]
    END --> O[成功才输出四条RUNNER_SCHED与CSV]
```

新增`workloads/native_sched.c/h`集中处理当前peer的设置。先绑定，再设策略，最后回读；调用pid=0，不修改父管理进程或其他进程。采用raw syscall，避免交叉libc中部分调度包装为ENOSYS桩件的影响。

`sched_attr`使用固定宽度字段的Linux v1布局，静态检查56字节和runtime偏移24；flags/nice/priority清零。Deadline请求runtime=C_HI、deadline=period=10ms。随后读回策略和预约参数，并检查完整CPU mask恰好只有指定CPU；不能只比较申请参数或只看返回0。

每个peer独占写自己的observed记录，随后以Release发布ready_ns；父Acquire观察READY时间，成功结束后打印回读值。没有在测量循环反复set_policy，避免重置CBS账本或额外扰动。

任一设置/回读失败就不发布READY、不进入GO。父沿用已有TERM→KILL→有界WNOHANG回收，整轮失败；绝不静默回退Fair。Controller在peer启动后重新读取实际policy，所以B的CSV配置会记录6，而不是初始化阶段的旧Fair值。

## 5. 为什么使用独立单CPU配置

首轮4vCPU测试中A通过，B在READY前收到EBUSY并4/4回收。追踪完整调用链发现：

`sys_sched_setattr → apply_scheduler_update → ThreadHandle::set_policy → set_thread_policy → RootDomainGuard::deadline_reservation_for`

上游`components/ax-task/src/sched/system/task_system/root_domain/mod.rs`要求Deadline的affinity覆盖全部在线CPU。4个在线CPU时只允许CPU0的mask不满足该条件；`DeadlineAffinity`被Starry映射为EBUSY。

最初只看syscall前端而推断Starry没有此约束不充分，已根据真实运行与后端源码更正。Linux v6.12同样有root-domain覆盖检查，但具体错误码及实现细节不能据此概括为完全等价。[固定Linux源码](https://github.com/torvalds/linux/blob/v6.12/kernel/sched/syscalls.c)

解决方式是新增显式`test-suit/starryos/embodied-baseline`，同时固定**构建max_cpu_num=1、QEMU -smp1**。这样CPU0 mask覆盖整个在线域，仍通过原生准入。没有只改QEMU核数、只改测试期待、扩大实际mask或修改上游检查。

原4CPU入口保留，B按预期拒绝，并检查epoch=0、全部start_ns=0、无帧CSV、无成功调度记录、4个child全部回收。两个拓扑分开记录，不能拿4CPU的A与1CPU的B拼成一对。

## 6. 运行结果

以下主基线只取**同一次单CPU、feature关闭启动**中的A/B各一轮；feature开启的另一对只用于开关回归，分别保留，不合并成正式重复实验。

| 运行 | 已执行/计划 | skipped / late | P95响应 | P99响应 | P99启动抖动 | CPU误差超10% |
| --- | --- | --- | --- | --- | --- | --- |
| off（主基线） / A | 100 / 100 | 0 / 0 | 4.1602ms | 5.0026ms | 1.8208ms | 5 / 100 |
| off（主基线） / B | 100 / 100 | 0 / 0 | 1.4792ms | 1.6198ms | 0.6064ms | 0 / 100 |
| on（回归） / A | 100 / 100 | 0 / 0 | 4.8866ms | 5.7475ms | 2.3981ms | 6 / 100 |
| on（回归） / B | 100 / 100 | 0 / 0 | 1.4792ms | 1.6320ms | 0.6105ms | 1 / 100 |

主基线两组未按期服务率均0；B的Controller与Perception均实际回读为policy=6，runtime=2000000ns、deadline=period=10000000ns；Sensor/Background为policy=0。四个角色mask均只有CPU0。两组父进程均记录spawned=4/reaped=4，全部正常退出。

主基线A/B均32帧发布并消费、0丢新帧，CRC/全部payload通过。A的数据pipe写/读各8704B，两个用户↔pipe边界payload合计16384B；B三项复制计数为0。B的0是本程序边界计数，不是实际设备端到端零拷贝证明。Background按父stop主动结束，其自有工作集均1MiB。

三份完整日志的严格CPU校准均返回3（存在超10%样本）。主基线B这100个样本虽全部在10%内，开启feature的B仍有1/100超差，所以不宣称精度问题已经解决。四CPU入口的B在GO前按原生规则拒绝，epoch=0、start全0、无帧CSV、4/4回收，负例合同通过；没有把该拒绝当成正向B数据。


## 7. 结果能说明什么，不能说明什么

成功回读policy=6和完整预约参数，证明本轮B走到了现有内核Deadline状态；单CPU mask证明四个角色共享同一CPU竞争条件。数据CRC/序号核验与复制计数证明两条内容通路有实际差异。退出/回收记录使下一轮不会被这轮遗留子进程污染。

A/B一轮可以证明设置、运行、记录和数据格式连通，不能提供统计显著收益。A/B同时改变调度与数据通路，单轮响应差异不能单独归因于调度；正式评估需每配置>=10独立run、随机组序、保留失败，并另做固定transport的单模块对照。

32帧、1ms帧周期的数据阶段约32ms，而100个10ms控制周期约1s；同一epoch启动不等于四类负载全程都持续工作。

没有证明10ms硬实时、WCET、跨核隔离或未来每次响应上界。CPU目标1ms仍有超差；即使某轮B全部样本在10%内，也不是上一阶段精度问题已永久解决。C_HI是CPU预约，不是控制工作函数永不超调的承诺。

## 8. 代码、数据和格式要求

新增native_sched负责接口；shared/WL04携带组别/预算与每角色回读；runner负责选组、保持同配置、启动和回收；Controller记录实际策略。CMake与run_guest组合源码SHA同时增加新文件，五个程序必须统一重建，拒绝混用WL03二进制。

CSV v1的jobs八列、frames十列不变。RUNNER_CONFIG扩展baseline/cpu/runtime_hi_ns；成功后增加RUNNER_SCHED七字段。Fair回读runtime属于其原生slice字段，不应解释成HI预约。新的原生策略不等于Embodied注册，所以task_class仍unmanaged，mode仍NA。

`telemetry/ab_v1.py`从同一原始日志唯一的baseline-A/B块提取数据，先执行既有frame与CPU规则，再检查四角色回读、HI参数、完整工作画像和源码一致性。只允许baseline/transport/policy按组变化，错预算/策略/身份必须拒绝且不创建成功目录。导出每组jobs.csv、frames.csv、manifest.json及总manifest。

新增元数据仍是lcr侧约定。交给xmj的内容应包括规范、原始日志、每组CSV和manifest、拓扑说明及严格CPU失败结果；本次没有修改xmj的tools，也未向外发送消息。

## 9. 怎样复现

在WSL仓库根目录先`source build/wsl-env.sh`，再进入`source/tgoskits`：

```bash
python3 apps/starry/embodied-runtime/tests/run_guest.py --single-cpu --embodied-feature off --log ../../build/logs/native-g0-off-20261117.log
# feature开/关、原4CPU回归的完整命令见rootfs/G0报告。
```

已安装五个程序的**单CPU**guest内：

```sh
wl-runner --baseline A --cpu 0 --runtime-hi-ns 2000000
wl-runner --baseline B --cpu 0 --runtime-hi-ns 2000000
```

从原始日志导出（输出目录必须不存在）：

```bash
APP=source/tgoskits/apps/starry/embodied-runtime
python3 "$APP/telemetry/ab_v1.py" --log build/logs/native-g0-off-20261117.log --out build/native-ab-recheck --expected-source-sha e5040e02cab76523de7a526269d1e550483c26c35ed8a8a149f9f8de7c19a3b1 --run-id native-recheck-01 --environment starry-qemu-riscv64-smp1
```

独立运行这两条guest命令不会自动生成CASE标记；成对导出直接使用上述测试入口产生的完整日志。host Linux缺少CAP_SYS_NICE或不满足root-domain覆盖时B应明确失败，不能用host失败替代guest成功，也不能放宽成跳过。

## 10. 下一步

先把本次单CPU的合法B基线和4CPU拒绝条件交给hmb，确定后续受管CPU/CPU域方案；当前“4核guest内只绑CPU0”的设想不能直接绕过现有原生准入。与xmj对齐新增元数据、独立run编号、未按期服务率分母及不同拓扑分组。

之后再完成CPU误差定位与重复校准、固定transport的调度对照、Perception→Controller摘要，最后接受管注册与模式管理。后续C必须保持B相同C_HI参数，不通过增加预算制造优势。

## 11. 专有名词与缩写

| 名词 | 说明 |
| --- | --- |
| sched_setattr / sched_getattr | 设置/读取线程调度属性的Linux接口，本次直接调用现有Starry实现。 |
| affinity / CPU mask | CPU亲和性/允许执行CPU的位集合；不是IRQ或内存带宽硬隔离。 |
| SCHED_OTHER / Fair / SCHED_DEADLINE | 普通公平策略（数值0）/公平类/Deadline策略（数值6）。 |
| EDF / CBS | Earliest Deadline First，最早截止时间优先；Constant Bandwidth Server，预算消耗/节流/补充机制。 |
| root domain / admission | 调度器的在线CPU资源域/预约准入检查，不等于文件系统root用户目录。 |
| C_HI / C_LO / D / T | 高预算预约/正常消耗阈值/相对截止期/周期；本轮没有LO/HI切换。 |
| HC / SC / BE / AI | 高关键控制/必要感知/尽力服务/人工智能角色；本轮未注册受信关键级。 |
| runtime / exec_ns | 原生预约CPU预算/测得的某job CPU消耗，不能相互替代。 |
| READY / GO / epoch | 初始化完成/开始许可/共同起点；原生配置发生在READY之前。 |
| SPSC / FIFO / memfd / pipe | 单生产者单消费者/先来先服务/匿名内存文件/管道。 |
| payload / CRC32 | 数据内容/32位循环冗余校验，校验不代表模型识别正确率。 |
| fork / exec / child / reap | 派生子进程/替换程序/子进程/回收其退出状态。 |
| EBUSY / EPERM / ENOSYS | 资源或状态不允许/权限拒绝/接口未实现；失败不能假装Fair成功。 |
| CAP_SYS_NICE / UAPI / ABI | 调度操作能力权限/用户接口/二进制布局与约定。 |
| P95 / P99 / jitter / response | 95/99分位数/启动抖动start-release/响应finish-release；采用nearest-rank。 |
| late / skipped / unserved | 完成违约/过期计划点跳过/(late+skipped)/planned，分项另保留。 |
| WCET / smoke / run | 最坏执行时间证明上界/冒烟验证/一次独立实验；观测最大值不是WCET。 |
| host / guest / WSL / QEMU / vCPU | 承载侧/运行侧/Windows Linux环境/模拟器/虚拟CPU。 |
| CSV / manifest / SHA-256 / NA | 逗号分隔数据/运行清单/内容摘要/不适用。 |

## 12. 原始证据

组合生产源码SHA-256：`e5040e02cab76523de7a526269d1e550483c26c35ed8a8a149f9f8de7c19a3b1`。主基线原始日志SHA-256：`d91b5f246b69fca5b6c5982d55bc44e530027ac6a44f7b32f364d01692e762cc`。

- 主基线：`build/logs/native-g0-off-20261117.log`；数据：`build/native-evidence-20261117/ab-off/{A,B}/`。
- feature开启回归：`build/logs/native-g0-on-20261117.log`及`ab-on/{A,B}/`。
- 原4CPU拒绝回归：`build/logs/native-g0-smp-20261117.log`。
- 初次4CPU失败、旧配置解析失败均保留：`native-g0-red-20261117.log`、`native-g0-config-red-20261117.log`，未挑选失败当成功。
- 接口红绿、成对格式校验：`build/logs/native-red-20261117.log`、`native-host-20261117.log`、`native-ab-validator-20261117.log`。
- 全日志CPU误差：`build/native-evidence-20261117/cpu-{off,on,smp}.json`。

最终材料还在`artifacts/embodied/20261118-native-ab-g0/`本地归档，含原始日志、逐组CSV、规范、源码补丁和清单；Windows两份报告与ZIP在`D:\core`。本地提交号由包内delivery.json提供；没有远端提交或队友验收确认。
