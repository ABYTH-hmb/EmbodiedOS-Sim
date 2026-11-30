# RK3588 CPU DVFS 与本项目测试范围

## 一、作用范围

RK3588 的动态调频、大小核与加速器频率是实机变量。本项目使用 Ubuntu 上的 RISC-V QEMU 验证内核策略，分析对象为单核 Guest 的调度与资源管理。

## 二、启用与构建

五组对照和控制闭环使用 `embodied-ab-1cpu`、`embodied-loop-1cpu`。两套配置将 `max_cpu_num` 设为 1。当前受管任务采用该单 CPU 配置验证。相关报告记录了四核下只绑 CPU 0 时 Deadline 返回 `EBUSY` 的情况。 [单核构建配置](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/source/tgoskits/test-suit/starryos/embodied-ab-1cpu/build-riscv64gc-unknown-none-elf.toml) · [生命周期、联动和闭环报告](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/docs/lcr-p3-plan-execution-20261129.md)

## 三、可观察的验证项

复现时记录 CPU 数、宿主负载、测试代码版本、Guest 配置与镜像方式。关注响应分位数、唤醒延迟和截止期违约。若进入实机阶段，再登记 CPU 频率、频率策略、亲和性、加速器时钟和温度，按相同负载比较。 [运行手册](快速运行手册.md)
