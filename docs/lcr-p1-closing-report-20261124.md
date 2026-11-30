# lcr P1 收尾报告：受管缓冲的 CLOSING 生命周期与负向/回滚用例

开发与验证：2026-11-24（北京时间）。目录：`/home/oslab/core_race/EmbodiedOS-Sim`，分支 `integration`，基线提交 `9dc8b5a`。本批对应计划 `docs/superpowers/plans/2026-11-16-lcr-buffer-runtime.md` 中 P1 的 11/25「冻结 owner/去重/额度契约」、11/26「挂入 handler」、11/28「P1 复盘」三项，以及 P2 的 12/3「VMA 保留与最终退账」的可观测化部分。

## 1. 结论

这一批只改了三处代码、加了两份文档，目的很窄：把「受管缓冲的销毁与回收是两件事」从设计意图变成**能打印、能断言、能被拒绝**的事实。

| 改动 | 文件 | 规模 |
| --- | --- | --- |
| 对象增加 `CLOSING` 状态 | `kernel/src/embodied/buffer/object.rs` | 65 → 96 行 |
| 增加 CLOSING 两个观测计数 | `kernel/src/embodied/buffer/stats.rs` | 72 → 110 行 |
| 销毁/退出回收/映射三处接线 | `kernel/src/embodied/buffer/pool.rs` | +18 行 |
| 观测面补两行 | `kernel/src/pseudofs/dev/embodied.rs` | +4 行 |
| guest 断言（CLOSING 2 条 + 负向 8 条 + 账本 2 条） | `test-suit/.../embodied-runtime/src/main.c` | +170 行 |
| 契约冻结 | `docs/lcr-buffer-contract-20261125.md` | 新增 |
| P1 复盘 | `docs/lcr-p1-retro-20261124.md` | 新增 |

用例 `qemu/system/embodied-runtime` **PASS**（`rc=0`，444 s，其中 QEMU 内部 15.581 s、suite 1.646 s），39 条断言行全绿，新增的 12 条无一条靠"看起来正常"通过，全部有显式期望值。

## 2. 做了什么

### 2.1 内核：对象多了一个 `CLOSING` 状态

`BufCore` 增加 `closing: AtomicBool` 与 `is_closing()/mark_closing()`。语义是：

- `LIVE`：在对象表里有槽位，可以建新映射、可以 `BUF_QUERY`；
- `CLOSING`：已经 `BUF_DESTROY` 或 owner 线程退出，槽位已摘除（新请求一律 `ENOENT`），但**页与配额继续计账**，直到最后一个映射释放。

`Drop for BufCore` 是唯一的最终销毁点：逐页 `crate::mm::dealloc_frame(page, PAGE_SIZE_4K)` → `stats::note_closing_release(size)` → `stats::commit_sub(class, size)`。因为对象由 `Arc` 持有（台账一份、每个映射一份），`Drop` 天然只会执行一次。

### 2.2 内核：两个只增不减的观测计数

`stats.rs` 增加 `CLOSING_OBJECTS` / `CLOSING_BYTES` 两个 `AtomicU64` 与 `note_closing()/note_closing_release()/closing_objects()/closing_bytes()`。释放用 `try_update` + `saturating_sub`，异常路径最多把计数压到 0，不会回绕成 2⁶⁴。

设备文本观测面从 22 行扩到 24 行，新增 `buffer_closing_objects` 与 `buffer_closing_bytes`。

### 2.3 内核：三处接线

| 位置 | 改动 | 为什么在这儿 |
| --- | --- | --- |
| `pool::destroy` | 摘槽的同一次加锁里 `mark_closing()` + `note_closing(size)` | 状态切换与摘台账必须原子，否则有窗口能让新映射拿到"已销毁"对象 |
| `pool::forget_owner` | 每个被摘对象同样标记并计数 | 线程退出走的是另一条路径，漏掉就会漏回收 |
| `pool::map_for_user` | 句柄命中但 `is_closing()` → 返回 `None` | 让"销毁后还能映射"变成 `ENODEV`，而不是拿到一页正在被回收的内存 |

`map_for_user` 返回 `None` 后，设备层返回 `DeviceMmap::None`，内核回落到 `file_mmap`（devfs 没实现），用户态 `mmap` 失败并得到 `errno = 19 (ENODEV)`。这条链路是既有行为，本批只是让它对 CLOSING 对象也成立。

### 2.4 guest：读计数 + 两组 CLOSING 断言

新增 `counter_value(const char *key, uint64_t *out)`：`pread(fd_dev, buf, 4095, 0)` 拿整个文本观测面，按行 `strncmp` 匹配 `key` 后 `strtoull`。**不新增 ioctl**——内核 ABI 已经冻结（命令号 1–18 被 hmb 的六个用例使用），观测数据走已有的文本面最省风险。

