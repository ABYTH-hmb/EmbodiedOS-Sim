# RK3588 CPU DVFS 与仿真实验边界

## What it does

RK3588 可按负载调整 CPU 频率；大小核、温度和调频策略都会影响板上时延。EmbodiedOS-Sim 的已发表内核实验在四核 RISC-V QEMU 内运行，原生固定搬运另用单核 x86_64 Guest。两种记录都没有测量 RK3588 板上频率。

## Enable and build

当前复验按[快速运行手册](快速运行手册.md)选择 Guest 架构、内核版本和负载。若以后迁移至 RK3588，另行固定板卡、镜像、频率策略和外设配置，记录两侧是否将 CPU 或加速器固定在同一时钟。

## Observable verification

目前可观察的是 Guest 响应、截止期违约与软件排队次序。实机对照还须记录频点、线程亲和性、加速器时钟及温度；本项目尚无这组实测数据。[项目对该变量的说明](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/rk3588-cpufreq.md)

在固定检出的项目根目录，可直接按来源核对仿真实验采用的参数：

```bash
git rev-parse HEAD
git grep -n 'SMP=4' -- docs/runtime-baseline.md
git grep -n 'BENCH_PERIOD_NS\|BENCH_DEADLINE_NS' -- \
  source/tgoskits/test-suit/starryos/qemu/system/embodied-sched/src/main.c
```

这些字段分别标识代码、vCPU 配置、周期和相对截止期。它们不能还原主机实时频点、RK3588 的调频策略或板上功耗；本项目在这些栏位尚无实测值。
