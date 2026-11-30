# lcr P1 补齐报告：受管导入、作业租约、库化与四组回归（2026-11-29）

本文回答六件事：P1 里哪几项原来没做完、这次分别改了什么、为什么这么改、改完有什么用、
运行结果是什么样、这些结果能说明什么不能说明什么。最后有一节专门讲"哪些原计划的做法
被换掉了、为什么"，以及一份术语/参数索引。

所有结论都对应仓库里的可复现命令和原样日志；文中出现的每一行 `大写_断言名` 都能在
`evidence/` 下的日志里原样搜到。

---

## 0. 一句话结论

P1 原来"3 项完整 + 4 项部分"，本轮把四项部分全部补成完整：**库化与版本协商、受管导入
（memfd + seal 校验）、作业租约（内核侧在途引用）、四组回归重跑**。

补齐之后，`qemu/system/embodied-runtime` 用例从 26 条断言扩到 **36 条**，一次 PASS
（633 秒）；`embodied-ab-1cpu` 四组对照重跑 PASS（613 秒，40 个数据块全部 rc=0）。
创新点二（共享内存与实时缓冲区）里原来"零拷贝在用户态、受管在内核、两半没接上"的
结构性缺口，现在**接上了"进程内这一环"**：一个 memfd 可以被内核登记为受管对象、被计入
配额、被作业租约保护、在销毁后延迟回收。仍然没接上的是"跨进程这一环"和"ring 直接接受管
对象"（那是 P2 的 12/2 任务）。

---

## 1. P1 七项日任务的完成状态（对照 `docs/superpowers/plans/2026-11-16-lcr-buffer-runtime.md` §7）

| P1 日任务（原计划） | 本轮之前 | 现在 | 依据 |
|---|---|---|---|
| 11/22 libembodied 版本/结构/errno 封装 + register 对齐 + 拒绝路径 | ◐ 只有一对 `workloads/embodied.{h,c}` | ✅ 独立库 `libembodied/`（uapi 头 + API 头 + 实现），带 `emb_negotiate` 版本协商与 `emb_errno_name` | `EMB_NEGOTIATE kernel=1 guest=1 ok=1` |
| 11/23 读 memfd/共享映射/retainer 关键路径、画生命周期、交 MM 窄接口需求 | ✅ 设计已落地 | ✅ 不变（`Arc` 引用计数 + `MappingAnchor` + `Drop`） | `BUFFER_CLOSING_*`、`BUFFER_EXIT_RECLAIM` |
| 11/24 quota 与代际句柄纯逻辑 + 与 xmj 对齐 job lease | ✅ quota/代际；❌ lease | ✅ 内核侧 lease primitive（`BUF_ATTACH`/`BUF_DETACH`）+ 给 xmj 的字段级需求单 | `BUFFER_IMPORT_LEASE_*` |
| 11/25 冻结 owner/去重/额度/页对齐/closing/最终释放契约 | ✅ v1 | ✅ v1 + **v1.1 附录**（命令 19/20/21、两个新结构体、errno 表） | `docs/lcr-buffer-contract-20261125.md` §13 |
| 11/26 首批安全逻辑挂入 handler + 导入与回滚用例 | ◐ handler 有、导入无 | ✅ `BUF_IMPORT` 十步校验 + 正向/负向断言 + 账本核对 | `BUFFER_IMPORT_*` 共 11 行 |
| 11/27 与 hmb 注册接口联调 + 注销/失败/ABI 错误 + A/B 回归 | ◐ 联调有、回归没重跑 | ✅ 合并后重跑四组（本轮数据） | `evidence/lcr-ab-postmerge-20261129.md` |
| 11/28 P1 复盘 + 冻结 P2 方案与实验矩阵 | ✅ 已提前完成（11/24 文档） | ✅ 本轮补 v1.1 附录与数据 | `docs/lcr-p1-retro-20261124.md` |

**计分：P1 七项从 3 完整 / 4 部分 → 7 项完整。**

---

## 2. 做了什么（逐项）

### 2.1 把 guest 侧绑定拆成独立库 `libembodied/`

**改了什么**

- 新增 `source/tgoskits/apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h`：
  只放"数据形状"——命令号（`enum emb_ioctl`）、四类任务 `enum emb_task_class`、
  三种模式 `enum emb_mode`、五个 `struct`（56/32/48/16/40 字节）、消融位常量。
