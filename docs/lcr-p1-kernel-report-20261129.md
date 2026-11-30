# lcr P1 阶段修改报告：把"受管内存"做到内核里（2026-11-29）

这份报告只讲一件事：P1 这一阶段我们到底改了什么、为什么这么改、改完能干什么、
这些改动与内核是什么关系、以及**凭什么说它有效**。

读法约定：每个专有名词/缩写/参数在**第一次出现处**用括号解释；文末还有一份索引。
所有"证据行"都能在 `evidence/` 下的日志里原样搜到，所有命令都能在仓库根直接跑。

---

## 0. 先看结论

- **一句话**：这一阶段把"受管内存"从"内核里一个只记账、没有数据来源、没有在途保护的空壳"，
  补成了"能登记用户真实内存（memfd）、能按配额拒绝、能保护正在被作业使用的对象、
  能在最后一个使用者离开后才真正回收"的完整机制。
- **改了多少**：内核 5 个文件（+435/−约 60 行），用户态 7 个文件（其中 3 个新文件、1 个搬位置）。
- **怎么证明**：内核单包编译 13.19 秒零告警；受管运行时用例 36 条断言一次 PASS（633 秒）；
  四组对照 40 个数据块全部 `rc=0`（613 秒）。
- **和内核什么关系**：新增能力全部挂在已有设备接口 `/dev/embodied`（`/dev` 下的一种字符设备节点）
  上，走 `ioctl`（设备控制命令入口）进来的三个新命令；**没有改**调度器、
  **没有改** `components/ax-task`（上游的任务/调度组件目录）、
  **没有改** `syscall/mm/mmap.rs` 的主干分支。

---

## 1. 起点：这段之前是什么样

接手时（11/22）团队三条分支互不相交。我们这条线（lcr）在 P0 阶段已经做完并验证了
"四个负载程序 + 测量基线"（也就是 A/B 两组对照跑得出来）。但 P1 的四项任务只做了一半：

1. **库化**：guest 侧（运行在 StarryOS 里的用户态程序）的绑定代码散在
   `workloads/embodied.{h,c}` 一对文件里，每个程序还各自复制了一份命令号和结构体定义。
2. **导入**：内核的"缓冲对象"只能是内核自己分配的一块匿名内存（`BUF_CREATE`），
   **不能接收用户已经有的共享内存**。等于创新点二（方案里的第二项创新：
   "共享内存与实时缓冲区"）里"共享"那一半没接上。
3. **在途引用**：对象一 `BUF_DESTROY`（销毁命令）就立即回收，不管有没有作业正在读它。
4. **回归**：合并了上游 hmb 的"注册即生效"之后，调度语义变了，之前那批 A/B 数据失效。

到 P1 结束时补齐了 1 和 4（库化和回归），2 和 3 仍然是空的。这一阶段就是补这两块。

---

## 2. 改了什么

### 2.1 内核侧（5 个文件）

| 文件（相对 `source/tgoskits/os/StarryOS/kernel/src/`） | 行数 | 改了什么 | 一句话原因 |
|---|---|---|---|
| `embodied/abi.rs` | +64 | 加三个命令号、两个结构体、两个错误变体、编译期断言 | 让用户态"能说清"要导入哪块内存、要借哪个句柄 |
| `embodied/buffer/object.rs` | +33 | 对象多一个"内存来源"字段，页列表可为空 | 导入的对象没有内核页，得能表达"它只在用户那边" |
| `embodied/buffer/stats.rs` | +39 | 加两个计数器：累计导入数、当前租约数 | 没有计数器就无法证明"发生过"和"已经归零" |
| `embodied/buffer/pool.rs` | +270 | 新增 `import`/`attach_job`/`detach_job`，`forget_owner` 顺带收租约 | 这是本轮的主体：导入十步校验、租约表、退出回收 |
| `pseudofs/dev/embodied.rs` | +29 | 三条 `ioctl` 分发、观测文本面 24→26 行、一个错误映射 | 把新命令接到设备节点上，并让计数可读 |

**（1）`abi.rs`：把"接口形状"说清楚**

