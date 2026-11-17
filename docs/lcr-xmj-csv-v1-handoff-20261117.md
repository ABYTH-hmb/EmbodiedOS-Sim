# lcr → xmj：CSV v1 对齐清单

状态：2026-11-17，lcr本地格式已固定；**尚未向xmj发送或取得确认**。本文件是可直接交付的协作材料，不代表双方已经冻结。用户明确选择先固定lcr侧、生成规范和清单。

## 已提供的接口材料

- `source/tgoskits/apps/starry/embodied-runtime/telemetry/CSV_V1.md`：完整契约。
- 同目录`csv_v1.py`：仅用Python3标准库的格式验证/导出示例，不替换或修改xmj分析工具。
- `build/spsc-evidence-20261117/`：host及真实guest的normal、slow、wrap等样本，原始日志、frames.csv及manifest。
- `docs/lcr-spsc-report-20261117.md`：实现、实际数据、证据边界与术语。
- Windows交接ZIP包含上述规范、校验器、报告及已导出样本，可供离线试解析。

## 请xmj确认的事项

| 事项 | lcr当前约定 | 请xmj回复/验证 |
| --- | --- | --- |
| job与frame两张表 | Controller保留原八列；frame独立十列 | 分开解析，勿用相同行号或frame_seq充当job_seq。 |
| 缺失值 | 字面量NA；dropped没有发布/消费时间或CRC | 不能填0再参与延迟分布。 |
| 时间 | 同一guest运行的CLOCK_MONOTONIC ns | 不能与host墙钟相减；host与guest样本分列。 |
| 分母 | frame drop / planned；Controller未服务=(late+skipped)/planned | 不能删去丢弃行、skipped或只对成功行归一化。 |
| 序号 | frame_seq包含丢帧缺口；prod/cons仅累计成功入队/释放 | 不将原始回绕游标当数量。 |
| CRC与模式 | CRC-32/ISO-HDLC；确定性字节公式，无随机seed | 用交付样本验证CRC解析；勿称真实模型准确率。 |
| run_id及文件组织 | 导出器由caller传run_id，每轮保留原始日志与manifest | 与run-exp命名、源码SHA、环境、组别建立一致关联；外层补QEMU参数与工具版本。 |
| 迟到采样与skip | sensor每计划点尝试；Controller会skip已错过周期 | 分开统计，不将sensor drop替代Controller skipped。 |
| 环境与实验次数 | 当前是功能场景样本，非>=10次性能重复 | 勿把normal/slow/wrap合计当同配置独立重复。 |
| 当前缺口 | Controller未接摘要，AI job尚未接入 | 不建立并不存在的frame→Controller job映射，不填假关联。 |

## 建议的验收动作

1. xmj从交接包读取normal、slow、wrap各一份frames.csv和manifest，确认精确列序、uint64、NA和CRC。
2. 确认每份planned=published+dropped_full、published=consumed，以及所有planned行均保留。
3. 试导入Controller八列表，保留unmanaged/NA与skipped分母；不要把Controller元数据行当CSV记录。
4. 由xmj明确analyze工具的输入路径、run_id规则和期望summary字段；需要改格式时先更新版本约定，不各自私改v1。
5. 在团队记录中写明确认版本/日期/对应提交；只有此时才标“团队共同冻结”。

## 可转发给xmj的说明

> lcr已完成Sensor→Perception有界SPSC和本地CSV v1。满队列丢新帧，所有计划采样点都保留一行；已消费行有完整时序/CRC，丢弃行用NA，分母为planned。Controller原八列保持不变，帧表单独存放。请用交付的normal/slow/wrap真实样本确认你的解析器对列序、uint64、NA、run_id、分母和两表关系的处理；当前仍是功能验证，没有真实AI或Controller摘要闭环，也没有完成正式10次重复实验。契约与样本确认后请记录共同冻结的版本和提交。

后续job lease是另一个接口：lcr保护对象/槽，xmj管理job持有与释放；本次CSV对齐不能代替租约协议。它应另行约定准入、取消/超时、唯一完成与在途资源回收。