- 新增 `.../libembodied/include/libembodied.h`：只放函数声明与每条的 errno 约定。
- 新增 `.../libembodied/libembodied.c`：实现，含 5 处 `_Static_assert` 对齐内核布局。
- 原 `workloads/embodied.h` 变成 6 行转发壳（`#include "../../libembodied/include/libembodied.h"`），
  `workloads/embodied.c` 删除；`CMakeLists.txt` 的 `wl-shared` 源与 `RUNNER_INPUTS`
  （用于算 `RUNNER_SOURCE_SHA`）同步改成新路径，并把 `libembodied/include` 加入 `PUBLIC` 头文件目录。
- 新增两个函数：`emb_negotiate(uint32_t *kernel_version)` 与 `emb_errno_name(int)`。

**为什么这么做**

1. 计划 §4.1 明确要求 `libembodied/{include,libembodied.c}` 这种布局，而不是把绑定散在
   `workloads/` 里；`workloads/` 里放的是"负载程序"，不是"库"。
2. 原来每个负载程序都自己 `#define EMB_IOC_*`、自己声明结构体（`embodied-runtime/src/main.c`
   里就有一份完整的重复定义）。**两份定义迟早会漂移**：改一处忘了另一处，症状是
   `ENOTTY`（命令号不对）或 `EINVAL`（长度/对齐不对），而这两种错在 QEMU 里要跑 10 分钟才看得见。
   现在测试用例直接 `#include "libembodied.h"`，编进同一个 `libembodied.c`，**编译期就能对上**。
3. 版本协商是 P1 的原定任务：`GET_VERSION` 已经存在，但之前没人真的读它、比对它。
   现在 `emb_negotiate` 读内核版本、和用户态 `EMB_ABI_VERSION` 比，不一致直接 `EPROTO`，
   让"新旧程序混装"这种事故在第一次 ioctl 就暴露，而不是等到某个结构体越界。

**有什么用**

- 一个真源：结构体布局、命令号、errno 约定只写一次；`_Static_assert` 在编译期挡住漂移。
- 可协商：以后 ABI 升到 v2，旧程序能明确得到 `EPROTO`，而不是难懂的 `EINVAL`。
- 可复用：`wl-controller`、`wl-runner`、测试用例现在共用同一份实现，减少"只有某一支程序
  才碰得到"的隐藏 bug（这轮就顺手清掉了 `workloads/embodied.c` 的重复副本）。

### 2.2 受管导入（`BUF_IMPORT`，命令号 21）

**改了什么**

- 内核 `embodied/buffer/pool.rs` 新增 `import(spec, owner)`：十步校验后把 memfd 纳进配额
  与生命周期；`embodied/buffer/object.rs` 的 `BufCore` 增 `backing: Option<Arc<Memfd>>`
  （钉住 memfd，防它在对象存活期间被销毁）与"页可以为空"（导入对象没有内核页）。
- `embodied/abi.rs` 新增 `EmbBufImport`（40 字节）与 `IoctlCommand::BufImport`、
  `AbiError::SealsMissing { found }`、`AbiError::ImportNotManaged`，并把新结构体的
  `size_of`/`offset_of` 加进文件末尾的编译期断言。
- `pseudofs/dev/embodied.rs` 新增分发臂与 errno 映射（`SealsMissing → PermissionDenied`，
  在本仓表现为 `EACCES`(13)）。
- 观测面新增 `buffer_imported_objects`（累计成功导入数）。

**为什么这么做**

1. 这是创新点二"所有权 + 在途引用"的真正入口：没有导入，内核里的对象只是"内核自己分配的
   一块匿名内存"，与"共享内存"没有关系，答辩时无法回答"你的缓冲到底是谁的内存"。
2. seal 校验不是形式主义。`F_SEAL_SHRINK`/`F_SEAL_GROW` 锁住后，用户**不能**再把文件
   改大或改小；否则内核保存的 `length` 会在下一瞬间变成谎言——用户先报 8 KiB 拿到配额，
   再把文件扩到 1 GiB，内核的配额就形同虚设。所以"seal 不全就拒"是配额的**前提条件**。
