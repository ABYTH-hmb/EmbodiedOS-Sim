# StarryOS 抓取过程中断线重连实验（Exp-F2）

2026 年 12 月 16 日 18:04:46（北京时间）收齐最后一轮。**20 次正式提交中，19 次进入抓取、实际断线并完成原任务，重复执行 0 次。** 另一次在模型服务环节终止。Opt2 正式通过 9/10，Opt1+Opt2 通过 10/10。只考察真正发生的断线，两组分别恢复 9/9 和 10/10。样本不足以证明某组恢复可靠性更高。

## 如何判断成功

F2 是设计稿 S5 异常安全场景中的断线恢复试验。每轮向 StarryOS 原生 Studio 提交一次设计原句，由真实 DeepSeek Flash 生成计划。审批后，机器人依次导航、抓取、携物导航和放置。Pilot 是维持机器人会话并回传动作结果的进程。试验在第二步抓取已处于运行态且绑定当前工作流时，借助本机中继断开一次 Pilot 连接。断开的范围是该会话，模型连接与物理仿真继续独立运行。

- **原动作继续执行**。核对断开意图、断开、重连和终态的工作流编号、执行编号及请求摘要。新连接序号只增加 1，原抓取只有一条执行记录，离线回执必须唯一对应已发生的动作。
- **地图与物理状态一致**。地图检查点指系统保存的场景状态。要求地图版本递增，检查点与同一场景、同一代次的双侧接触和抬升轨迹对齐。取两个对应样本的三维位置误差最大值，要求不超过 5 毫米。放置误差另按箱心与目标的水平距离计算。
- **完整搬运**。起升前连续稳定至少 120 毫秒，限时 1.5 秒。抓取复核稳定至少 500 毫秒。实际抬升至少 80 毫米、双侧持物至少 1 秒、释放后稳定至少 1 秒、水平落点误差不超过 5 毫米。检查真实四步执行编号、夹爪、载荷、轨迹、求解预算和内核记录。
- **相同资源**。每组 10 次空闲试验，奇数轮独立组先做，偶数轮联合组先做。每次使用独立客机和重置后的场景，场景种子 7，硬件虚拟化 KVM，1 个虚拟处理器、4096 MiB 内存、3 秒求解预算。空闲指无额外四路干扰。物理引擎 MuJoCo 在 Linux 宿主机运行。

## 恢复速度和落点

下表只统计实际完成断线恢复的轮次。含三个数的单元格依次为最小值、中位数、最大值。重连从中继开始切断计至观察到新连接且 Pilot 在线，包含状态查询间隔。任务从输入到工作流终态。整轮另包含客机启动、准备及回收。

|组别|正式通过|实际恢复|重连（秒）|任务（秒）|整轮中位（秒）|落点（毫米）|最差地图偏差（毫米）|
|---|---|---|---|---|---|---|---|
|Opt2|9/10|9/9|1.251 / 1.344 / 1.949|225.01 / 248.83 / 319.84|437.78|1.519 / 1.776 / 2.357|0.00847|
|Opt1+Opt2|10/10|10/10|1.233 / 1.291 / 1.793|230.85 / 269.14 / 356.28|417.22|1.210 / 1.736 / 2.107|0.00528|

联合组重连中位数低约 53 毫秒，成功任务中位耗时反而多约 20 秒。所有成功任务用时均不到 6 分钟。两组成功样本数不同，模型回复和客机负载也会波动，不能用这 53 毫秒解释任务耗时的差异。最后一轮独立组抓取重连 1.949 秒、任务 248.83 秒、落点 1.941 毫米。

## 内核是否实际参与

两组均导入真实图像缓冲，通过内核仲裁取得并归还能力工作槽位，并执行视觉帧新鲜度检查。联合组另启用关键线程调度和控制周期计账。下表累计实际注入的轮次。观测次数来自抓取载荷与状态读数，周期作业为与这些读数匹配的内核记录。独立组关闭这项计账，不能用它的零次超预算来说明它更稳定。

|组别|注入数|缓冲导入|槽位授予 / 完成|视觉许可 / 拒绝|控制观测|内核周期完成|周期超预算|离线回执|宿主动作命令|
|---|---|---|---|---|---|---|---|---|---|
|Opt2|9|468|36 / 36|306 / 9|836|0|0|28|216|
|Opt1+Opt2|10|520|40 / 40|340 / 10|898|898|21|25|240|

