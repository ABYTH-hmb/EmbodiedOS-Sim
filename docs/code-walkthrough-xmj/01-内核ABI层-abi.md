# 代码全解析 ① 内核 ABI 层 —— `embodied/abi.rs`（511 行）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> 本篇是内核三模块的"宪法"——所有用户态和内核的交互都经过这里定义。先读懂这篇，后面的模块都是它的实现。

---

## 1. 这个文件在整个系统里的位置

```text
guest 用户态程序（C 写的 edge-agent / 负载 / 测试）
        │  ioctl(fd, cmd, arg)          ← 唯一通道：/dev/embodied 字符设备
        ▼
内核设备层（pseudofs/dev/embodied.rs，负责拷贝参数、分发命令）
        │  decode_ioctl(cmd)
        ▼
内核实现层（sched / buffer / accel 三模块）
```

`abi.rs` 定义了这条通道上的**全部词汇**：命令号、结构体布局、校验规则、错误码。它不包含任何业务逻辑，但它是**冻结的契约**——文件头注释写明改动流程：递增版本号 → 同步更新 guest 程序（lcr 维护）和 bridge（我维护）→ commit 标注 `[abi]`。

## 2. 设计要点逐段解析

### 2.1 版本握手（为什么第一件事是 GET_VERSION）

```rust
pub const EMBODIED_ABI_VERSION: u64 = 1;
```

guest 启动时先调 `IOC_GET_VERSION`，版本不符直接报错退出。目的：**防止用户态拿新结构体读旧内核（或反之）时按错误布局解析内存**。这是嵌入式 ABI 的标准防御。

### 2.2 命令号分配（白名单制）

| 号段 | 命令 | 用途 |
| --- | --- | --- |
| 1–9 | GET_VERSION / GET_INFO / REGISTER / UNREGISTER / UPDATE / JOB_BEGIN / JOB_END / GET_MODE / SET_ABLATION | 调度域（hmb） |
| 16–31 | BUF_CREATE / BUF_DESTROY / BUF_QUERY | 缓冲域（lcr） |
| 32–47 | ACC_SUBMIT / ACC_CANCEL / ACC_QUERY | 加速器域（我/xmj） |

编号只允许追加、含义永不变。注意这是**项目私有编号**，不用 Linux 的 `_IOW` 宏编码——因为不与任何现有驱动混用同一个设备号空间。

**返回值约定**（容易踩坑，代码注释专门强调）：成功时返回**写回的字节数**（GET_VERSION 返回 8、GET_INFO 返回 32），无输出的命令返回 0；失败返回 -1 + errno。所以 guest 判成功要写 `>= 0` 而不是 `== 0`。

### 2.3 负载画像 EmbProfileV1（56 字节，调度域核心输入）

```rust
pub struct EmbProfileV1 {
    abi_version: u32,   // 必须 = 1
    struct_size: u32,   // ≥ 56（允许尾部全零扩展）
    task_class: u32,    // 0=HC 高关键控制 1=SC 必要感知 2=AI 3=BE 尽力而为
    flags: u32,         // v1 必须为 0
    runtime_lo_ns: u64, // LO 模式预算（正常情况下的执行时长预期）
    runtime_hi_ns: u64, // HI 模式预算（过载时保障的上限）
    deadline_ns: u64,   // 相对截止时间
    period_ns: u64,     // 周期
    cpu: u32, reserved0: u32,
}
```

**校验链**（`validate()`，纯函数、编译期可测）刻意从"结构完整"到"语义合理"排序：

1. 版本对 → 2. 长度够 → 3. flags==0（未知位**拒绝**而不是忽略——防御未来版本的字段被误读）→ 4. reserved0==0 → 5. 类别 ≤3 → 6. period>0 → 7. deadline≤period → 8. **0 < runtime_lo ≤ runtime_hi ≤ deadline**

第 8 条是调度理论的硬约束：正常消耗不能超过保障上限，保障上限不能超过截止时间，否则逻辑自相矛盾。

### 2.4 三域共用的关键规则

- **`ABI_ALIGN = 8`**：所有结构体 u64 对齐。`check_arg()` 校验用户指针：非空、按 8 对齐、`addr+len` 不溢出。**但只做形态校验**——真正的可写性由 `vm_write` 的可达性检查兜底（两层防御：防止用户态直接传内核地址骗内核写自己的数据结构）。
- **`MAX_SUBMISSION_BYTES = 16 MiB`**：单次提交上限，超限在设备层直接拒绝，避免无界计数。注释同时约束 lcr 的 memfd ring 单槽不得大于此值——**ABI 文件同时是跨模块的约束说明书**。
- **值参数 vs 指针参数**：BUF_DESTROY / ACC_CANCEL 的 arg 直接是 handle/job_id 数值（非指针）；UNREGISTER / JOB_BEGIN / JOB_END 必须 arg==0（拒绝"带垃圾参数的成功"）。`check_ioctl_arg()` 按命令逐一定义。