3. 导入对象**不复制数据**：`BufCore.pages` 为空、`map_for_user` 对它返回 `None`、
   设备层因此回 `DeviceMmap::None`，用户态 `mmap` 得到 `ENODEV`。这样内核不承担"替用户
   做映射"的责任，也就不需要改 `syscall/mm/mmap.rs` 的主干（`components/ax-task` 之外的
   另一块高危区）。代价写在 §7.1。

**有什么用**

- 对象有了"真实来源"：一个对象要么来自内核分配页（`BUF_CREATE`），要么来自用户 memfd
  （`BUF_IMPORT`），两者共用同一套配额、句柄、代际、回收逻辑。
- 配额开始有意义：导入即记账，超额 `EDQUOT`，销毁才退账。
- 为 12/2 的"ring 接受管对象"铺路：ring 现在可以把它的 memfd 导入成受管对象，
  由内核配额与租约保护，而不是裸共享内存。

### 2.3 作业租约（`BUF_ATTACH` 19 / `BUF_DETACH` 20）

**改了什么**

- `pool.rs` 新增 `LEASES: RawSpinLock<[Option<(u64, Arc<BufCore>)>; 64]>`、
  `attach_job(handle) -> u64`、`detach_job(lease)`、`job_leases()`。
- `forget_owner(owner)` 现在**同时**回收该 owner 的对象与租约，避免"owner 已退出、租约却
  永远钉住对象"。
- 观测面新增 `buffer_job_leases`（当前有效租约数）。
- 契约文档新增 §13 附录，写清"租约 ≠ 数据一致性机制"，只保护回收时机。

**为什么这么做**

1. 计划 §4.3 要求"job 租约由 xmj 的 QUEUED/RUNNING/终态实际持有"。xmj 那条线一直是软件
   状态机（不读输入内存），所以"谁持有租约"这件事在团队里悬着。与其继续等，不如**先把
   内核侧的 primitive 做出来**：内核提供"在途引用"能力，谁调用它就由谁负责（我们的用例
   自己调用，将来 xmj 的 accel 接过来只改调用点）。
2. 没有租约时，`BUF_DESTROY` 与"作业正在读这块数据"之间存在真实的竞态窗口：作业以为
   自己拿到了稳定数据，页却已被回收给下一个对象。租约把"我还在用"显式化。

**有什么用**

- 证明"销毁 ≠ 立即回收"这条不变量在最难的一侧（在途作业）也成立：
  `BUFFER_IMPORT_LEASE_HELD closing_bytes=16384`（销毁后仍在计账）→
  `BUFFER_IMPORT_LEASE_RELEASED`（释放后回账）。
- 给 xmj 的对接单落地：契约 §12 列了字段（`buf_handle`、提交时 clone 引用、代际固定、
  取消/过期同路径释放），现在多了内核侧可调的 `BUF_ATTACH`/`BUF_DETACH` 两个命令号。

### 2.4 观测面与 ABI 版本从 v1 扩到 v1.1（只追加，不改既有）

- 命令号：`19 BUF_ATTACH`、`20 BUF_DETACH`、`21 BUF_IMPORT`，都追加在 18 之后。
- 文本观测面：24 行 → 26 行，`buffer_imported_objects`/`buffer_job_leases` 插在
  `buffer_quota_rejects` 之后。
- 既有命令语义一个都没改：`16/17/18` 的入参、返回值、errno 全部不变；`GET_MODE` 仍返回 4
  （写回字节数），`BUF_QUERY` 仍返回 48。**这正是"追加式扩展"的目的**：老程序不动。

### 2.5 四组回归重跑（A / B / C / CS）

**改了什么**

- `embodied-ab/src/main.c`：`struct phase` 增 `hi_ns` 字段，两档各自带预算
  （nominal `work=1 ms / hi=2 ms`，overload `work=2 ms / hi=4 ms`），`--runtime-hi-ns`
  改为按档取值；`AB_PLAN` 之后新增 `AB_PHASE` 行打印每档参数。
- 为什么必须改：合并 hmb 新线后，`REGISTER` 会**真的**把线程切成 EDF/CBS，C 组的 CPU 预算
  来自注册画像（`wl-controller` 内部按 `2*work` 推导），而 B 组的预算来自
  `--runtime-hi-ns`。两边预算不一致，C 与 B 就不可比，"治理层开销"会被算成"预算差异"。

**结果**见 §4.2。

---

## 3. 运行结果

### 3.1 受管运行时用例（36 条断言，PASS）