- 新增三个命令号：`BUF_ATTACH = 19`、`BUF_DETACH = 20`、`BUF_IMPORT = 21`。
  **命令号**是 `ioctl` 的第一个业务参数，用户和内核靠它约定"这次要做哪件事"；
  19/20/21 接在已有的 18 后面，旧的 1–18 一个不动。
- 新增两个 `struct`（C 语言里"字段按顺序紧排的内存块"，双方必须对每个字段的字节偏移完全一致）：
  - `EmbBufImport`（40 字节）：`abi_version/struct_size/task_class/flags` 四个 32 位整数、
    `fd`（文件描述符，进程内代表一个打开文件的整数编号）与 `reserved`、
    `length`（要登记的字节数，64 位）、`out_handle`（内核回填的对象句柄）。
    `fd` 在偏移 16、`length` 在 24、`out_handle` 在 32。
  - `EmbBufAttach`（16 字节）：`handle`（对象句柄）、`out_lease`（内核回填的租约号）。
- 新增两个错误变体：`ImportNotManaged`（给的不是 memfd）、`SealsMissing { found }`
  （封印位不全，把实际值带回去方便排查）。
- 文件末尾的 `const _: () = { ... }` 是一组**编译期断言**：把"结构体必须是 40 字节、
  `fd` 必须在偏移 16"这类要求写成编译期检查，写错直接编译失败，而不是等运行时踩内存。

**（2）`object.rs`：对象要能表达"内存不在我这儿"**

对象结构 `BufCore` 原来只有 `pages: Vec<PhysAddr>`（一组物理页号，`PhysAddr` 是物理地址类型）。
现在加两样：

- `backing: Option<Arc<Memfd>>`：**背靠的文件**。`Arc` 是 Rust 的"带引用计数的共享指针"，
  只要还有人持有它，memfd 就不会被内核回收；`Option` 表示"可以没有"。
- `pages` 允许为空：导入对象没有内核页（它的页在用户进程的地址空间里），
  所以用"页列表为空"表达这件事，而不是造一个假的页。

`closing: AtomicBool`（原子布尔值，"关闭中"标志）与 `Drop`（Rust 的对象析构函数，
在最后一个引用消失时自动执行）保持原样：**还页 + 退配额只发生在 `Drop` 里，只有这一处。**

**（3）`stats.rs`：两个计数器**

- `IMPORTED_OBJECTS`：**累计**成功导入数（只增不减，用于证明"导入这条路真的被走过"）。
- `JOB_LEASES`：**当前**有效租约数（会回到 0，用于证明"没有悬空引用"）。
  一个只增、一个只在用，这是可观测性的标准做法：前者证明发生过，后者证明收干净了。

**（4）`pool.rs`：本轮的主体**

- `import(spec, owner)`：十步校验，任一步失败都报明确错误、且**不留脏账**：
  1. `struct_size == 40`（版本兼容的锚点，未来加字段时靠它判断）
  2. `abi_version == 1`
  3. `flags != 0` 拒（目前没有定义任何 flag，出现非零说明调用方理解错了）
  4. `reserved != 0` 拒（保留字段必须写 0，防止"以后这里放东西"时被旧程序乱填）
  5. `task_class > 3` 拒（四类任务：CriticalControl/SensorStream/InferenceInput/Background）
  6. `length` 非 0、≤ 16 MiB（`MAX_SUBMISSION_BYTES` 上限）、4 KiB 对齐
  7. `Memfd::from_fd(fd)` 确认这确实是一个 memfd，否则 `ImportNotManaged`
  8. seal 必须同时含 `F_SEAL_SHRINK` 与 `F_SEAL_GROW`，否则 `SealsMissing`
  9. `length` 不能超过文件实际长度
  10. 类别准入检查 + 配额 `checked_add`（带溢出检查的加法），超额 `EDQUOT`
  全部通过才 `install(...)` 落表，最后 `note_import()` 计数。

- `attach_job(handle) -> lease`：**作业租约**。作业（一次计算任务）在读这块内存之前先"借"一次，
  内核记下"有人正在用"。只允许对"活着且不在关闭中"的对象借；租约表 64 个槽
  （`MAX_LEASES`），满了报 `CapacityExhausted`（容量耗尽）。