### 2.5 加速器域的"唯一终态"编码（我的模块）

```rust
ACC_STATE_NEW=0 → QUEUED=1 → RUNNING=2 → 终态{COMPLETED=3, CANCELED=4, EXPIRED=5, FAILED=6}
```

`ACC_TERMINAL_MIN = 3`：**状态 ≥3 即不可再迁移**。这个单一判据是"每个 job 恰好一个终态"的机器保证——取消和完成竞争时，谁先把状态 swap 到 ≥3 谁赢，另一个操作自然失败（AlreadyTerminal）。EXPIRED 是独立终态：**排队阶段就过期**（还没轮到执行就超过 deadline）的 job 直接判死，不再浪费执行。

### 2.6 消融开关（IOC_SET_ABLATION，为对照实验内置）

```rust
ABLATION_SCHED_LINK = 1 << 0;   // 关闭"调度模式 → buffer/accel"的降级联动
```

这就是方案 §14.1 的 C-S 消融：**同一份代码、运行时开关**切换"完整版"和"只留模式不联动"版——保证消融实验里两组跑的是完全相同的二进制，排除编译差异干扰。未定义的位一律拒绝（防止实验配置手滑写错还静默通过）。

### 2.7 错误码 AbiError（24 种）

按来源分三类：**参数形态**（Null/Misaligned/Overflow/PayloadTooLarge/UnexpectedArgument）、**画像语义**（版本/长度/flags/类别/时间参数）、**业务状态**（AlreadyRegistered/CapacityExhausted/PermissionDenied/AdmissionDenied/UnknownHandle/AlreadyTerminal...）。设备层把它们统一映射为 errno（EINVAL/ENOTTY/EDQUOT/EACCES...），guest 侧用标准 perror 就能打出可读错误。

### 2.8 计数快照的自检（EmbodiedInfo::validate）

GET_INFO 写回前内核先自检：版本匹配、`completions ≤ submissions`（没提交不可能有完成）、`submissions==0 时 bytes 必为 0`。**矛盾就返回 EINVAL，宁可失败也不吐脏数据**——这保证实验数据源头的可信度。

### 2.9 编译期布局守卫（文件最精彩的 40 行）

```rust
const _: () = {
    assert!(size_of::<EmbProfileV1>() == 56);
    assert!(offset_of!(EmbProfileV1, runtime_lo_ns) == 16);
    // ... 每个结构体的每个字段偏移
};
```

这段 `const` 块在**编译时**核对每个结构体的总长、对齐和每个字段的偏移量。任何人改字段（哪怕只是调换两个 u32 的顺序）都会让断言失败、**编译直接不过**——而不是运行时内存错位。配合 C 侧的 `_Static_assert(sizeof(struct emb_profile_v1) == 56)`，两端布局在各自编译期锁定。这就是文档头说的"ABI 冻结"的机器执行者。

## 3. 这个文件体现的三个工程原则（答辩可讲）

1. **先验防御**：所有用户输入在进业务逻辑前先过形态+语义双层校验（`check_ioctl_arg` + 各结构体 `validate()`），内核不信任任何用户指针和数据。
2. **失败要响**：保留位非零、未知 flag、垃圾参数全部**显式拒绝**，绝不静默忽略——静默兼容是 ABI 演进最大的敌人。
3. **契约机器化**：布局用编译断言锁、版本用握手锁、语义用白名单锁。人肉约定（"大家注意别改这个结构体"）全部变成代码可执行的检查。

## 4. 与其他文件的接口关系

| 依赖方向 | 内容 |
| --- | --- |
| 被设备层 `pseudofs/dev/embodied.rs` 调用 | decode_ioctl / check_ioctl_arg / 各 validate / 错误映射 |
| 被 sched 域使用 | EmbProfileV1、TASK_CLASS_*、AdmissionDenied 等错误 |
| 被 buffer 域使用 | EmbBufSpec/EmbBufStatus、MAX_SUBMISSION_BYTES、BUF_CLASS_MAX |
| 被 accel 域使用 | EmbAccSpec/EmbAccStatus、ACC_STATE_*、唯一终态判据 |
| guest C 侧镜像 | 同样的常量和 `_Static_assert`（见各测试程序头部） |

> 下一篇：`manager.rs` + `stats.rs` + `mod.rs`（全局注册表与生命周期）。