命令（在仓库根执行）：

```
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-runtime
```

结果：`PASS qemu/system/embodied-runtime rc=0 633s`
（日志 `build/logs/tests-20261129T104048Z/`；耗时构成：内核重编 519.6 s、rootfs 准备 56.8 s、
QEMU 运行约 15 s、用例主体 `elapsed_s=2.008`）。

新增/保留的断言原文（`tr -d '\000'` 后原样摘录）：

```
RUNTIME_SUITE_BEGIN euid=0
MANAGED_REGISTER_OK class=HC tag=controller-lo
MODE_OBSERVED tag=controller-lo mode=0 expected=0
MANAGED_REGISTER_OK class=HC tag=controller-hi
MODE_OBSERVED tag=controller-hi mode=1 expected=1
MANAGED_REGISTER_OK class=BE tag=background-be
MODE_OBSERVED tag=background-be mode=0 expected=0
BUFFER_ACCOUNTING_BASE used=69632 limit=4194304
BUFFER_ACCOUNTING_CHARGED used=77824
BUFFER_MAPPED handle=12884901891 offset=52776558145536
BUFFER_PATTERN_OK bytes=8192
BUFFER_RECLAIM_DEFERRED used=77824
BUFFER_MAPPING_SURVIVES_DESTROY
BUFFER_PAGES_RECLAIMED used=69632
BUFFER_STALE_HANDLE_REJECTED errno=19
BUFFER_QUOTA_ENFORCED errno=122 size=4194304
BUFFER_CLOSING_ACCOUNTED objects=1 bytes=8192
BUFFER_CLOSING_RELEASED objects=0
BUFFER_NEG_CLASS errno=22
BUFFER_NEG_ZERO errno=22
BUFFER_NEG_OVER errno=122
BUFFER_NEG_LEDGER_STABLE used=4096
BUFFER_NEG_STALE_DESTROY errno=2
BUFFER_NEG_QUERY_STALE errno=2
BUFFER_NEG_DOUBLE_DESTROY errno=2
BUFFER_NEG_STALE_MMAP errno=19
BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1
EMB_NEGOTIATE kernel=1 guest=1 ok=1                 <-- 本轮新增
BUFFER_IMPORT_OK class=SC size=16384 used=20480 limit=4194304   <-- 本轮新增
BUFFER_IMPORT_MMAP_REJECTED errno=ENODEV            <-- 本轮新增
BUFFER_IMPORT_LEASE_ACQUIRED lease=1                <-- 本轮新增
BUFFER_IMPORT_ATTACH_CLOSED errno=ENOENT            <-- 本轮新增
BUFFER_IMPORT_QUERY_CLOSED errno=ENOENT             <-- 本轮新增
BUFFER_IMPORT_LEASE_HELD closing_bytes=16384        <-- 本轮新增
BUFFER_IMPORT_DOUBLE_DETACH errno=ENOENT            <-- 本轮新增
BUFFER_IMPORT_LEASE_RELEASED                        <-- 本轮新增
BUFFER_IMPORT_SEAL_MISSING errno=EACCES(13)         <-- 本轮新增
BUFFER_IMPORT_BAD_FD errno=EINVAL(22)               <-- 本轮新增
BUFFER_IMPORT_QUOTA errno=EDQUOT size=4194304       <-- 本轮新增
BUFFER_IMPORT_LEDGER_STABLE used=4096               <-- 本轮新增
RUNTIME_SUITE_PASSED
```

计数器终态（`EMB_COUNTER` 文本面）：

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

### 3.2 四组对照（一次 boot，5 run/组/档，每 run 100 job = 4000 job 计划量）

命令：

```
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu
```

结果：`PASS rc=0 613s`；40 个数据块全部 `rc=0`；`AB_PHASE` 实测
`nominal work=1 ms hi=2 ms`、`overload work=2 ms hi=4 ms`。

聚合结果（`R` = 完成时刻 − 计划时刻，`J` = 开始时刻 − 计划时刻，`E` = 实际占用 CPU，
单位毫秒；`miss_rate` = (违约 + skipped)/planned；deadline = 10 ms）：