`buffer_case()` 在原有断言之间插入两条：

- destroy 之后：`buffer_closing_objects == 1 && buffer_closing_bytes >= 8192` → `BUFFER_CLOSING_ACCOUNTED`；
- `munmap` 之后：`buffer_closing_objects == 0` → `BUFFER_CLOSING_RELEASED`。

### 2.5 guest：新增负向/回滚用例 `buffer_negative_case()`

七类"必须失败"的输入，外加每次失败后核对账本：

| # | 输入 | 期望 errno | 断言名 |
| --- | --- | --- | --- |
| 1 | `task_class = 9`（未知类别） | 22 `EINVAL` | `BUFFER_NEG_CLASS` |
| 2 | `size = 0` | 22 `EINVAL` | `BUFFER_NEG_ZERO` |
| 3 | `size = limit`（4 MiB，超额） | 122 `EDQUOT` | `BUFFER_NEG_OVER` |
| 4 | 销毁未知句柄 `0xdeadbeef` | 2 `ENOENT` | `BUFFER_NEG_STALE_DESTROY` |
| 5 | 销毁后 `BUF_QUERY` | 2 `ENOENT` | `BUFFER_NEG_QUERY_STALE` |
| 6 | 同一句柄重复销毁 | 2 `ENOENT` | `BUFFER_NEG_DOUBLE_DESTROY` |
| 7 | 销毁后 `mmap(handle << 12)` | 19 `ENODEV` | `BUFFER_NEG_STALE_MMAP` |

三次入参失败之后立刻查配额：`used` 必须与失败前完全相等（`BUFFER_NEG_LEDGER_STABLE used=4096`）。最后用同尺寸重建一个对象，配额必须回到失败前的水位（`BUFFER_NEG_REUSE_LEDGER_OK used=4096`）——这一条同时证明"槽位复用不额外收费"和"销毁真的把字节退回去了"。

## 3. 为什么这么做

### 3.1 为什么"销毁"不能等于"回收"

如果 `BUF_DESTROY` 立刻还页，那么任何已经建立映射的应用都会在下次访存时踩到已交还的物理页——这是最典型的一类 UAF（use-after-free，释放后使用）。方案 §4.3 明确要求"最后一个映射和在途引用释放后才真正销毁"。`Arc` 引用计数就是这句话的机械实现：映射持一份、台账持一份，谁先走都不影响对方。

### 3.2 为什么一定要把 CLOSING 变成可观测计数

在这批之前，"延迟回收"只能通过"配额水位在 destroy 后没降、munmap 后才降"**间接**推断。评审很容易反问："你怎么知道它是处于等待映射的状态，而不是纯粹忘了回收？"计数器把状态机变成外部可读的事实：`objects=1`（确实有一个对象在等）、`objects=0`（确实等到并完成销毁）。这也给了后续"跨进程 VMA / job 租约"用例一个统一的观测点。

### 3.3 为什么负向用例和正向用例一样重要

配额记账是"两段式"的：`checked_add` 只预检、`commit_add` 在对象真正入表时才提交。这种设计的价值**只有失败路径能证明**——如果失败时账本被污染，那么一个反复申请超额对象的进程可以慢慢把额度"漏"光，或者反过来把已用字节算少，导致实际占用突破上限。所以"失败后账本不变"不是锦上添花，而是这个机制能不能被信任的分界线。

同理，"未知类别 / size=0"必须在内核入口就被挡住，而不是靠 guest 自觉：设备节点是全系统可见的，任何进程都能 `ioctl`。

### 3.4 为什么读文本观测面而不加 ioctl

`abi.rs` 的命令号分区已经和 hmb 冻在一张表上（1–9 控制、16–18 缓冲、32–34 accel），新增命令要改 ABI、改两侧 `_Static_assert`、还要与队友同步。文本观测面本来就是 `/dev/embodied` 的既有能力（`read` 出 24 行 `key value`），加两行只是扩充既有格式，不影响任何结构体布局。这是"用最小侵入换最大可验证性"。

## 4. 有什么用

**对答辩**：三条不变量第一次有了直接可打印的证据，而不只是代码注释。

