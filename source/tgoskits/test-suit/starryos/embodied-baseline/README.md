# 单CPU原生A/B入口

复用qemu/system/embodied-runtime的全部C合同、五个程序安装和common namespace runner。该目录是独立build wrapper：max_cpu_num=1与QEMU -smp1同时固定，使CPU0 affinity覆盖整个在线root domain。原4CPU入口则验证同样单CPU请求被原生准入拒绝、GO前失败且全回收；两种条件互斥，不合并为同一次启动。

通过apps/starry/embodied-runtime/tests/run_guest.py --single-cpu --embodied-feature off|on选择。它同时设置FEATURES、测试期望和源指纹；不要只运行原生xtask而遗漏WL_SINGLE_CPU_BASELINE/WL_EXPECT_EMBODIED期待。底层实际仍调用cargo xtask starry test qemu --arch riscv64 -c embodied-baseline。QEMU配置使用当前shell_check_steps，不使用已删除的shell_init_cmd。

每次一个test program/一个namespace，先验证既有Controller/SPSC/pipe/Background场景，再运行A/B，最后检查rootfs与设备状态。只增加必要拓扑启动，不为每个内部场景另起QEMU。成功/失败由同一namespace runner汇总；未运行的架构不声称支持。