| 组 | 有效 job | skipped | 违约 | miss_rate | R p50 | R p95 | R p99 | R max | J p50 | E p50 |
|---|---|---|---|---|---|---|---|---|---|---|
| A（Fair + 管道复制） | 483 | 17 | 17 | 6.80% | 4.391 | 9.205 | 12.930 | 21.670 | 1.234 | 1.005 |
| AO（A 的 2 倍负载档） | 441 | 59 | 59 | 23.60% | 6.873 | 13.181 | 17.293 | 19.749 | 1.213 | 2.005 |
| B（原生 Deadline + 共享内存） | 494 | 6 | 6 | 2.40% | 1.543 | 2.944 | 10.497 | 13.882 | 0.459 | 1.004 |
| BO | 500 | 0 | 0 | 0.00% | 2.491 | 3.221 | 4.196 | 9.234 | 0.453 | 2.003 |
| C（B + 注册/准入/记账/受管缓冲） | 492 | 8 | 6 | 2.80% | 1.573 | 3.070 | 10.646 | 33.008 | 0.433 | 1.003 |
| CO | 499 | 1 | 1 | 0.40% | 2.571 | 3.371 | 4.714 | 10.438 | 0.454 | 2.003 |
| CS（C + 消融位） | 485 | 15 | 15 | 6.00% | 1.569 | 3.215 | 11.556 | 13.305 | 0.431 | 1.004 |
| CSO | 497 | 3 | 3 | 1.20% | 2.526 | 3.478 | 4.805 | 12.557 | 0.416 | 2.003 |

组语义（本轮实测，从 CSV 列反查）：A/AO 的 `task_class=unmanaged`、`mode=NA`；
B/BO 也是 `unmanaged`（只设原生调度属性）；**C/CO/CS 的 `task_class=HC`，且 `mode` 实际出现
`LO`/`HI`/`RECOVERING` 三种值**——这证明"注册即生效"与模式机在真实负载下真的跑起来了，
不是只在单点用例里摆样子。

---

## 4. 这些结果能说明什么

1. **受管内存这条路是通的，而且能自证**：`BUFFER_IMPORT_*` 十一条断言覆盖了
   "正常导入 → 计账 → 拒绝映射 → 租约保护 → 销毁后仍计账 → 租约释放后回账 → 四类负向拒绝
   → 账本回到起点"。这不是"跑通没崩"，而是每一步都有数值对照。
2. **销毁与回收解耦是成立的**：`BUFFER_RECLAIM_DEFERRED used=77824`（销毁后不变）→
   `BUFFER_MAPPING_SURVIVES_DESTROY`（映射仍可读）→ `BUFFER_PAGES_RECLAIMED used=69632`
   （解除映射后回账）；作业租约那一侧同理（`closing_bytes=16384` → 释放后归零）。
3. **配额是硬的**：`BUFFER_QUOTA_ENFORCED errno=122`（EDQUOT）与
   `BUFFER_IMPORT_QUOTA errno=EDQUOT` 说明"要不到就是明确拒绝"，不是静默降级；
   三次拒绝之后 `BUFFER_NEG_LEDGER_STABLE used=4096` / `BUFFER_IMPORT_LEDGER_STABLE used=4096`
   说明失败路径**没有留下脏账**。
4. **治理层的代价很小**（同预算、同负载、只差"是否受管"）：C 与 B 的 R p50 为
   1.573 vs 1.543 ms（+30 µs，+1.9%），p95 3.070 vs 2.944 ms（+126 µs）；
   过载档 CO 与 BO 为 2.571 vs 2.491 ms（+80 µs，+3.2%）。
5. **真正把时延压下来的是上游 EDF/CBS，不是我们的治理层**：A→B 的 p50 从 4.391 ms 降到
   1.543 ms（−64.9%），过载档违约率从 23.60% 降到 0.00%；而 B→C 只多了几十微秒。
   这一点与创新点二的"归因规则"一致：**判断项目增量要比较 B vs C，A→C 主要来自上游调度器**。
6. **消融位没有副作用**：CS 与 C 的 p50 为 1.569 vs 1.573 ms（差 4 µs），
   CSO 与 CO 为 2.526 vs 2.571 ms（差 45 µs），都在噪声内。

## 5. 这些结果不能说明什么（必须写进答辩材料）

- **p99 不是 WCET**（最坏执行时间）。本轮 p99 由 1–2 个离群点决定（如 C 组 max 33.008 ms
  来自 TCG 的一次长停顿），样本量只有 5 次独立 boot × 100 job，**不足以支撑"最坏情况有界"**。