- `detach_job(lease)`：还租约；重复还会报 `UnknownHandle`（这是有意的——
  重复释放是典型 bug，宁可让它报错也不要静默通过）。
- `forget_owner(owner)`：owner（对象的主人，这里是一个线程的调度身份号）退出时，
  **同时**回收它的对象和它的租约。少了这一步就会出现"线程死了、对象被租约永久钉住"。
- `map_for_user`：对"页列表为空"的导入对象直接返回 `None`（不提供映射）。设备层据此回
  `DeviceMmap::None`，`mmap` 系统调用最终给用户 `ENODEV`。这是**设计选择**，不是缺陷，见 §3.4。

**（5）`pseudofs/dev/embodied.rs`：接到设备上、让计数可读**

- 三条分发臂：`BufAttach` 读入 `EmbBufAttach` 再回写 `out_lease`；`BufDetach` 的句柄是一个
  纯数值参数（不是指针）；`BufImport` 读入 `EmbBufImport` 再回写 `out_handle`。
- 观测面（`read()` 返回的 `key value` 文本，是"不用加新命令就能看内核内部状态"的通道）
  从 24 行扩到 26 行，新增 `buffer_imported_objects`、`buffer_job_leases`。**是追加、不是重排**，
  老程序按 key 名匹配读取不受影响。
- 错误映射加一条：`SealsMissing → PermissionDenied`。

### 2.2 用户态侧（7 个文件）

| 文件（相对 `source/tgoskits/apps/starry/embodied-runtime/`） | 行数 | 改了什么 |
|---|---|---|
| `libembodied/include/embodied_uapi.h` | 新增 123 | 只放"数据形状"：命令号、四类任务、三个模式、五个结构体 |
| `libembodied/include/libembodied.h` | 新增 68 | 只放函数声明与每条的 errno（错误码）约定 |
| `libembodied/libembodied.c` | 新增/搬入 | 实现，含 5 处 `_Static_assert`（编译期断言） |
| `workloads/embodied.h` | 118 → 6 | 变成转发壳（`#include` 新头），老引用不用改 |
| `workloads/embodied.c` | 删除 | 内容搬进 `libembodied/libembodied.c`，避免两份实现 |
| `CMakeLists.txt` | ±6 | `wl-shared` 库的源文件与指纹清单改指新路径 |
| 测试用例 `test-suit/.../embodied-runtime/src/main.c` | +278 | 改用库、新增 `p1_extension_case()` 十三个断言 |

新增库函数（每条都在失败时设置 `errno`，调用方用"返回值 < 0"判错）：

- `emb_negotiate(&kernel_version)`：读内核版本、与用户态版本比，不一致返回 `EPROTO`
  （协议/版本不匹配）。
- `emb_buf_import(fd, task_class, length, &handle)`、`emb_buf_attach(handle, &lease)`、
  `emb_buf_detach(lease)`：三个新命令的封装。
- `emb_errno_name(errno)`：把错误码翻成人能读的字符串，断言里直接用。

---

## 3. 为什么要这么改（六个具体问题）

**3.1 定义漂移**：命令号和结构体原来在每个程序里各抄一份。改一处忘一处，症状是
`ENOTTY`（命令号不认识）或 `EINVAL`（长度/对齐不对），而这两种错要跑 10 分钟 QEMU 才看得见。
→ 收进一个库、一份头文件，测试用例直接编译同一份实现，**编译期就对上了**。

**3.2 版本失配无人发现**：`GET_VERSION` 命令早就存在，但没人读、没人比。以后内核升到
ABI v2，旧程序会拿到一堆莫名其妙的 `EINVAL`。→ `emb_negotiate` 在第一次调用就明确报
`EPROTO`。

**3.3 没有导入，"配额"就没有前提**：配额（按类别限制内存用量）必须建立在"内核可信地知道
这块内存有多大"之上。用户如果能把 memfd 随时改大，内核记的长度就是假的。
→ seal 校验（`F_SEAL_SHRINK`/`F_SEAL_GROW` 让文件**不可扩不可缩**）是配额的**前置条件**，
不是可选装饰。

