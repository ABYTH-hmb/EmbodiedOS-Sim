# lcr 受管缓冲契约（冻结版 v1）

冻结日期：2026-11-25（计划 P1 的"冻结 owner/去重/额度契约"项）。目录：`/home/oslab/core_race/EmbodiedOS-Sim`，分支 `integration`。适用范围：`/dev/embodied` 的缓冲类命令（`BUF_CREATE 16` / `BUF_DESTROY 17` / `BUF_QUERY 18`）与设备文件 `mmap`。

本文只冻结**已经在内核里实现并有测试断言**的行为。凡是"打算做但还没做的"都单列在 §10，避免把设计意图当成既有契约（这是答辩时最容易被追问的点）。

## 1. 这份契约解决什么问题

同一块共享内存，应用自己用 `memfd_create` + `mmap` 就能做，内核在里面加的东西必须说清楚，否则"零拷贝"会被质疑成"应用本来就能做的事"。

本契约锁定的是三件应用自己做不了的事：

1. **额度治理**：谁能在哪一类下占多少字节，超了返回 `EDQUOT`（errno 122），而不是让一个背景任务把内存吃光。
2. **身份与代际**：对象句柄带代际号，槽位复用后旧句柄立刻失效，杜绝"销毁 A 之后用旧句柄操作 B"。
3. **生命周期归属**：对象什么时候真正还页、退配额，由内核判定（最后一个映射释放时），不依赖应用自觉。

数据面（页）仍然是**应用可见的普通映射**，内核不复制、不中转。所以对外表述应写成"受管共享缓冲"，而不是"内核零拷贝通道"。

## 2. 用到的名词

- **受管缓冲对象（managed buffer object）**：内核分配的、有 id/代际/类别/owner 的定长内存对象，通过 `BUF_CREATE` 建立。
- **句柄（handle）**：`u64`，编码 `id | (generation << 32)`；低 32 位是对象 id（从 1 单调递增，永不复用），高 32 位是代际（槽位每复用一次 +1）。
- **CLOSING**：对象已被 `BUF_DESTROY`（或 owner 线程已退出）摘出台账，但仍有映射持有它的状态。此状态**拒绝新映射**，但页与配额继续计账。
- **配额（quota）**：按类别的已用字节上限 + 全局上限，二者取严。
- **owner**：创建该对象的线程的调度器身份（`UserTaskRef::id()`），线程退出时按它回收。
- **降级缩放（quota scale）**：系统进入 HI/RECOVERING 模式时对类别上限打的折扣（见 §6）。
- **EDQUOT**：`EDQUOT` 是 Linux 的"磁盘配额超限"错误码（122），这里借用来表示"受管缓冲额度超限"。

## 3. 命令与结构体

三个命令的参数都是**指向用户态结构体的指针**；内核用 `vm_read`/`vm_write` 拷贝，要求**非空且 8 字节对齐**，地址+长度不得溢出（否则 `EFAULT`/`EINVAL`）。

| 命令 | 号 | 入参 | 出参 | 成功返回值 |
| --- | --- | --- | --- | --- |
| `BUF_CREATE` | 16 | `EmbBufSpec` 32B | 回写 `spec.out_handle` | 0 |
| `BUF_DESTROY` | 17 | `u64` 句柄（**值**，非指针） | — | 0 |
| `BUF_QUERY` | 18 | `EmbBufStatus` 48B（填 `abi_version`/`struct_size`/`handle`） | 回填 `class/size/quota_used/quota_limit` | 48（写回字节数） |

**判错约定**：内核 `ioctl` 成功时返回"写回字节数"，不是 0。所以 guest 侧一律用 `< 0` 判失败，不能用 `!= 0`（早期把 `GET_MODE` 的返回 4 当成错误，就是踩了这个坑）。只有 `BUF_CREATE`/`BUF_DESTROY` 的写回长度确实是 0。

`EmbBufSpec` 32 字节布局（`_Static_assert` 在两侧都校验）：

| 偏移 | 字段 | 类型 |
| --- | --- | --- |
| 0 | `abi_version` | u32（=1） |
| 4 | `struct_size` | u32（=32） |
| 8 | `task_class` | u32（HC=0, SC=1, AI=2, BE=3） |
| 12 | `flags` | u32（必须 0） |
| 16 | `size` | u64（字节） |
| 24 | `out_handle` | u64（出参） |