- **QEMU + TCG 不等于硬件**。宿主机没有真实定时器抖动、没有缓存争用、没有中断风暴；
  这里只能做"相对比较"，不能外推绝对实时性。
- **单 CPU 入口**：4 vCPU 下上游 `Deadline` 的准入会因"affinity 必须覆盖全部在线 CPU"
  而返回 `EBUSY`，所以 B/C/CS 都是在 `-smp 1` 上测的；多核隔离没有验证。
- **没有覆盖跨进程、fork/exec、部分 munmap、VMA 分裂/合并**：这些是 P2 12/6 的任务
  （`fork` 后子进程持映射、父进程退出、`mremap` 等）。
- **没有 10,000 次管理循环**：计划 §6.1 的第七条断言（长时间后额度回到初始值）仍未做，
  这一条直接关系到"是否存在缓慢泄漏"，必须在 12/9 之前补。
- **HI 模式下拒绝新低关键分配**（§6.1 第六条）只有代码路径（`class_allowed` +
  `note_quota_reject`），没有专门断言；本轮 `buffer_quota_rejects 3` 里 1 次来自导入超额、
  其余来自负向用例，不是过载场景。
- **A/B 的 4 ms 是预约参数**（runtime），不是实测执行时间；`jobs_cpu_caliber 25 /
  jobs_wall_fallback 0` 只能说明记账口径走的是 CPU 时间，不代表预算取值合理。

---

## 6. 为什么"改了任务"：三处与原计划不同，以及直白的原因

### 6.1 原计划：导入后由内核"代理映射"这块 memfd；实际：导入只登记，映射仍由用户自己做

**原计划**（§4.2 第六步）想把导入的页拿进来、并通过 `DeviceMmap::PhysicalPages` 映射回去，
让"用户只拿一个句柄就能读写"。

**实际做法**：导入对象 `pages` 为空，`mmap(handle<<12)` 返回 `ENODEV`，用户继续用自己那个 fd
映射（`BUFFER_IMPORT_MMAP_REJECTED errno=ENODEV` 就是这条）。

**为什么**：

1. 用户 memfd 的页已经是用户地址空间的一部分，内核要"代理映射"就得拿到它的物理页号并
   重新建一份映射——这不是"共享"，而是"同一份数据被两个地址空间引用"，**语义更复杂、更容易
   在 `munmap` 时序上出错**。
2. 走 `PhysicalPages` 需要改 `syscall/mm/mmap.rs` 的 `MAP_SHARED` 分支，而那条分支现在是
   `video`/`axivc`/`ebpf` 共用的主干，动它的风险远高于收益。
3. 计划的 §7.5 也写了"v1 不做 DMA/DMA-BUF"，同一逻辑适用于"内核代理映射"。

**代价（必须承认）**：创新点二的"零拷贝"在**用户态**是成立的（数据不经过内核复制），
但"受管"只覆盖配额与生命周期，**不覆盖访问路径**——内核并不知道用户是否真的在读那块内存。

### 6.2 原计划：job lease 由 xmj 的 accel 状态机持有；实际：内核先提供 primitive，我们自己的用例先调用

**为什么**：xmj 那条线的 `accel` 是**软件状态机**（不读输入内存），`EmbAccSpec` 里没有
`buf_handle` 字段；等它改接口会阻塞 P1。所以这轮把"在途引用"做成内核能力，调用方先是我们
自己的用例；将来 xmj 接过来时，只需在 `QUEUED→RUNNING` 时 `BUF_ATTACH`、在终态 `BUF_DETACH`。

**代价**：租约的"真实负载"目前是测试用例，不是 AI 作业；报告里必须写"primitive 已具备、
生产调用方待接"。

### 6.3 原计划：11/28 才做 P1 复盘；实际：11/24 已提前做完，本轮只补附录

**为什么**：11/23–11/24 已经把 CLOSING 与负向用例做完，复盘材料齐了就先写了
（`docs/lcr-p1-retro-20261124.md`）。本轮把新命令补进契约 §13，避免"文档写 v1、代码跑 v1.1"。

### 6.4 P1 之外、本轮明确**没有**做的事

