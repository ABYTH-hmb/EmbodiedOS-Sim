# Background、pipe复制与CPU校准实施计划

基线5aff0d4，沿用lcr目录与本地提交约定，不推送。用户已授权实施既定下一步。仅改lcr runtime、对应system测试和本任务文档，不改内核或xmj工具。

## 设计

复用现有SPSC容量/丢新帧、共享记录、READY/GO、统一deadline与TERM/KILL/WNOHANG回收。新增可选pipe数据传输：固定272字节packet（seq、crc、长度、256字节payload）通过真实O_NONBLOCK管道传送；SPSC只保留相同N的准入和描述信息，pipe模式不把payload写到共享槽。先完整写packet，再发布描述符；consumer取得描述符后完整读packet、校验，最后释放槽。短IO/EINTR/EAGAIN/EOF均有期限和错误传播，记录实际读写字节与payload复制字节。此基线仍使用共享元数据，不假装纯pipe容量与ring容量相同。

runner可选--controller PATH与--background PATH，总计2..4个child。Controller作为peer共享epoch并继续原CSV；Background在初始化固定内存工作集后READY，每周期按线程CPU时钟做有限工作。前台sensor/perception/controller结束后父Release stop标志，Background在工作/等待边界Acquire观察，主动free并关闭；异常仍走有界TERM/KILL清理。所有创建失败只处理已记录正PID，所有管道端在父/exec时关闭。

Background工作集0..32MiB，一次malloc、预触碰，不增长；CPU单线程、work<=period、单次目标<=10ms，cycles<=1000，共同期限兜底。它是可测量的用户态负载上限，不是RLIMIT/cgroup或内核硬配额；实际超调与内存总RSS不可伪报为严格目标值。独立运行支持SIGTERM/SIGINT有限停止；peer运行支持共享stop。

CPU工作函数由Controller和Background复用：使用CLOCK_THREAD_CPUTIME_ID，减小末段检查块、减少每圈墙钟查询；保留CPU失败/倒退/无进展和墙钟期限检查，不用sleep冒充CPU。校准器从真实Controller CSV计算目标误差、分位数、超过10%的样本，保留1ms与5ms试验及负载下样本；严格模式对超差返回非零，不因CI需要放宽结果。

私有共享布局升WL03，统一重建程序。CSV v1列不变，CONFIG/manifest增加transport、copy字节和可选工作负载元数据；Controller/runner/Background统一使用覆盖全部生产源的构建身份，防止抽取公共CPU函数后只哈希入口文件。

## 验收步骤

- [x] 新host测试先红：pipe实际传输/校验，Background边界/主动停止，四负载联跑及失败全回收。
- [x] 实现CPU公共函数、Background、pipe helper与runner/peer集成，host转绿，保留原Controller/runner/SPSC回归。
- [x] 校准脚本验证实际CSV、误差和严格门禁；负例证明不伪造校准成功；真实RISC-V64编译和QEMU中加入pipe、slow、loaded-shm/pipe、Background停止/故障及5ms校准场景，复用一次启动。
- [x] 独立设计/实现审查，修复重要问题；记录真实结果、超差和限制，生成中文报告、原始数据/manifest/Windows交付，本地lcr提交。

## 验收结论

功能19项host、21个guest场景及3个合同检查通过；全日志CPU严格校准返回3，默认1ms精度仍未达全样本10%，20ms最终复验31/32达标，严格门禁也未通过。校准交付指真实测量、严格判定与差异说明，不将未达标精度记为已解决。见本次报告及保留的初轮/最终证据。