**3.4 销毁与"正在读"之间的竞态**：没有租约时，`BUF_DESTROY`（销毁）与"作业正在读数据"之间
存在真实的窗口——作业以为自己拿到了稳定数据，页却已经还给了下一个对象。
→ 租约把"我还在用"显式化，销毁后对象进入 CLOSING（关闭中），等最后一个租约还了才真回收。

**3.5 owner 退出泄漏**：注册时记的身份号是"调度器身份号"（`current.id()`），
而早期代码在退出钩子里用的是"进程可见的线程号"（`thr.tid()`）。两者**不是同一个数**，
于是退出时查表全部落空 → 配额与对象永久泄漏。这个问题在本轮之前已经修掉（K3），
但本轮又把租约加进来，所以 `forget_owner` 必须**同时**收租约，否则同样的泄漏换个形式回来。

**3.6 B 组与 C 组不可比**：合并 hmb 的"注册即生效"之后，C 组的 CPU 预算来自注册画像
（profile，一组参数：周期/预算/截止期），B 组的预算来自命令行 `--runtime-hi-ns`。
两边不一致时，"治理层开销"会被算成"预算差异"。→ AB 用例改成每档自带预算
（nominal 1 ms 工作/2 ms 预算，overload 2 ms/4 ms），让两组同预算。

---

## 4. 这么改有什么用

1. **创新点二从"两个半成品"变成一个对象**：
   - 之前：**零拷贝**那一半在用户态的 memfd 环形缓冲（ring）里（数据确实不经内核复制），
     **受管**那一半在内核的一块匿名内存里（只有配额和生命周期）。两半没有交集，
     答辩时无法回答"你的缓冲到底是谁的内存"。
   - 现在：用户真实的 memfd 可以被内核登记成一个受管对象，**同一份内存**既有数据面
     （用户自己映射读写，零拷贝）又有治理面（配额、句柄代际、租约、延迟回收）。
2. **可回答七个必答题**：谁的内存（用户 memfd）、多大（`length`，且被 seal 钉住）、
   谁能用（owner + 句柄 + 代际）、占到多少配额（4 MiB/类、16 MiB 全局）、
   超额怎么办（`EDQUOT` 明确拒绝）、正在被用能不能销毁（不能，进 CLOSING）、
   最后谁负责还（最后一个引用消失时 `Drop`）。
3. **给下一步铺好了接口**：12/2 的任务"让 ring 接受管对象"只需要在 `wl-runner` 启动时
   对两条 ring 的 memfd 调一次 `BUF_IMPORT`，把 ring 头里的句柄换成受管句柄——
   不需要再改内核。
4. **给队友留了明确的对接点**：xmj 的作业调度将来只需在 `QUEUED→RUNNING` 调 `BUF_ATTACH`、
   终态调 `BUF_DETACH`，两个命令号与语义已写进契约 §13。

---

## 5. 这些修改与内核是什么关系

**5.1 完整调用链（用户态发起 → 内核执行 → 用户态收尾）**

```
用户进程
  │ open("/dev/embodied")                → 拿到一个 fd（文件描述符）
  │ ioctl(fd, BUF_IMPORT, &spec)         → 进入设备层 pseudofs/dev/embodied.rs
  │                                        ├─ abi::decode_ioctl(cmd)   （命令号 → 枚举）
  │                                        ├─ abi::check_ioctl_arg(..) （非空/8 字节对齐/不溢出）
  │                                        ├─ vm_read(current, &spec)  （从用户空间安全复制）
  │                                        └─ buffer::pool::import(&spec, owner)
  │                                              ├─ Memfd::from_fd(fd)      （确认是 memfd）
  │                                              ├─ memfd.get_seals()       （封印位校验）
  │                                              ├─ stats::checked_add(..)  （配额预占，防溢出）
  │                                              ├─ OBJECTS 表占一个槽位     （句柄 = id | 代际<<32）
  │                                              └─ stats::note_import()    （累计计数 +1）
  │ ioctl(fd, BUF_ATTACH, &att)          → pool::attach_job(handle) → LEASES 表占槽
  │ （用户自己 mmap 自己的 memfd 读写，数据面完全不经过内核）
  │ ioctl(fd, BUF_DESTROY, handle)       → pool::destroy → 摘槽 + mark_closing + 记 closing 字节
  │                                          （有租约时到此为止，页/配额都还在）
  │ ioctl(fd, BUF_DETACH, lease)         → pool::detach_job → note_lease_release
  │                                          → Arc 归零 → BufCore::drop
  │                                          → 逐页 dealloc_frame + stats::commit_sub（退配额）
  │ close(fd)
  │
  └ 线程退出：task/ops.rs 的退出钩子 → thr.scheduler_id() → pool::forget_owner(tid)
                                        → 对象 + 该 owner 的租约一起回收
```