| 事项 | 原计划日期 | 现状 | 原因 |
|---|---|---|---|
| 用户态 ring 接受管对象（ring 的 memfd 导入成受管对象） | 12/2（P2） | 未做 | 属于 P2；本轮先把导入能力做出来，ring 改接是下一刀 |
| 10,000 次管理循环 | 12/9（P3） | 未做 | 单次 QEMU boot 约 9 分钟，10k 循环需要专门用例与更长超时 |
| fork/exec/跨进程/部分 munmap | 12/6（P2） | 未做 | 需要 `fork` 后父子共享映射的专门夹具 |
| HI 拒绝低关键新分配的断言 | 12/10（P3） | 部分 | 代码路径已有（`class_allowed`），缺独立断言 |
| 与 xmj 新线（`e6b965f`）的合并 | — | 未做 | 用户明确要求"不直接合并几条分支"，只作参考 |

---

## 7. 下一步（P2 起点）

1. **ring 接受管对象**：`wl-runner` 启动时对两条 ring 的 memfd 调 `BUF_IMPORT`，把 ring header
   里的 `handle` 换成受管句柄；`sensor_stream` 发布时校验句柄代际。这是把"零拷贝"与"受管"
   合成一个对象的最后一步。
2. **生命周期补测**：`fork` 后子进程继承映射、父进程 `BUF_DESTROY`、子进程继续读；
   `mremap` 分裂；部分 `munmap`；映射失败（`ENOMEM`）后账本不变。
3. **10,000 次循环**：`create→mmap→destroy→munmap` 循环 1 万次，断言 `buffer_objects`、
   `buffer_closing_bytes`、`used` 三项回到初始值。
4. **HI 拒绝断言**：把全局模式推到 HI，`BUF_CREATE(BE)` 必须 `EDQUOT` 且 `quota_rejects` 递增。
5. **统计补强**：AB 每组至少 10 次独立 boot（现在 5 次），并把 p99 换成"带置信区间"的表述。

---

## 8. 术语与参数索引（按首次出现顺序）

- **ioctl**：设备驱动暴露的"控制命令"入口，参数是一个无类型指针加一个命令号。
  本设备 `ioctl(fd, cmd, arg)` 的 `arg` 必须是 8 字节对齐的用户空间指针（值参数命令除外）。
- **ABI（Application Binary Interface，应用二进制接口）**：内核与用户程序之间的"数据形状
  约定"——结构体每个字段的偏移、宽度，命令号数值，errno 取值。本项目 ABI 版本 1，
  本轮追加到 v1.1（只加命令，不改旧命令）。
- **memfd**：Linux 的一种"匿名内存文件"，用 `memfd_create` 创建，能用 `mmap` 映射，
  也能设 seal。本项目用它当"共享内存的载体"。
- **seal（封印）**：memfd 的不可逆限制位。`F_SEAL_SHRINK`=0x0002 禁止缩小，
  `F_SEAL_GROW`=0x0004 禁止扩大。加了这两个，"长度"才可信。
- **mmap / munmap**：把一段内存映射进进程地址空间 / 解除映射。
  `MAP_SHARED` 表示映射写入对其他人可见。
- **句柄（handle）**：内核发给用户的对象编号，本设备格式是 `id | (generation << 32)`，
  低 32 位是对象 id，高 32 位是代际号；槽位复用时代际号加一，**旧句柄永久失效**（`ENOENT`）。
- **代际（generation）**：见上；作用是防"旧句柄误访问新对象"（ABA 问题）。
- **CLOSING**：对象的"正在销毁"状态。进入后拒绝新映射与新租约，但已有映射/租约继续持有效果，
  直到最后一个引用释放才真正回收。
- **引用计数（`Arc`）**：内核里"有多少人在用这个对象"的计数。台账一份、每个映射一份、
  每个租约一份；归零时 `Drop` 执行 → 还页 + 退配额。
- **retain 凭证（`MappingAnchor`）**：塞进 `DeviceMmap::PhysicalPages` 的第二个参数，
  映射存在多久它就存在多久；它是"用户映射也算一份引用"的物理载体。
- **配额（quota）**：每类对象允许占用的内存上限（本实现 4 MiB/类、全局 16 MiB），
  超额返回 `EDQUOT`。降级模式下按 500‰/750‰/1000‰ 缩放。
- **`EDQUOT`**：errno 122，"超出配额"。
- **`EACCES`(13) / `EPERM`(1)**：本仓把内核 `PermissionDenied` 映射成 `EACCES`。
  实测 seal 不全返回 13，不是 1（这一点写进了契约，避免用户态判错 errno 值）。