联合组有 21/898 个周期超预算，分布在第 3、5、7、8、9、10 轮。恢复判据没有把单个周期超预算计为断线失败。控时质量需单独比较。内核视觉拒绝次数是流程内的检查计数，不能等同于搬运失败次数。

## 每轮原件与时序

表中任务、整轮、重连、持物和释放后稳定的单位是秒。抬升、落点、地图偏差的单位是毫米。点击结果可查看本轮的完整记录。正式失败的未触发指标留空或标明原因。

|序号|组别|组内轮|结果|任务|整轮|重连|抬升|持物 / 释放稳定|落点|地图偏差|周期作业|超预算|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|1|Opt2|1（补测）|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r1-a2/result.json)|228.02|392.15|1.365|316.73|94.98 / 35.60|1.696|0.00340|0|0|
|2|Opt1+Opt2|1|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r1/result.json)|285.38|478.12|1.447|316.66|129.22 / 38.70|1.210|0.00478|90|0|
|3|Opt1+Opt2|2|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r2/result.json)|230.85|373.79|1.233|316.73|91.67 / 43.44|2.107|0.00464|89|0|
|4|Opt2|2（补测）|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r2-a2/result.json)|291.27|438.99|1.344|316.82|134.20 / 50.22|1.552|0.00457|0|0|
|5|Opt2|3|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r3/result.json)|272.03|488.04|1.405|316.72|125.44 / 42.83|1.776|0.00318|0|0|
|6|Opt1+Opt2|3|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r3/result.json)|266.29|420.46|1.298|316.70|114.92 / 42.43|2.012|0.00352|108|1|
|7|Opt1+Opt2|4|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r4/result.json)|255.69|399.41|1.296|316.80|122.04 / 39.17|1.779|0.00366|84|0|
|8|Opt2|4|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r4/result.json)|232.14|388.99|1.293|316.77|98.94 / 34.65|1.519|0.00483|0|0|
|9|Opt2|5|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r5/result.json)|236.96|378.65|1.292|316.73|107.81 / 36.32|1.810|0.00847|0|0|
|10|Opt1+Opt2|5|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r5/result.json)|271.99|413.99|1.269|316.67|111.42 / 44.36|1.920|0.00173|86|5|
|11|Opt1+Opt2|6|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r6/result.json)|280.81|421.93|1.286|316.76|139.68 / 38.06|1.436|0.00420|91|0|
|12|Opt2|6|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r6/result.json)|225.01|367.43|1.271|316.70|99.09 / 36.36|1.725|0.00546|0|0|
|13|Opt2|7|[模型 504](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r7/result.json)|25.18|159.98|未注入|未起升|未持物|未放置|缺测|0|—|
|14|Opt1+Opt2|7|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r7/result.json)|251.64|412.92|1.262|316.64|108.20 / 45.56|1.519|0.00485|91|7|
|15|Opt1+Opt2|8|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r8/result.json)|257.80|403.21|1.367|316.74|110.21 / 45.42|2.025|0.00528|100|1|
|16|Opt2|8|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r8/result.json)|291.82|437.78|1.251|316.69|127.94 / 48.16|1.938|0.00601|0|0|
|17|Opt2|9|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r9/result.json)|319.84|516.70|1.353|316.64|147.22 / 47.33|2.357|0.00128|0|0|
|18|Opt1+Opt2|9|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r9/result.json)|350.86|523.51|1.262|316.60|176.26 / 57.81|1.611|0.00244|70|4|
|19|Opt1+Opt2|10|[通过](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r10/result.json)|356.28|552.51|1.793|316.66|168.44 / 57.81|1.692|0.00445|89|3|
|20|Opt2|10|[通过](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r10/result.json)|248.83|437.88|1.949|316.68|82.33 / 34.13|1.941|0.00269|0|0|

### 第 13 项为什么失败

独立组第 7 轮在 12.896 秒收到首份计划并批准。随后模型调用节点 ChatModel 收到 HTTP 504（上游网关超时），于 25.184 秒观察到工作流失败。唯一任务没有产生子任务，执行编号列表为空。628 个轨迹样本均无双侧接触，底盘路程为零，内核窗口计数无增量。没有断线意图，Pilot 保持第一条连接，未进入故障注入。场景与客机均已释放。现有回执不能进一步定位上游超时的服务节点。