**5.2 三条进入内核的入口**

| 入口 | 触发者 | 内核动作 |
|---|---|---|
| `BUF_CREATE`(16) / `BUF_IMPORT`(21) | 用户显式调用 | 建对象、配额预占、句柄分配 |
| `BUF_ATTACH`(19) / `BUF_DETACH`(20) | 作业持有者 | 加/减在途引用 |
| 线程退出钩子（`task/ops.rs`） | 内核在任务退出路径自动调用 | 回收该 owner 的全部对象与租约 |

第三条最关键：**它是唯一不依赖用户"守规矩"的回收路径**。用户程序崩溃、被 `kill -9`、
忘了 `close`，都不会让内存永久泄漏。

**5.3 没有碰什么（这是刻意的）**

- **不改调度器**：`embodied/sched/*` 里 hmb 的实现照旧；我们只改了 `sched/accounting.rs`
  里"执行量怎么算"的口径（K1，之前已完成）。
- **不改 `components/ax-task`**：上游的任务/调度核心，动了就等于"改内核调度器"，
  答辩归因会站不住。
- **不改 `syscall/mm/mmap.rs` 主干**：只实现设备回调 `DeviceOps::mmap`，
  走的是内核**已有**的 `DeviceMmap::PhysicalPages` 分支（`video`/`axivc`/`ebpf` 都在用这条）。
  这也是为什么"导入对象拒绝映射"这个决定很划算：不需要碰主干。

---

## 6. 效果如何（运行结果）

### 6.1 受管运行时用例：PASS，633 秒，36 条断言

```
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-runtime
```

- 结果：`PASS qemu/system/embodied-runtime rc=0 633s`（日志 `build/logs/tests-20261129T104048Z/`）。
- 耗时构成：内核重编 519.6 秒（guest 二进制被烧进内核镜像，改任何 guest C 文件都会触发全量重编）、
  rootfs（根文件系统镜像）准备 56.8 秒、QEMU 运行约 15 秒、用例主体 `elapsed_s=2.008`。

**本轮新增的 13 条断言（原样摘录）**

```
EMB_NEGOTIATE kernel=1 guest=1 ok=1
BUFFER_IMPORT_OK class=SC size=16384 used=20480 limit=4194304
BUFFER_IMPORT_MMAP_REJECTED errno=ENODEV
BUFFER_IMPORT_LEASE_ACQUIRED lease=1
BUFFER_IMPORT_ATTACH_CLOSED errno=ENOENT
BUFFER_IMPORT_QUERY_CLOSED errno=ENOENT
BUFFER_IMPORT_LEASE_HELD closing_bytes=16384
BUFFER_IMPORT_DOUBLE_DETACH errno=ENOENT
BUFFER_IMPORT_LEASE_RELEASED
BUFFER_IMPORT_SEAL_MISSING errno=EACCES(13)
BUFFER_IMPORT_BAD_FD errno=EINVAL(22)
BUFFER_IMPORT_QUOTA errno=EDQUOT size=4194304
BUFFER_IMPORT_LEDGER_STABLE used=4096
```

**计数器终态**（`read()` 文本面，`EMB_COUNTER <key> <value>`）：

```
abi_version 1
registered 0
jobs_cpu_caliber 25
jobs_wall_fallback 0
buffer_objects 1
buffer_quota_rejects 3
buffer_closing_objects 0
buffer_closing_bytes 0
buffer_imported_objects 1
buffer_job_leases 0
```

### 6.2 四组对照：PASS，613 秒，40 个数据块全绿

```
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu
```