`EmbBufStatus` 48 字节：`abi_version(u32) struct_size(u32) class(u32) flags(u32) handle(u64) size(u64) quota_used(u64) quota_limit(u64)`。

## 4. 句柄与代际

- `id` 由全局 `AtomicU64` 递增分配，**从 1 开始，永不复用**。
- `generation` 来自全局代际计数器，每分配一次 +1，因此"同一槽位被复用"时代际必然变化。
- 所有按句柄操作（`DESTROY`/`QUERY`/`mmap`）都先 `unpack` 再按 `(id, generation)` 精确匹配；`id` 命中但代际不符 → `UnknownHandle` → `ENOENT`。
- 因此**旧句柄无法借 id 复用操作新对象**，旧映射也不会指到新对象上（映射持的是 `Arc`，不是槽位下标）。

对象表是定长 64 槽（`MAX_OBJECTS = 64`），锁内只做占槽/摘槽，页分配一律在锁外完成。

## 5. owner 与退出回收

- `BUF_CREATE` 时把 `current.id().as_u64()` 记为 owner。这是**线程的调度器身份**（内核里生成号任务的身份），不是 PID/TID 命名空间里可见的号。
- 线程退出时退出钩子（`task/ops.rs`）用 `thr.scheduler_id()` 取同一口径，调 `buffer::pool::forget_owner(tid)`，把该线程持有的对象全部推入 CLOSING。
- 历史缺陷（已修）：钩子原来用 `thr.tid().get()`，与注册时的 `current.id()` 不是同一个数，导致查表全部落空、对象与准入预算泄漏。修复后有断言：子进程建 64 KiB 后退出，配额必须回到退出前的水位（`BUFFER_EXIT_RECLAIM before=… after=… reclaimed=1`）。
- 进程退出时其全部线程依次退出，因此进程级回收是线程级回收的并集；映射由地址空间销毁负责解除，随即触发最终销毁。

## 6. 额度模型

| 项目 | 值 | 说明 |
| --- | --- | --- |
| 类别上限 | 4 MiB × 4 类 | `policy::QUOTA_LIMITS = [4MiB; 4]`，数值未与 hmb 最终冻结 |
| 全局上限 | 16 MiB | `policy::GLOBAL_LIMIT` |
| 降级缩放 | HI=500‰、RECOVERING=750‰、LO=1000‰ | `manager::quota_scale_per_mille()`，作用于类别上限 |
| 记账粒度 | 请求 `size`（页对齐前的逻辑字节） | 页按 `ceil(size/4K)` 分配，配额按逻辑字节记 |

两段式记账：`stats::checked_add` 只预检（不改状态），通过后在对象入表时才 `commit_add`。任何一步失败都不写台账——所以"超额被拒"之后配额水位必须与拒绝前完全一致，这是 §8 的 `BUFFER_NEG_LEDGER_STABLE` 断言。

降级缩放的意义：系统进入 HI（有任务超预算）后，低关键类别的可用额度按 500‰ 折算，新申请更容易被 `EDQUOT` 挡住。注意**缩放只影响新申请**，已存在的对象不会被强行收回（避免运行中把页抽走）。

## 7. mmap 协议