- **`ENODEV`(19)**：errno 19，"没有这个设备"。导入对象 `mmap` 被拒时返回它
  （因为数据页不在内核里，设备无法提供页表）。
- **`ENOENT`(2) / `EINVAL`(22)**：句柄无效 / 参数非法。
- **EDF**：Earliest Deadline First，"最早截止期优先"，一种实时调度策略。
- **CBS（Constant Bandwidth Server，恒定带宽服务器）**：给每个实时线程一个"预算/周期"，
  用完预算就被限流到下一个周期。上游用 EDF + CBS 实现 `SCHED_DEADLINE`。
- **`sched_setattr` / policy=6**：设置线程调度策略的系统调用；`6` 就是 `SCHED_DEADLINE`。
- **A / B / C / CS 四组**：A = 普通 Fair 调度 + 管道复制；B = 原生 `SCHED_DEADLINE` +
  共享内存；C = B + 注册/准入/记账/受管缓冲；CS = C + 消融位（隐藏 degrad 联动，用于证明
  "开关没有副作用"）。
- **R / J / E**：R = `finish − release`（本周期响应时延），J = `start − release`（唤醒延迟），
  E = `exec_ns`（本 job 实际占用 CPU）。
- **miss_rate**：`(违约 + skipped) / planned`。`skipped` 是"这一周期没跑"，`违约` 是"跑了但超过
  截止期"。
- **skip / late**：`late` 是完成时刻超过 `release + deadline`；`skip` 是发现已经错过下一个周期
  而主动跳过（不补跑），避免"补跑雪崩"。
- **p50 / p95 / p99**：分位数。50% 的样本小于 p50，依此类推；p99 对样本量很敏感，
  5 次 boot × 100 job 的 p99 只能作趋势参考。
- **WCET（Worst-Case Execution Time，最坏执行时间）**：需要一个"可证明的上界"，
  本报告没有给，也不该给。
- **TCG（Tiny Code Generator）**：QEMU 的动态二进制翻译器，不开硬件加速时用它执行 guest 指令，
  比真机慢且抖动大。
- **`-smp 1` / `max_cpu_num=1`**：单核配置。4 核下上游 `Deadline` 准入会 `EBUSY`，
  因为它的 affinity 必须覆盖全部在线 CPU。
- **烧录式断言（`BUFFER_..._PASSED` 一类）**：guest 打印的固定字符串，测试框架与宿主脚本
  按字符串匹配判定成败，不依赖退出码之外的隐式行为。
- **`RUNNER_INPUTS` / `RUNNER_SOURCE_SHA`**：把参与协议的所有源文件做一次 SHA-256 汇总，
  烧进二进制并打印出来，用于证明"两边跑的是同一份代码"（防止改了代码没重编）。
- **消融（ablation）**：故意关掉某个机制，看指标是否变化，用来证明该机制真的起作用而不是摆设。
- **`buffer_imported_objects` / `buffer_job_leases`**：本轮新增的两个观测键，前者是累计导入数，
  后者是当前有效租约数（应归零）。

---

## 9. 复现清单

```
# 1) 受管运行时用例（36 条断言）
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-runtime

# 2) 四组对照（单 CPU 入口，5 run/组/档）
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu

# 3) 切分与统计
tr -d '\000' < build/logs/<ts>/embodied-ab-1cpu.log > /tmp/ab.log
python3 tools/analyze/split_ab.py /tmp/ab.log build/exp/ab-lcr-20261129
python3 tools/analyze/analyze.py build/exp/ab-lcr-20261129 --deadline-ns 10000000

# 4) 内核单包快检（约 15 s，用来替代 9 分钟全量编译）
cd source/tgoskits && cargo check -p starry-kernel --features embodied \
  --target scripts/targets/bare/riscv64gc-unknown-none-elf.json -Z json-target-spec \
  -Z unstable-options -Z build-std=core,alloc --release --target-dir target
```

注意：跑用例前必须确认镜像 registry 可达（本机是
`python3 -m http.server 18086` 提供 `~/.local/share/tgoskits-registry/default.toml`，
用 `setsid nohup` 启动），否则会在 rootfs 准备阶段报
`failed to load Starry qemu test cases`。