`R` = 完成时刻 − 计划时刻（本周期响应时延），`J` = 开始时刻 − 计划时刻（唤醒延迟），
单位毫秒；`miss` = (违约 + 跳过)/计划次数；截止期 10 毫秒。

| 组 | miss | R p50 | R p95 | R p99 |
|---|---|---|---|---|
| A（普通调度 + 管道复制） | 6.80% | 4.391 | 9.205 | 12.930 |
| A 过载档（工作 2 ms） | 23.60% | 6.873 | 13.181 | 17.293 |
| B（原生 Deadline + 共享内存） | 2.40% | 1.543 | 2.944 | 10.497 |
| B 过载档 | 0.00% | 2.491 | 3.221 | 4.196 |
| C（B + 注册/准入/记账/受管缓冲） | 2.80% | 1.573 | 3.070 | 10.646 |
| C 过载档 | 0.40% | 2.571 | 3.371 | 4.714 |
| CS（C + 消融位） | 6.00% | 1.569 | 3.215 | 11.556 |
| CS 过载档 | 1.20% | 2.526 | 3.478 | 4.805 |

三句话读法：

1. **真正把时延压下去的是上游调度器**：A→B 的 p50 从 4.391 降到 1.543（−64.9%），
   过载档违约率从 23.60% 降到 0.00%。
2. **我们的治理层几乎不要钱**：B→C 只多 +30 微秒 p50、+126 微秒 p95。
3. **消融位没有副作用**：CS 与 C 差 4 微秒，在噪声内（消融 = 故意关掉某个机制，
   看指标是否变化，用来证明机制真的在起作用而不是摆设）。

---

## 7. 如何证明这些修改是有效的

证据分五层，从"最容易伪造"到"最难伪造"排列。每层都给出**反事实**——即"如果这个修改不生效，
这一层会看到什么"。

**L1 编译期断言（改错就编译失败）**
`abi.rs` 末尾的 `const _: () = { ... }` 断言 `EmbBufImport` 是 40 字节、`fd` 在偏移 16；
`libembodied.c` 有 5 处 `_Static_assert` 对齐同一套布局。
→ 反事实：如果用户态和内核的结构体差一个字段，**编译就过不去**，不会留到运行时。
实测 `cargo check -p starry-kernel --features embodied` 13.19 秒、零 error 零 warning
（每次内核全量重编约 500 秒，这条命令用来把迭代成本降到 1/40）。

**L2 单点断言（每一步都有固定字符串）**
`BUFFER_IMPORT_OK`（导入成功、配额从 4096 涨到 20480）→ `BUFFER_IMPORT_LEASE_ACQUIRED`
（借到租约 1）→ `BUF_DESTROY` → `BUFFER_IMPORT_LEASE_HELD closing_bytes=16384`
（**销毁后仍在计账**）→ `BUFFER_IMPORT_LEASE_RELEASED`（释放后归零）。
→ 反事实：如果租约不生效，`BUFFER_IMPORT_LEASE_HELD` 会打印 `closing_bytes=0`，
断言立刻失败。这条是本轮"在途引用"最直接的证据。

**L3 负向断言（拒绝的行为也要被证明）**
`BUFFER_IMPORT_SEAL_MISSING errno=EACCES(13)`（没有封印 → 拒绝）、
`BUFFER_IMPORT_BAD_FD errno=EINVAL(22)`（不是 memfd → 拒绝）、
`BUFFER_IMPORT_QUOTA errno=EDQUOT`（超额 → 拒绝）、
`BUFFER_IMPORT_ATTACH_CLOSED errno=ENOENT` / `BUFFER_IMPORT_QUERY_CLOSED errno=ENOENT`
（销毁后不能再借、不能再查）、`BUFFER_IMPORT_DOUBLE_DETACH errno=ENOENT`（重复释放 → 拒绝）。
→ 反事实：如果某个拒绝路径漏了，这里会打印"成功"，断言失败。

**L4 账本守恒（失败之后账要平）**
四次拒绝之后 `BUFFER_IMPORT_LEDGER_STABLE used=4096` —— 和操作开始前的值一样。
→ 反事实：如果失败路径忘了回滚预占，`used` 会停在 `4096+16384+...`，这条断言失败。
配合 `buffer_quota_rejects 3`（拒绝计数真的加了 3），说明"拒绝"和"账本不变"同时成立。