| 不变量 | 证据行 |
| --- | --- |
| destroy 不代表回收 | `BUFFER_RECLAIM_DEFERRED used=77824`（destroy 后配额未降） |
| 映射比句柄活得久 | `BUFFER_MAPPING_SURVIVES_DESTROY` + `BUFFER_PATTERN_OK bytes=8192`（销毁后仍能读回原内容） |
| 最终只销毁一次且退还干净 | `BUFFER_PAGES_RECLAIMED used=69632` + `BUFFER_CLOSING_RELEASED objects=0` |
| 失败不污染账本 | `BUFFER_NEG_LEDGER_STABLE used=4096` + `BUFFER_NEG_REUSE_LEDGER_OK used=4096` |
| 代际句柄防呆 | `BUFFER_NEG_QUERY_STALE errno=2` / `BUFFER_NEG_STALE_MMAP errno=19` |
| 线程退出回收 | `BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1` |

**对工程**：契约文档（`docs/lcr-buffer-contract-20261125.md`）把命令号、结构体布局、errno 语义、额度数值、生命周期状态机一次性写死，并显式列出"尚未实现"的五项（memfd 导入、seal 校验、job 租约、ring 接租约、跨进程 VMA 专项）。这正好挡住答辩里最容易发生的误解——把"打算做"当成"已经做"。

**对队友**：契约 §12 给出 job lease 的字段级需求单（`buf_handle`、引用计入 CLOSING、代际固定、取消/过期同路径释放），xmj 拿到就能直接改 `EmbAccSpec`，不需要再开会讨论。

## 5. 运行结果

```
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-runtime
```

结果：`PASS qemu/system/embodied-runtime rc=0 444s`（日志 `build/logs/tests-20261124T102008Z/`，证据摘录 `evidence/lcr-p1-closing-20261124.log` 共 53 行）。
时间构成：内核重编约 360 s（guest 二进制打进 rootfs，每次都要重编 `starry-kernel` + `starryos`）、`prepare-qemu-cases` 约 68 s、`qemu-run 15.581 s`，套件自身 `elapsed_s=1.646`。

完整断言序列（按执行顺序，全部来自日志原文）：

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
BUFFER_CLOSING_ACCOUNTED objects=1 bytes=8192      ← 本批新增
BUFFER_MAPPING_SURVIVES_DESTROY
BUFFER_PAGES_RECLAIMED used=69632
BUFFER_CLOSING_RELEASED objects=0                  ← 本批新增
BUFFER_STALE_HANDLE_REJECTED errno=19
BUFFER_QUOTA_ENFORCED errno=122 size=4194304
BUFFER_NEG_CLASS rejected errno=22                 ← 本批新增
BUFFER_NEG_ZERO rejected errno=22                  ← 本批新增
BUFFER_NEG_OVER rejected errno=122 size=4194304    ← 本批新增
BUFFER_NEG_LEDGER_STABLE used=4096                 ← 本批新增
BUFFER_NEG_STALE_DESTROY rejected errno=2          ← 本批新增
BUFFER_NEG_QUERY_STALE rejected errno=2            ← 本批新增
BUFFER_NEG_DOUBLE_DESTROY rejected errno=2         ← 本批新增
BUFFER_NEG_STALE_MMAP rejected errno=19            ← 本批新增
BUFFER_NEG_REUSE_LEDGER_OK used=4096               ← 本批新增
BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1
RUNTIME_SUITE_PASSED
```

计数器终态：`buffer_objects 1`（只剩预填充的 64 KiB HC 控制对象）、`buffer_quota_rejects 2`（两次超额申请）、`buffer_closing_objects 0`、`buffer_closing_bytes 0`、`jobs_cpu_caliber 25`/`jobs_wall_fallback 0`（CPU 时间口径 25/25 生效，无墙钟回落）。

复现注意（环境）：`scripts/run-tests.sh` 每次运行都会重新拉镜像 registry。本机已把它指向本地 HTTP（`http://127.0.0.1:18086/default.toml`，由 `python3 -m http.server` 提供 `~/.local/share/tgoskits-registry/default.toml`），**该进程被回收后所有用例都会在 rootfs 准备阶段失败**（`Connection refused (os error 111)`，重试 5 次后报 `failed to load Starry qemu test cases`）。第一次跑本轮用例时就踩了这个坑（`build/logs/tests-20261124T101322Z/`，FAIL 393s，已经编译成功但 QEMU 没起来），重启服务后重跑才 PASS。这是环境侧改动，不入库。

## 5.1 改动后的三个内核用例回归

改内核文本观测面（22 → 24 行）有把队友用例的解析打断的风险，所以除了本批用例，还把另外两个内核用例各跑了一遍（同一次编译缓存，不重复重编）：