- 用户态这样映射：`mmap(NULL, length, PROT_READ|PROT_WRITE, MAP_SHARED, fd, (off_t)(handle << 12))`。
- 为什么是 `handle << 12`：mmap 的 offset 必须 4 KiB 对齐（`syscall/mm/mmap.rs:251` 硬校验），而句柄低 12 位是 id、不是 0；左移 12 位后既满足对齐，又能无损还原句柄。
- 内核侧：`DeviceOps::mmap(offset, length)` → `pool::map_for_user(offset >> 12, length)` → 返回 `DeviceMmap::PhysicalPages(pages, Some(MappingAnchor))`。
- `length` 会被截到 `min(length, size)` 再按页向上取整；实际映射长度由 `pages.len() * 4K` 决定。
- 只有 `MAP_SHARED` 会走设备 `mmap` 分支；`MAP_PRIVATE` 不走，会回落到普通文件映射并失败。
- 句柄无效/代际过期/**处于 CLOSING** → 设备返回 `DeviceMmap::None` → 内核回落到 `file_mmap`（devfs 没实现）→ `mmap` 失败，用户态看到 `errno = ENODEV (19)`。

## 8. 生命周期状态机

```
        BUF_CREATE
            │
            ▼
         LIVE ──── mmap (可多次，每次持一个 Arc<BufCore>) ──► 用户映射
            │                                                   │
   BUF_DESTROY / owner 退出                                     │
            │                                                   │
            ▼                                                   │
        CLOSING  ◄──── 新 mmap 被拒（ENODEV）                    │
            │                                                   │
            │  最后一个映射 munmap，最后一个 Arc 释放            │
            ▼                                                   │
        最终销毁：还页（dealloc_frame）+ 退配额 + 关账 ◄─────────┘
```

三条不变量（都有测试覆盖）：

1. **destroy 不等于回收**：`BUF_DESTROY` 之后若仍有映射，配额不变（`BUFFER_RECLAIM_DEFERRED`）。
2. **映射比句柄活得久**：destroy 之后既存映射仍可读写，且内容不被新对象复用（`BUFFER_MAPPING_SURVIVES_DESTROY`）。
3. **最终只销毁一次**：最后一个映射解除后配额回到基线，`buffer_closing_objects` 归零（`BUFFER_PAGES_RECLAIMED` / `BUFFER_CLOSING_RELEASED`）。

`BufCore::drop` 是唯一的最终销毁点：逐页 `crate::mm::dealloc_frame(page, PAGE_SIZE_4K)` → `stats::note_closing_release(size)` → `stats::commit_sub(class, size)`。因为 `Arc` 保证只 drop 一次，所以不存在重复还页。

## 9. errno 映射

| 内核错误 | errno | 触发场景 |
| --- | --- | --- |
| `BadAddress` | `EFAULT` | 结构体指针为空 |
| `InvalidInput` | `EINVAL` | 版本/长度/flags 不对、未知类别、`size == 0`、地址未 8 字节对齐 |
| `UnknownHandle` | `ENOENT` | 句柄不存在、代际过期、重复 destroy |
| `QuotaExceeded` | `EDQUOT` | 类别或全局额度不足（含降级缩放后的上限） |
| `PermissionDenied` | `EPERM` | 预留：类别权限（当前 HC 注册要 euid==0，缓冲未加同类限制） |
| `CapacityExhausted` | `EDQUOT` | 对象表满（64 槽）或页分配失败 |

## 10. 观测面（文本设备）

`read(/dev/embodied)` 返回 24 行 `key value` 文本，可直接 `grep`。缓冲相关：

| 键 | 含义 |
| --- | --- |
| `buffer_objects` | 在册对象数（含预填充的 64 KiB HC 控制对象） |
| `buffer_quota_rejects` | 配额拒绝累计次数（含降级联动拒绝） |
| `buffer_closing_objects` | 处于 CLOSING 的对象数（已摘台账、仍有映射） |
| `buffer_closing_bytes` | 处于 CLOSING 的字节数 |

`CLOSING` 两个计数是 P1 补的可观测化：没有它们，"延迟回收"只能靠配额水位间接推断，无法证明"确实有一个对象在等待最后一个映射"。

## 11. 尚未实现 / 由队友承担的接口

以下都**不在**本契约内，写在这里是为了避免误读：

1. **memfd 导入**：当前对象由内核分配页，应用把 `memfd` 交进来复用的路径没有实现（`EmbBufSpec` 里没有 fd 槽位）。若后续要让应用侧先填好数据再交给内核管理，需要新增命令（建议 19 `BUF_IMPORT`）与 `fixed_fd` 字段——这会改 ABI，需 hmb 同意。
2. **seal 校验**：没有导入路径，因此 `F_SEAL_SHRINK/GROW` 校验也无从谈起。
3. **job 租约（job lease）**：受管缓冲的"在途引用"目前只有映射一种（`Arc`），"AI job 正在读这个对象"这种引用不存在，因为 accel 的 job 结构里没有 buffer 句柄字段。这是与 xmj 的接口缺口，需求单见 §12。
4. **ring 接受管对象**：SPSC 环的槽目前仍是 guest 侧 `memfd` + 自管理游标，没有走 `BUF_CREATE`。计划的"ring 接租约"未做。
5. **跨进程 VMA 细节**：fork/exec/部分 munmap/mremap 已由 `Arc` 语义天然覆盖，但**没有专门用例**逐项验证（P3 的 12/6 项）。

## 12. 给 xmj 的 job lease 接口需求（本项 P1 无法自行完成）

accel job 结构 `EmbAccSpec` 现有字段：`abi_version/struct_size/class/flags/deadline_ns/duration_ns/out_job_id`。要让"AI job 持有缓冲引用"成立，需要补：

| 需求 | 建议 | 理由 |
| --- | --- | --- |
| job 可引用一个或多个缓冲句柄 | `EmbAccSpec` 增 `buf_handle u64`（先支持 1 个） | 没有引用，"在途引用"只剩映射，无法覆盖"提交后关掉映射"的用法 |
| 引用计入 CLOSING 判定 | 提交时 clone 一份 `Arc<BufCore>`，job 终态时释放 | 与映射同构，复用现有 `Arc` 计数，不需要新字段进内核对象 |
| 句柄代际在 job 生命周期内固定 | 提交时校验一次，之后不再校验 | 避免"提交后对象被销毁"导致 job 读已回收页 |
| 取消/过期也释放引用 | `CANCELED`/`EXPIRED` 都走同一释放路径 | 终态只进不出，保证不漏引用 |

在 xmj 补上这个字段之前，C 组的"完整联动"实际只覆盖调度准入 + 缓冲配额 + 映射生命周期，不覆盖"AI job 读缓冲"。

## 13. 冻结与变更流程

- 本文冻结的是**当前实现**，命令号 1–18 已写入 `kernel/src/embodied/abi.rs` 并被 hmb 的六个用例使用；新增命令一律取 19 起，且必须先确认 hmb 的 `abi.rs` 分区表。
- 改动结构体布局 = 改 ABI，需要同步改 `abi.rs` 的 `const _` 编译期断言、`workloads/embodied.h` 的 `_Static_assert`、以及 hmb 的 `embodied_uapi.h`（GUIDE 要求复用同一套结构）。
- 额度数值（4 MiB / 16 MiB / 0.5·0.75 缩放）**尚未与 hmb 冻结**，当前值来自 hmb 骨架，变更不需要改 ABI，但要同步 `policy.rs` 与报告里的数字。


---

## 13. v1.1 扩展（2026-11-29，lcr）：作业租约与受管导入

v1 冻结的三条命令（16/17/18）语义不变，只在其后追加三条命令。**追加而不改动**
的目的是让 v1 的既有程序继续可用：内核的 `decode_ioctl` 对未知命令返回 `ENOTTY`，
所以新程序也可以在老内核上用 `ENOTTY` 探测扩展是否存在。

### 13.1 命令号

| 命令 | 编号 | 入参 | 成功返回值 | 说明 |
|---|---|---|---|---|
| `IOC_BUF_ATTACH` | 19 | `struct emb_buf_attach *`（16 字节） | 0 | 为对象登记一条作业租约，回写租约号 |
| `IOC_BUF_DETACH` | 20 | `uint64_t` 租约号（值参数，非 0） | 0 | 释放租约 |
| `IOC_BUF_IMPORT` | 21 | `struct emb_buf_import *`（40 字节） | 0 | 把 memfd 纳入配额与生命周期，回写句柄 |

**判错仍然是 `< 0`**（errno 有效）。这三个命令成功时都返回 0，与 `BUF_CREATE`/
`BUF_DESTROY` 一致；不要套用 `GET_MODE`/`BUF_QUERY` 那种"返回写回字节数"的判据。

### 13.2 结构体布局

`struct emb_buf_attach`（16 字节）

| 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|
| 0 | `handle` | `u64` | 目标对象句柄（`id | generation<<32`） |
| 8 | `out_lease` | `u64` | 内核回写的租约号，0 表示无效 |

`struct emb_buf_import`（40 字节）

| 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|
| 0 | `abi_version` | `u32` | 必须等于 1 |
| 4 | `struct_size` | `u32` | 必须等于 40 |
| 8 | `task_class` | `u32` | 0..3（HC/SC/AI/BE） |
| 12 | `flags` | `u32` | 必须为 0 |
| 16 | `fd` | `i32` | 待导入的 memfd |
| 20 | `reserved` | `u32` | 必须为 0 |
| 24 | `length` | `u64` | 受管长度：非 0、4 KiB 对齐、不超过文件实际大小 |
| 32 | `out_handle` | `u64` | 内核回写的句柄 |

两个结构体与内核 `abi.rs` 的 `EmbBufAttach`/`EmbBufImport` 逐字段对应，内核侧有
编译期 `size_of`/`offset_of` 断言，用户态侧有 `_Static_assert`（16/40 字节）。

### 13.3 作业租约的语义

- **目的**：作业（推理、写盘、跨节点传输）正在读某块缓冲时，`BUF_DESTROY` 不能把
  页回收掉。租约就是"在途引用"的内核侧凭证。
- **登记条件**：只能对 LIVE 对象登记。对象一旦进入 CLOSING（`BUF_DESTROY` 或
  owner 退出），`ATTACH` 返回 `ENOENT`，新映射也被拒。
- **持有效果**：`BUF_DESTROY` 照常成功（台账引用被摘、对象进 CLOSING、计入
  `buffer_closing_bytes`），但页与配额不回收；`BUFFER_IMPORT_LEASE_HELD
  closing_bytes=16384` 就是在证明这件事。
- **释放**：`DETACH` 之后最后一个引用消失，`BufCore::drop` 执行，页与额度才回账。
  重复 `DETACH` 返回 `ENOENT`（租约号已被消费），不会重复退账。
- **退出兜底**：owner 线程退出时 `forget_owner` 同时摘对象与租约，避免"owner 已死、
  租约却永远钉住对象"。
- **边界（必须写进报告）**：租约保护的是"内核什么时候回收页"，**不阻止**仍持有可写
  映射的用户进程改写 payload；它不是数据一致性机制。

### 13.4 受管导入的语义与校验顺序

"导入"不是"复制"。数据页始终在调用者的 memfd 里，内核只做四件事：登记类别与 owner、
按 `length` 计账、把 memfd 钉住（`BufCore.backing: Option<Arc<Memfd>>`）、发一个带
代际的句柄。因此：

- 导入对象**没有内核页**，`mmap(handle<<12)` 返回 `ENODEV`（`map_for_user` 对空页表
  返回 `None`，设备层给 `DeviceMmap::None`，devfs 节点没有 `file_mmap` → ENODEV）。
  用户要访问数据，直接映射自己那个 fd 即可。
- 导入对象参与配额与生命周期：超额 `EDQUOT`；`BUF_DESTROY` 后进 CLOSING；owner 退出
  回收；`BUF_QUERY` 可查到类别、长度、配额。

校验顺序（任一步失败都不提交任何状态，因此"回滚"是天然的）：

1. `struct_size` == 40、`abi_version` == 1（否则 `EINVAL`：`StructSizeTooSmall`/
   `UnsupportedAbiVersion` 一类）；
2. `flags` == 0、`reserved` == 0（否则 `EINVAL`）；
3. 类别 ≤ 3（否则 `EINVAL`）；
4. `length` 非 0、≤ 16 MiB、4 KiB 对齐（否则 `EINVAL`）；
5. `fd` 必须解析成 memfd（`<Memfd as FileLike>::from_fd`），普通文件/坏 fd → `EINVAL`；
6. seal 必须同时包含 `F_SEAL_SHRINK`(0x0002) 与 `F_SEAL_GROW`(0x0004)，否则 `EACCES`(13)
   （内核 `SealsMissing` → `VfsError::PermissionDenied`；本仓把 PermissionDenied 映射为 EACCES 而不是 EPERM，实测 errno=13）
   —— 否则用户还能改大小，"内核保存的长度"就不可信；
7. `length` 不得超过文件实际大小（否则 `EINVAL`）；
8. 降级联动：HI 模式下低关键类别拒新分配（`EDQUOT`）；
9. 配额预检 `stats::checked_add`（类别 4 MiB、全局 16 MiB，随降级缩放 500/750/1000‰）；
10. 提交台账 + `buffer_imported_objects += 1`。

### 13.5 观测面新增两个键

文本观测面从 24 行变 26 行，追加在 `buffer_quota_rejects` 之后：

- `buffer_imported_objects`：自启动以来累计成功导入的对象数（单调计数）；
- `buffer_job_leases`：当前有效租约数（可增可减，归零表示没有在途作业）。

既有键的偏移不变（新键插在中间而非末尾会让按行号读的脚本失效，这一点已在契约里
标注：**读文本面必须按 key 匹配，不要按行号**）。

### 13.6 v1.1 仍未实现（如实列出）

- 不做数据复制、不做 DMA/DMA-BUF/IOMMU：导入对象的页始终在用户地址空间里；
- 不做跨进程映射导出（另一个进程想映射，需要自己拿到那个 fd 并导入）；
- 作业租约只保护回收时机，不保证 payload 不被恶意改写；
- 不实现 `mlock`/驻留状态导出（`EmbBufStatus` 没有 `resident` 字段）。