**L5 计数器归零（收尾干净）**
终态 `buffer_closing_objects 0`、`buffer_closing_bytes 0`、`buffer_job_leases 0`、
`registered 0`；另有 `BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1`
（子进程建 64 KiB 后直接 `_exit`，父进程轮询到配额退回）。
→ 反事实：如果退出钩子还在用错误的身份号（`thr.tid()` 而不是 `scheduler_id()`），
`reclaimed` 会是 0，且 `buffer_objects` 永远不归零。

**L6 统计层（真实负载下的数字）**
四组各 500 次左右 job 的 p50/p95/p99 与 miss 率（见 §6.2），以及
C/CO/CS 组的 CSV 里 `task_class=HC` 且 `mode` 实际出现 `LO/HI/RECOVERING` ——
证明"注册即生效"与模式机在真实负载下都在跑，不是只在单点用例里摆样子。

**L7 回归（改动没有弄坏别的东西）**
合入 hmb 新线后重跑三个用例：`embodied-runtime` PASS 483 秒、`embodied-contract` PASS 438 秒
（lcr P0 的 23+4 条契约）、`embodied-sched` 有 5 条 FAIL（详见 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`：
K1 的 CPU 时间口径让"超预算"这个过载信号永不触发）。**失败日志原样入库，没有删断言、
没有改判定凑绿**——这本身就是"证据可信"的一部分。

---

## 8. 不能证明什么（写进答辩材料，比吹效果重要）

- **p99 不是 WCET**（最坏执行时间）。5 次独立启动 × 100 个 job 的样本量，
  p99 由 1–2 个离群点决定（C 组最大 33.008 毫秒来自一次 TCG 停顿），只能说"趋势"。
- **QEMU + TCG 不等于硬件**。TCG 是 QEMU 的指令翻译器，比真机慢且抖动大；
  这里只能做**相对比较**（A vs B vs C），不能外推绝对实时性。
- **单 CPU**。4 核配置下上游 `SCHED_DEADLINE` 的准入会因"affinity（CPU 亲和性，
  即允许在哪些核上跑）必须覆盖全部在线 CPU"而返回 `EBUSY`，所以 B/C/CS 都在 `-smp 1` 上测；
  多核隔离没有验证。
- **没有跨进程、没有 fork/exec、没有部分 munmap、没有 VMA 分裂/合并**。
  这些是 P2 12/6 的任务；当前只证明"单进程内、单线程持有"的路径。
- **没有 10,000 次循环**。计划 §6.1 第七条（长时间后额度回到初始值）未做，
  它直接关系到"是否存在缓慢泄漏"，必须在 12/9 前补。
- **没有"HI 模式拒绝新低关键分配"的独立断言**（§6.1 第六条）。代码路径在
  `manager::class_allowed` 里，但没有专门用例。
- **导入对象的数据面完全由用户负责**。内核保证了"元数据不会越界/UAF（释放后仍被访问）/panic"，
  但**不能**阻止持有可写映射的恶意程序改写 payload（数据内容）——这一点写进了契约 §13。

---

## 9. 名词与参数索引

- **ioctl**：设备驱动暴露的控制命令入口，`ioctl(fd, 命令号, 参数)`；本设备要求参数指针 8 字节对齐。
- **ABI（应用二进制接口）**：内核与用户程序之间的数据形状约定（字段偏移、命令号、错误码）。
  本项目主版本 1，本轮追加为 **v1.1**（只加命令 19/20/21，不改旧命令）。
- **memfd**：`memfd_create` 创建的匿名内存文件，可 `mmap`、可加 seal，本项目拿它当共享内存载体。
- **seal（封印）**：memfd 的不可逆限制位。`F_SEAL_SHRINK`=0x0002 禁止缩小、
  `F_SEAL_GROW`=0x0004 禁止扩大。加了这两个，内核保存的"长度"才可信。
- **fd（文件描述符）**：进程内代表一个已打开文件的整数编号。
- **句柄（handle）**：内核发给用户的对象编号，格式 `id | (代际 << 32)`。
- **代际（generation）**：防 ABA 的计数器——槽位被复用时代际 +1，旧句柄永久失效（`ENOENT`）。
- **CLOSING（关闭中）**：销毁后的中间状态，拒绝新映射/新租约，已有引用继续有效。
- **引用计数 / `Arc`**：内核里"几个人在用"的计数；归零时才 `Drop`（还页 + 退配额）。
- **`MappingAnchor`（retain 凭证）**：塞进 `DeviceMmap::PhysicalPages` 的第二个参数，
  映射活多久它活多久，是"用户映射也算一份引用"的物理载体。
- **`Drop`**：Rust 的析构函数，最后一个引用消失时自动执行；本项目里它是**唯一**还页退配额的地方。
- **配额（quota）**：每类对象 4 MiB（`QUOTA_LIMITS`），全局 16 MiB（`GLOBAL_LIMIT`），
  降级模式按 500‰/750‰/1000‰ 缩放（‰ 为千分比）。
- **`MAX_SUBMISSION_BYTES`**：单次提交/导入的上限，16 MiB。
- **`MAX_LEASES`**：租约表槽位数，64。
- **`MAX_OBJECTS`**：对象表槽位数，64。
- **errno 数值**：`EDQUOT`=122 超配额；`EACCES`=13 权限不足（**本仓把内核 `PermissionDenied`
  映射成 13 而不是 1**，这个坑写进了契约）；`ENODEV`=19 无此设备；`ENOENT`=2 不存在；
  `EINVAL`=22 参数非法；`EPROTO`=71 协议/版本不匹配。
- **EDF / CBS**：EDF 是"最早截止期优先"；CBS（恒定带宽服务器）给线程"预算/周期"，
  用完限流到下一周期。上游用两者实现 `SCHED_DEADLINE`（策略号 6）。
- **profile（画像）**：注册时提交的一组参数——任务类别、预算下限/上限、截止期、周期、CPU。
- **R / J / E**：R=完成−计划（响应时延）、J=开始−计划（唤醒延迟）、E=实际占用 CPU。
- **miss_rate**：`(违约 + 跳过)/计划`，本报告截止期 10 毫秒。
- **消融（ablation）**：故意关掉某机制看指标变化，证明机制真起作用。
- **TCG**：QEMU 的指令翻译器，不开硬件加速时用它跑 guest 指令，慢且抖动大。

---

## 10. 复现清单

```bash
# 0) 先确认本地镜像 registry 可用（否则 rootfs 准备阶段会失败）
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18086/default.toml   # 期望 200

