# 代码全解析 ⑤ 设备层 —— `pseudofs/dev/embodied.rs`（270 行）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> /dev/embodied：guest 用户态与三模块之间的唯一通道。前四篇讲的内核逻辑全部从这里被调用。

---

## 1. 这个文件的定位

内核三模块（sched/buffer/accel）不直接暴露系统调用——全部通过一个**字符设备节点** `/dev/embodied`（设备号 240:2，注释说明 240 系列保留给本项目；kpu 是 240:1）提供。这符合 UNIX 传统：新能力做成设备节点而不是新 syscall，改动面小、权限好控制（文件权限即访问控制）。

三个职责：**注册与自检**（register）、**文本观测面**（read_at——`cat /dev/embodied` 就能看全部计数）、**ioctl 分发**（ioctl——所有 15 个命令的唯一入口）。

## 2. register()：自检通过才挂节点

```rust
pub fn register(root, fs) {
    crate::embodied::init();          // ① 子系统上电（buffer 预填充等）
    match snapshot().validate() {     // ② ABI 自检（版本+计数单调性）
        Ok(()) => info!("embodied: devfs ready, ABI v{}, ..."),
        Err(e)  => warn!("embodied: ABI self-check failed at boot"),   // ③ 自检失败只警告不挂死
    }
    root.add("embodied", Device::new(...));   // ④ 挂节点
}
```

两个工程细节：
- "自检失败也挂节点但打警告"——启动路径永不 panic（嵌入式原则：观测面坏了不能拖死系统启动）；
- feature 关时整段代码不编译，节点不存在——这就是 G0 门禁"feature 开关无回归"的启动侧证据来源：**feature 开时串口有 `embodied: devfs ready` 这一行，关时这行不存在**。

## 3. read_at()：文本观测面（实验数据的总出口）

`cat /dev/embodied` 输出 23 个指标，覆盖三模块全部观测点：

| 域 | 指标 |
| --- | --- |
| 全局 | abi_version / submissions / submission_bytes / completions |
| 注册表 | registered / registration_rejects |
| 准入 | admission_used_per_mille / admission_denied |
| 模式 | mode / mode_streak / mode_switches / **detect_latency_ns / switch_latency_ns / recovery_latency_ns** / last_switch_ns / last_excess_per_mille / degrade_level / ablation |
| 计账 | jobs_completed / jobs_over_budget |
| buffer | buffer_objects / buffer_quota_rejects |
| accel | accel_terminal |

三元时延（检测/切换/恢复）直接在这里导出——**P3 的 analyze 工具和报告的时延章节读这一个文件就够**。这就是 lcr 连接指南里 `cat /dev/embodied` 的输出。

一个曾被踩过的坑（注释原话）："必须按 offset 切片并在越界时返回 0，否则 cat 永远读不到 EOF（会死循环）"——cat 会反复 read 直到读到 0 字节；不正确处理 offset/EOF 就会无限刷屏。这是 hmb 在 P0 实测中修的。

## 4. write_at()：骨架期遗留的最简提交面

写入即计一次 submission（字节数入账）。注释明说"P1 替换为准入事务"——这是 P0 骨架的遗迹，保留作计数观测。两个防御点：**空写入不构成提交**（shell 重定向会产生零长 write，会计数虚高）；超 16MiB 拒绝（与 MAX_SUBMISSION_BYTES 一致）。

## 5. ioctl()：三段式分发（本文件的骨架）

每个命令走完全相同的三段，**没有例外路径**：

```text
1) decode_ioctl(cmd)        白名单解码，未知 → ENOTTY（与上游字符设备一致）
2) check_ioctl_arg(cmd,arg) 形态校验：非空/8对齐/addr+len 不溢出
3) match 分发               业务调用 + vm_write 写回 + 返回 output_len()
```

### 5.1 用户内存安全的完整链路（答辩安全题的重点）

以 Register 为例：

```rust
let profile: EmbProfileV1 = (arg as *const EmbProfileV1)
    .vm_read(current)            // ← 先整块复制到内核栈上的本地结构
    .map_err(...)?;
registry::register(current.id().as_u64(), &profile, ...);
```

三层防御环环相扣：
1. **形态层**（check_ioctl_arg）：地址形态合法（对齐/不溢出）；
2. **可达性层**（vm_read/vm_write 内部）：页表可达性检查——**用户态传内核地址在这里被拒**（EFAULT），防止"骗内核读/写自己的数据结构"；
3. **语义层**（profile.validate()，registry 内调用）：数值合法性。

**关键纪律：内核从不直接解引用用户指针**——所有数据先 vm_read 到内核本地结构，处理完 vm_write 回去。两个易忽略的细节：
- 时序安全：校验在复制之后、提交之前（TOCTOU 无从发生——用户态改不了已经在内核栈上的副本）；
- AccSubmit/BufCreate 是"入参出参共用一个结构体"（spec.out_handle/out_job_id 写回同一块内存），vm_read → 填字段 → vm_write 三步完成，guest 侧代码极简。

### 5.2 权限与身份的取法（全部取自内核，不信用户传入）

| 需要什么 | 从哪来 | 安全含义 |
| --- | --- | --- |
| tid（注册/注销/job 的主体） | `current.id().as_u64()` | **用户态无法指定别人的线程**——提权面封死 |
| privileged（HC 权限） | `current.as_thread().cred().euid == 0` | 标准 Linux 凭证判定 |
| reset_on_fork 的保存与恢复 | registry 返回原值 → `current.set_reset_on_fork(...)` | 注销时把线程元数据也还原 |

### 5.3 RESET_ON_FORK 的闭环（一处容易被忽略的正确性细节）

注释用英文写明了原因：**Linux 的 clone 会拒绝"没有 RESET_ON_FORK 的 Deadline 父进程"**——受管线程必须带这个标志才能 fork。所以 Register 成功后设备层调 `current.set_reset_on_fork(true)` 同步线程元数据，Unregister 时用 registry 保存的原值还原。apply.rs 里设的是调度策略的标志，这里同步的是任务结构的标志——**两处必须一致**，漏一处就会出现"策略说不能 fork、任务结构说能"的分裂状态。

## 6. 错误映射：AbiError → errno

`map_abi_error()` 做精确映射：Null→EFAULT、PermissionDenied→EACCES、AlreadyRegistered→EEXIST、NotFound 族→ENOENT、**AdmissionDenied/CapacityExhausted→EDQUOT**（超出配额——Linux 的磁盘配额语义借用，恰好贴合"预算拒绝"）、其余→EINVAL。guest 侧 perror 一打就是人类可读信息，测试程序据此断言错误码（如 buffer 测试断言 EDQUOT）。

## 7. 一次完整 ioctl 的生命周期（串起前四篇）

```
guest: ioctl(fd, IOC_ACC_SUBMIT, &spec)
  → 设备层: decode → check_arg → vm_read(spec)
  → accel::submit(spec.task_class, spec.deadline_ns, spec.duration_ns)
      → manager::class_allowed（降级联动检查）
      → queue 容量检查 → software::submit_new（分配单调 id 入队）
      → software::drive()（惰性推进一次）
  → spec.out_job_id = id → vm_write(spec) → return output_len()
```

至此内核侧全部讲完。整个内核增量（embodied/ + 设备层）合计约 2200 行——**没有改动 components/ax-task 的任何一行**（mod.rs 红线），全部增量经由 apply.rs 的 39 行薄适配和本设备的分发汇入上游。

> 下一篇：guest 用户态——edge-agent（C 语言的任务代理：协议、mission、视觉）。