本轮记一次端到端正式失败。断线时长、重复执行次数、地图误差和落点均缺测，不能填零。静止时箱体距目标约 1208 毫米，该距离没有作为放置误差使用。保留原提交，不追加替代轮次。详见[失败归档](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-13.json)和[失败核验逻辑](../build/bench/D2-opt2-integration/audit_pilotdrop_fail_13.py)。

**审批证据的边界**。20 份首计划内容与批准内容一致，任务分配与资源均相符。独立组 4 份首计划能直接核实机器人引用，其余 6 份及联合组 10 份未取得这一显式引用。工作流和动作编号的绑定由运行时回执核验。这 16 份不能作为模型在首份计划中显式写对机器人引用的证据。

## 对照历史三组

以下均从实际注入原件重算。正式提交数不含资格或因时钟无效而剔除的诊断样本。重连时长统计所有实际重连，包括恢复连接后原抓取未完成的样本。

|组别|提交|实际断线|连接恢复|原抓取完成|重复执行|重连中位（秒）|
|---|---|---|---|---|---|---|
|原生 Linux|10|10|10|9|0|1.217|
|StarryOS Fair|11|10|10|10|0|1.371|
|StarryOS Opt1|11|10|10|10|0|1.321|
|Opt2|10|9|9|9|0|1.344|
|Opt1+Opt2|10|10|10|10|0|1.291|

Linux 有一轮恢复连接后工作流停滞。历史 Fair 和 Opt1 为收齐各 10 次实际注入各提交 11 次。现行方案固定 10 次登记提交，独立组只得到 9 次有效注入。跨组比较需同时列出提交数与实际注入数。不能把 9/10 和 10/10 的差距直接归因于断线处理。

## 试验工具改动与诊断样本

1. 首次准备独立组第 1 轮时，启动器拒绝了未登记的网络分段设置，尚未启动客机或提交任务。在 `scripts/democtl.sh` 增加正式 F2 分支，用[启动校验器](../scripts/bench/verify_matched_pilot_boot.py)检查试次清单、镜像、内核、进程锁、端口和库文件摘要，仅对匹配的私有客机沿用 1200 字节最大报文段设置。第 1 轮在新目录通过。
2. 独立组第 2 轮原件在宿主休眠期间发生 1117.62 秒的轨迹时钟跳变。原任务已完成，没有重复执行。保留[时钟异常原件说明](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/sleep-04/retirement.json)，按预先规定的时钟规则另取第 2 轮有效样本。资格验证的 1.376、1.283 秒均未计入正式统计。
3. 第 13 项后增加独立失败核验及续跑入口。从第 14 项继续，没有重发第 13 项。未改变物理模型、求解预算、安全条件或恢复门槛。

## 执行编号与复核

共 20 个工作流、20 个场景、76 个互不重复的执行编号、128,485 个轨迹样本。下表给出工作流和抓取编号，四步完整编号在上表每轮结果的 `executions` 中。凭据与原始请求内容不写入报告。