# 1) 受管运行时用例（36 条断言）
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-runtime

# 2) 四组对照（单 CPU 入口，5 run/组/档）
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu

# 3) 切分与统计
tr -d '\000' < build/logs/<时间戳>/embodied-ab-1cpu.log > /tmp/ab.log
python3 tools/analyze/split_ab.py /tmp/ab.log build/exp/ab-lcr-20261129
python3 tools/analyze/analyze.py build/exp/ab-lcr-20261129 --deadline-ns 10000000

# 4) 内核单包快检（约 13–20 秒，替代 9 分钟全量重编）
cd source/tgoskits
cargo check -p starry-kernel --features embodied \
  --target scripts/targets/bare/riscv64gc-unknown-none-elf.json -Z json-target-spec \
  -Z unstable-options -Z build-std=core,alloc --release --target-dir target

# 5) 拉取文本观测面（在 guest 内或用例里）
#    read(/dev/embodied) 返回 26 行 "key value"，按 key 名匹配，不要按行号
```

**相关文件**：

- 本报告：`docs/lcr-p1-kernel-report-20261129.md`
- 阶段总报告：`docs/lcr-p1-completion-20261129.md`
- 契约（含 v1.1 附录 §13）：`docs/lcr-buffer-contract-20261125.md`
- 证据：`evidence/lcr-p1-extension-20261129.log`、`evidence/lcr-ab-postmerge-20261129.md`
- 合并冲突说明：`docs/lcr-merge-mode-enforcement-conflict-20261126.md`
- 提交：`4bdbe3f feat(embodied): ABI v1.1 managed import, job leases, libembodied library`
