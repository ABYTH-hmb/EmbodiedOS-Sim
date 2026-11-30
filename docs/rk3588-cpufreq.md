# QEMU CPU 配置与验证

## 一、作用范围

本项目在 Ubuntu 上的 RISC-V QEMU 保持单 vCPU 配置，用同一宿主和工作负载比较调度、缓冲与控制时序。RK3588 调频、大小核和实机功耗属于之后的硬件实验。

## 二、启用与构建

五组对照和控制闭环使用 `embodied-ab-1cpu`、`embodied-loop-1cpu`。两套配置将 `max_cpu_num` 设为 1。当前受管任务采用该单 CPU 配置验证。相关报告记录了四核下只绑 CPU 0 时 Deadline 返回 `EBUSY` 的情况。 [单核构建配置](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/source/tgoskits/test-suit/starryos/embodied-ab-1cpu/build-riscv64gc-unknown-none-elf.toml) · [生命周期、联动和闭环报告](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/docs/lcr-p3-plan-execution-20261129.md)

测试入口由上游 `xtask` 读取构建和 QEMU 配置。运行时核对命令中的 `-smp` 和用例输出，避免把多核注册错误混入时延统计。

```bash
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu
```

## 三、可观察的验证项

复现时记录 CPU 数、宿主负载、测试代码版本、Guest 配置与镜像方式。五组对照检查计划作业数、实际完成数、跳过数、响应分位数和违约率。控制闭环检查 `LOOP_COMPARE` 中的 300 周期、控制唤醒和模型施加两种延迟，以及稳定期误差。若进入实机阶段，再登记 CPU 频率、频率策略、亲和性、加速器时钟和温度，按相同负载比较。 [运行手册](快速运行手册.md)