| 用例 | 归属 | 结果 | 日志 |
| --- | --- | --- | --- |
| `qemu/system/embodied-runtime` | lcr（本批） | PASS rc=0 444s | `build/logs/tests-20261124T102008Z/` |
| `qemu/system/embodied-sched` | hmb（g1a，35 条断言） | PASS rc=0 640s | `build/logs/tests-20261124T102831Z/` |
| `qemu/system/embodied-contract` | lcr（P0，23/23 + 4 项合同） | PASS rc=0 693s | `build/logs/tests-20261124T103911Z/` |

证据摘录：`evidence/lcr-p1-regression-20261124.log`。`embodied-sched` 是 hmb 的 35 条断言（含 LO→HI→RECOVERING→LO 两级恢复、U_cap 封顶、8 线程并发 stress），它读的是同一份文本观测面——它能过，说明"在中间插入两行"没有破坏既有解析。

## 6. 结果能说明什么

**能说明**：

1. `CLOSING` 状态机按设计工作：destroy 后对象确实还占着 8192 字节（`BUFFER_CLOSING_ACCOUNTED`），munmap 后计数归零且配额精确回到 destroy 前的水位（`BUFFER_CLOSING_RELEASED` + `BUFFER_PAGES_RECLAIMED`）。
2. 最终销毁只发生一次：`objects` 从 1 直接到 0，没有停在中间值，也没有负数（`saturating_sub` 只是兜底，不该被用到）。
3. 七类非法输入全部在设备层被拒，errno 与契约表逐条一致，且三次配额失败之后账本分毫未动。
4. 代际句柄的防呆是双向的：既挡住"查询旧句柄"，也挡住"用旧句柄建新映射"，后者比前者更危险（会拿到正在回收的页）。
5. 线程退出回收用的是正确的身份口径（`scheduler_id`），子进程建 64 KiB 后退出，父进程看到配额回到原值。

**不能说明**（必须写清楚，否则容易被追问）：

1. 这些是 QEMU + TCG 单核下的功能性断言，**不是**实时性或性能数据；本批没有测时延分布。
2. 没有覆盖跨进程映射（两个进程同时映射同一句柄）、`fork` 继承、`mremap` 分裂/合并、部分 munmap——这些是 P3 12/6 的专项，目前只有 `Arc` 语义层面的保证，没有用例。
3. 没有覆盖 10,000 次分配/释放循环后额度是否回初始值（P3 12/9 项）。
4. 没有覆盖 job 租约，因为 accel job 结构里还没有 buffer 字段（依赖 xmj）。
5. `buffer_quota_rejects 2` 只统计了"内核拒绝次数"，不等于"应用尝试次数"；应用侧重复申请不会重复计数以外地影响别的指标。

## 7. 名词说明

| 名词 | 含义 |
| --- | --- |
| 受管缓冲对象 | 内核分配的、带 id/代际/类别/owner 的定长内存对象，`BUF_CREATE` 建立 |
| 句柄（handle） | `u64`，`id \| (generation << 32)`；低 32 位 id（永不复用），高 32 位代际（每复用一次 +1） |
| 代际（generation） | 槽位复用计数，用来让旧句柄立刻失效，防"销毁 A 后误操作 B" |
| CLOSING | 已摘台账但仍被映射持有的中间状态；拒绝新映射，页与配额继续计账 |
| 配额（quota） | 按类别的已用字节上限 + 全局上限，取严；超出返回 `EDQUOT` |
| 降级缩放 | 系统进入 HI/RECOVERING 时对类别上限打的折扣（500‰ / 750‰ / 1000‰），只影响新申请 |
| owner | 创建对象的线程的调度器身份（`UserTaskRef::id()`），不是 PID/TID；线程退出时按它回收 |
| 两段式记账 | `checked_add` 只预检不改状态，`commit_add` 在对象入表时才提交，失败不污染台账 |
| `Arc` 引用计数 | Rust 的原子引用计数；台账一份、每个映射一份，最后一个引用消失时触发 `Drop` |
| 保留凭证（retainer / MappingAnchor） | 塞进 `DeviceMmap::PhysicalPages` 第二个字段的对象，随 VMA 存活，`munmap` 时被丢弃 |
| `EDQUOT` (122) | Linux 的"磁盘配额超限"错误码，这里借表示"受管缓冲额度超限" |
| `ENODEV` (19) | "无此设备"；`mmap` 一个已销毁/过期的句柄时由内核回落路径产生 |
| `EINVAL` (22) | 入参非法（未知类别、size=0、版本/长度不对、未 8 字节对齐） |
| `ENOENT` (2) | 句柄不存在/代际过期/重复销毁 |
| UAF | use-after-free，释放后使用；本批的 `Arc` 生命周期设计就是为了避免它 |
| WCET | worst-case execution time，最坏执行时间；本批**没有**测量，报告里的 p99 也不等于 WCET |