|序号|工作流编号|抓取执行编号|原件摘要和检查结果|
|---|---|---|---|
|1|[wf-12460fac-f0cf-4756-905a-f404d3410f34](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-01.json)|[rex-94d8800e-48cb-4911-9097-43675fd3cf96](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r1-a2/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r1-a2-reviewed.json)|
|2|[wf-e1476c92-6595-4e92-a08e-06fa22b739ff](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-02.json)|[rex-0710c3fe-600f-42f9-a193-e521fdf159c7](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r1/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r1-reviewed.json)|
|3|[wf-25e7245f-e6f0-4a7c-aa72-00c5f815beaf](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-03.json)|[rex-e293c5f7-5505-4fb9-a09e-df87927ff201](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r2/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r2-reviewed.json)|
|4|[wf-12c9d284-29e3-440a-a974-d5b3f35aeb77](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-04.json)|[rex-32886a66-5580-45c7-ab8a-a4b010bbb7cd](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r2-a2/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r2-a2-reviewed.json)|
|5|[wf-50ef63cb-57d8-40e8-a8fb-09af6ff03678](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-05.json)|[rex-59535625-1d8a-45c2-9fa6-5cc8c47ca717](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r3/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r3-reviewed.json)|
|6|[wf-3efdcfc9-ba1c-4207-9fd8-f1a13c22b26e](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-06.json)|[rex-9da26b6d-1edb-4599-b8df-6893ee98de1e](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r3/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r3-reviewed.json)|
|7|[wf-bf2ec5d3-e839-4dd8-b155-3191010876ec](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-07.json)|[rex-489298ab-5b99-458e-adbd-bd077764fa37](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r4/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r4-reviewed.json)|
|8|[wf-50a1eb21-58ef-4e59-81d0-fcebbdbf00bd](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-08.json)|[rex-23979931-c885-4dd7-a47c-fd4d878c941e](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r4/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r4-reviewed.json)|
|9|[wf-b2b3999e-7b07-4a46-b54d-73082d9f8563](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-09.json)|[rex-6cbbc308-de6c-4024-bcac-230ef1f86dae](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r5/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r5-reviewed.json)|
|10|[wf-9ddbae5f-c5ae-4a31-ad84-e67977a6e24f](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-10.json)|[rex-d499ecac-911e-48cd-a025-55da138c72e9](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r5/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r5-reviewed.json)|
|11|[wf-d79b54a2-8200-4479-8ec7-27863542fdab](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-11.json)|[rex-f26fe352-99fc-4585-847c-3d657155ac78](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r6/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r6-reviewed.json)|
|12|[wf-80dae248-1abb-463f-bd29-5bab087bd0bf](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-12.json)|[rex-678f133c-72b3-403b-9b52-ec18b1383998](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r6/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r6-reviewed.json)|
|13|[wf-77a44e19-4193-4df4-8651-fbb5bb812d06](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-13.json)|无|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r7-reviewed.json)|
|14|[wf-8d80492c-9223-4391-8fef-55b9864547ad](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-14.json)|[rex-9ef941d2-6e9c-445f-b198-9be97ceca29b](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r7/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r7-reviewed.json)|
|15|[wf-987f0801-304d-44ee-8b53-55eae58abdf1](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-15.json)|[rex-5a1bd9cd-de4f-4683-ab4a-ff5ab3fb8a9e](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r8/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r8-reviewed.json)|
|16|[wf-dc5ecf03-ca4e-4391-81f7-a179d0ce4f08](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-16.json)|[rex-942faf82-058b-407f-a777-95a781c8fdd0](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r8/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r8-reviewed.json)|
|17|[wf-bd94bc80-ef35-4d5c-90b6-5f5d5385aaba](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-17.json)|[rex-c38f662c-e6c7-4a47-b32c-a22fa6d5f370](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r9/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r9-reviewed.json)|
|18|[wf-99ea0c48-b9a7-4627-b7b2-aa89e6a00757](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-18.json)|[rex-7ee1c19f-5c76-4b5d-b4cd-e3721b034ff8](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r9/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r9-reviewed.json)|
|19|[wf-131a341a-b8ce-4900-a48b-4ba86e8ffebb](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-19.json)|[rex-4c122939-6502-4105-96a8-bb161a8885b6](../build/bench/D2-formal-pilotdrop-v1-opt12-cycles-r10/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt12-cycles-r10-reviewed.json)|
|20|[wf-162f9910-8931-4212-be59-e6de4ba4748f](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/after-20.json)|[rex-b2c3a688-62b5-444e-adce-a02d53d20888](../build/bench/D2-formal-pilotdrop-v1-opt2-feedback-r10/pilot-reconnect.json)|[逐项复核](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/D2-formal-pilotdrop-v1-opt2-feedback-r10-reviewed.json)|

在仓库根目录执行以下只读核验。它从[初始清单](../build/bench/D2-opt2-integration/matched-pilot-drop-order-v1.json)及第 1、4 项补充清单恢复真实次序，核对 20 份原件、正式矩阵、前三组历史清单及物理轨迹，不启动客机。正常结束时输出 `verified`、矩阵摘要和轨迹总数。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 -B build/bench/D2-opt2-integration/verify_matched_final_20261216.py
```

正式运行入口为 `scripts/bench/run_matched_pilot_drop_v1.py`，新批次先用 `--register` 登记，随后无参数启动。该入口要求未占用的登记文件和经过验证的种子环境，已完成批次不得原地重跑。归档后只读[批次终态](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/completed.json)、[五组复核记录](../build/bench/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/final-audit-v1.json)和[五组汇总](D2_五组同轮次正式实验汇总_20261216.md)。
