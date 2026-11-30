# lcr CSV v1 契约

状态：**lcr侧冻结实施版，2026-11-17**。用户已明确选择先固定本地v1，再向xmj交付规范与对齐清单。尚未取得xmj确认，不代表队伍共同冻结或分析工具已适配。适用范围：本次有限Controller基线、Sensor→Perception的SPSC数据通路。不定义AI后端job结果，不定义Perception→Controller摘要协议。

## 1. 版本和文件边界

- UTF-8、逗号分隔、首行精确表头，导出使用LF换行；无单位后缀、无千分位、无浮点时间。
- schema_version=1存放manifest及runner CONFIG，不把CONFIG/SUMMARY当CSV数据行。
- Controller job表与sensor-frame表分开。不能把帧序号当job_seq，不能把两种记录按相同行号关联。
- 列名、列序、类型、状态值、NA含义和指标分母属于版本契约；变更需新版本或共同约定，不静默修改v1。
- 每个run_id只对应一个独立初始化/清理的运行；caller统一命名并关联manifest、原始日志、frame CSV及Controller job CSV。当前功能测试的normal/slow/wrap是不同场景，不算同配置多次独立统计实验。
- 共享内存私有布局升级为WL02，要求runner/sensor/perception同时重建；WL02不是稳定内核UAPI，CSV v1也不是共享内存布局版本。

## 2. Controller job CSV：保留已有八列

```csv
release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
```

| 列 | 类型/约定 |
| --- | --- |
| release_ns | uint64，计划释放时间epoch+k*T，guest CLOCK_MONOTONIC。 |
| start_ns / finish_ns | uint64，同一时钟域的实际开始/完成，分别保留两列。 |
| exec_ns | uint64，CLOCK_THREAD_CPUTIME_ID的CPU增量，不等于finish-start。 |
| job_seq | uint64，计划工作序号；Controller跳过周期时有缺口。 |
| task_class | 当前为unmanaged；以后接注册后才能填写经过授权的类别。 |
| mode | 当前为NA；未接混合关键性模式，不能伪填LO。 |
| drop_flag | 当前为NA；Controller尚未读取帧，不能把frame drop强塞进此列。 |

planned/executed/skipped/late从对应Controller SUMMARY进入run元数据。响应R=finish-release；启动抖动J=start-release。未按期服务比例=(late+skipped)/planned，不能删去skipped后重新归一化。空或失败运行不得输出虚假的零违约率。

## 3. Sensor frame CSV：新增十列

```csv
frame_seq,release_ns,sample_ns,publish_ns,consume_start_ns,consume_finish_ns,payload_bytes,crc32,status,drop_reason
```

所有时间是同一个运行中的CLOCK_MONOTONIC绝对纳秒值，不是Unix时间，不能与host墙钟直接相减。uint64范围0..18446744073709551615，CRC为uint32十进制。当前planned=1..256，payload_bytes固定256，slots=2/4/8/16；这些是当前实现边界，不声称通用最佳值。

| 列 | 含义 |
| --- | --- |
| frame_seq | 从0到planned-1，每个计划采样点恰一行，包含被丢弃帧；不能用成功入队行号重编号。 |
| release_ns | 计划采样时刻epoch+frame_seq*period_ns。 |
| sample_ns | 实际开始这次生产尝试的时间；晚到保留实际值。 |
| publish_ns | 写完payload及CRC后、Release发布游标之前记录的时间；是发布前时间戳，不是硬件原子存储的精确时间。 |
| consume_start_ns | 消费者Acquire观察发布、取得槽后记录的时间。 |
| consume_finish_ns | 完整校验/模拟处理结束、Release释放槽之前记录的时间。 |
| payload_bytes | 本次计划产生的payload长度，丢弃帧也保留该值。 |
| crc32 | 已消费帧的CRC-32/ISO-HDLC；丢弃帧为NA。 |
| status | consumed或dropped；只有成功排空的完整运行可按此表导出。 |
| drop_reason | consumed为NA；dropped为full。未来其他原因必须先扩展契约，不伪装成full。 |

consumed行必须满足release<=sample<=publish<=consume_start<=consume_finish<deadline；相邻已消费帧还须next.consume_start>=previous.consume_finish，且consume_finish-consume_start>=consumer_delay_ns。dropped行必须满足release<=sample<deadline，publish/consume_start/consume_finish/crc32必须为字面量NA，不能填0。按frame_seq排序，不能按stdout/stderr交错顺序推算帧顺序。

生产者不等待每帧ACK；每个计划点只尝试一次。迟到时仍执行该有限采样尝试，保留原release与实际sample；这与Controller跳过已错过周期的规则不同，也不是硬件摄像头采样模型。队列满时不写任何槽、不推进prod或cons，仅记dropped-full；最后排空。

## 4. 数据与CRC规则

当前payload是确定性测试字节，不是图像/模型数据：byte(seq,i)=((seq*17+i*29) XOR (i>>2)) AND 255。未使用随机数生成器，没有可调随机seed；manifest/source身份固定这一规则。以后替换真实数据时必须明确pattern/seed与校验来源，不沿用本测试规则假装识别正确。

CRC-32/ISO-HDLC使用反射多项式0xEDB88320，初值0xFFFFFFFF，最后异或0xFFFFFFFF；已知向量ASCII“123456789”结果0xCBF43926。实现合同验证已知向量；Python导出器用标准库zlib独立核验每个成功帧的CRC。算法参考[RFC1952 §8](https://www.rfc-editor.org/rfc/rfc1952.html#section-8)。CRC检测完整性，不是密码学认证。

## 5. 计数与指标

成功且排空的运行：planned=published+dropped_full；published=consumed；实际prod==cons（64位游标按无符号回绕），且consumed>0。原始游标可以接近UINT64_MAX，published/consumed是相对cursor_start的模2^64差值，不得直接用原始游标作为数量。

- 满队列丢帧率=dropped_full/planned，分母包含丢弃帧。
- 成功帧排队区间=consume_start_ns-publish_ns；由于publish是存储前时间戳，包含少量发布边界开销。
- 成功帧处理区间=consume_finish_ns-consume_start_ns，含校验及配置的墙钟处理延迟；不是CPU消耗或真实模型推理耗时。
- 处理结束时数据年龄=consume_finish_ns-sample_ns。不能未经定义把它称为Controller使用摘要时的AoI。
- 迟到采样=sample_ns-release_ns；不因为队列未满就推断按期采样。
- 不对dropped帧计算虚假的排队/处理时延；服务损失比例和成功帧延迟分布分开报告。

## 6. 元数据及验证入口

父进程只在测量结束、子进程回收后打印FRAME_CSV_V1_BEGIN/END中的纯CSV。导出器不改xmj的tools/analyze，仅提供lcr生产者侧契约检查与样本交接：

```bash
python3 source/tgoskits/apps/starry/embodied-runtime/telemetry/csv_v1.py \
  --log build/logs/spsc-guest-20261117.log --case slow \
  --out build/spsc-evidence-20261117/guest-slow \
  --run-id guest-slow-001 --environment starry-qemu-riscv64 \
  --expected-source-sha "$SPSC_SOURCE_SHA"
```

执行前将SPSC_SOURCE_SHA设为本轮RUNNER_GUEST_SOURCE_VERIFIED的64位哈希。也可用Python调用tests/run_guest.py的runner_identity计算当前构建输入身份；导出旧运行应使用该运行已记录的期望身份，不混用当前源码。若log只包含一次host运行则省略--case，environment写linux-host。

导出前核对schema版本、期望源码身份、成功标记、全部已启用角色的成功回收子进程、完整表头、精确行数、连续frame_seq、uint范围、时间网格/顺序、CRC、NA和计数；失败时非零退出，语义校验失败不创建输出目录。调用者仍须检查实际执行命令退出码，日志文本不是可信执行认证。

输出frames.csv与manifest.json。manifest包含schema/kind/run_id/environment、clock_domain/time_unit、源码SHA、epoch/deadline、frames/planned/slots/period/consumer_delay/cursor_start/payload_bytes、published/consumed/dropped_full/drop_denominator、CRC算法，以及原始日志和frames.csv的SHA256。完整QEMU参数/工具版本/guest配置另由外层实验manifest保存并关联，不凭environment标签推测硬件配置。

## 7. 交接状态

lcr可以承诺按本文件持续输出v1；xmj需要确认列解析、NA、分母、run_id关联和job/帧两表关系，并用真实交付样本试解析。确认前不得把局部冻结表述为团队共同冻结。后续变更保留原始数据及schema身份，不静默重写旧样本。

## 8. Background/pipe元数据扩展（2026-11-17）

八列job表和十列frame表保持v1。CONFIG新增transport=shm|pipe、controller_enabled/background_enabled，child集合按已启用角色验证；四负载仍共用epoch，Controller未消费摘要。新校验器兼容旧shm元数据缺省值，但旧校验器可能拒绝新四负载日志，不把元数据扩展伪装成旧校验器无条件兼容。

pipe_write_bytes/read_bytes分别为272*published，copied_payload_bytes为两个用户/pipe边界的payload计数2*256*published；这些是边界传输字节，不是内核内部所有复制的实测。shm三项为0。pipe模式仍使用SPSC控制相同逻辑容量与共享记录，payload走真实管道。

manifest增加transport/copy字节、可选Background配置/实际周期/CPU总量/stop信息和controller_enabled。Background工作集上限32MiB仅限制本程序一次请求的工作集，不代表RSS/内核quota。source_sha256现为覆盖全部生产源和CMake的组合构建身份；run-id和源码版本必须一并保存，不把旧单文件哈希当新组合身份。


## 原生A/B元数据（WL04，2026-11-18）

八列jobs与十列frames不变。RUNNER_CONFIG追加baseline=none|A|B、cpu、runtime_hi_ns。none表示保持旧调用行为；A/B启用固定四角色并选择pipe/shm。A的HI参数仅用于对照画像，不能解释为Fair实际预约。

成功的A/B运行追加每角色一条RUNNER_SCHED：role、policy、cpu、affinity_count、runtime_ns、deadline_ns、period_ns。policy为内核原生回读值：A全0，B的perception/controller为6，其余0；affinity_count必须1且CPU匹配。B的两个Deadline预约runtime等于同一HI参数，D=T=10ms。Fair回读的runtime属于其原生slice字段，不与HI预算混同。失败轮不打印成功回读集合。

`ab_v1.py`只接受同一原始日志中唯一通过的baseline-A/B，按原frame/CPU规则复核，比较两组除baseline/transport/policy以外的画像与源码，逐组输出frames.csv、jobs.csv、manifest.json及总manifest。run_id/environment/raw_log_sha256在总manifest中；材料包另给所有文件SHA-256。不同feature和CPU拓扑的启动不可混成一对。

CSV中的unmanaged表示没有加入Embodied管理；原生Deadline策略不自动变成受管HC/SC或进入HI模式。SC/HC在本轮只用于解释实验角色，mode仍为NA。新增元数据规范仍是lcr侧版本，尚未获xmj外部确认；没有修改其tools目录。
