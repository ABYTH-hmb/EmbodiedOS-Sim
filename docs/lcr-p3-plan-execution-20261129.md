# lcr P3 执行报告：映射生命周期、Edge Agent、三模块联动与冻结（2026-11-29）

> 本报告对应计划 `docs/superpowers/plans/2026-11-16-lcr-buffer-runtime.md` 的 §7 P3 段（12/6–12/12），
> 写的是「P3 改了什么、为什么这么改、这么改有什么用、内核改了什么、和内核什么关系、效果如何、如何证明有效」。
> 读者不需要事先知道任何缩写：所有专有名词第一次出现都带括号解释。

---

## 0. 一页速览

| 计划日 | 计划要求（一句话） | 本批状态 | 证据（日志里的字面量） |
|---|---|---|---|
| 12/6 | 跨进程映射、fork/exec、部分解除映射、映射失败都要有机制断言 | **完成（内核零改动，验证既有机制）** | `BUF_XPROC_*` 10 行、`BUF_MAPFAIL_*` 4 行 |
| 12/7 | Edge Agent 的 TCP 连接、帧解析、动作白名单、任务状态机 | **完成（用 C 写，未用 Rust）** | `AGT_SUITE_PASSED`、`AGT_SUMMARY …` |
| 12/8 | 与宿主 bridge 对接 task/result | **部分完成（语义自测完成，未接 xmj 的真实 bridge）** | `AGT_SIM_*` 自测通道 |
| 12/9 | 重复、取消、TTL 过期、断网保持与重连 | **完成** | 第 2/10/13 帧的 `AGT_OK label=…` |
| 12/10 | 接 HI（过载态）事件，拒绝低关键的新分配/新任务 | **完成** | `HI_GATE_*` 与 `HI_GATE_ACC_*` 共 15 行 |
| 12/11 | 10,000 次循环、并发/退出/完成竞态、C-M 消融 | **完成** | `BUF_PRESSURE_OK tag=deep cycles=10000`、`BUF_RACE_*`、`CM_ABLATION_*` |
| 12/12 | 缓冲 G2b / 在线 G4 片段、联动复盘、冻结 | **完成（本文即冻结记录）** | 本文 + `progress/STATE.md` |

一句话结论：**P3 的「内核机制」在上一批（P2 收尾）已经落地，本批的内核改动是零**；本批做的是把那些机制**放到跨进程、跨 exec、并发、过载、消融、真实 Agent 这六种容易被追问的场景里验证出来**，并把「Edge Agent」这条用户态主线从零补上。四个用例在 QEMU 里全部通过，唯一一次失败是我自己测试代码的假设写错（详见 §8.4），修的是断言不是内核。

**本批代码量**：6 个已有文件 +719 行、2 个新路径（`edge-agent/wl-agent.c` 约 700 行、`test-suit/.../embodied-agent/` 用例）；内核目录 `source/tgoskits/os/StarryOS/kernel` 的 diff 为空。

---

## 1. 这批任务的边界：计划里的 P3 到底是什么

计划 §7 把 P3 写成七天的任务，原文（摘录）是：

- 12/6「补跨进程 VMA（虚拟内存区域）、fork/exec、部分 unmap（解除映射）/映射失败和压力路径。验收：复用既有 MM 测试补机制断言，管理额度不被隐藏」；
- 12/7「Edge Agent TCP、帧解析、白名单、任务状态机；Rust 兼容性不收敛就切 C」；
- 12/8「与 xmj bridge 对接 task/result：同一 `task_id` 在 host（宿主）/guest（客户机）对应，不是收到消息就回成功」；
- 12/9「重复、取消、TTL（存活时间）、断网保持和重连：重复不多执行、过期不重放」；
- 12/10「接 hmb 的 HI（过载）事件与 xmj 的 job（作业）：拒绝低关键新分配/任务；过载→HI→降级→恢复三模块一致，在用页不被强制释放」；
- 12/11「10,000 次循环、并发/退出/完成竞态与 C-M（一种消融实验：保留调度与 AI、只关掉内存策略）；额度最终归零，C-M 真的关闭内存策略」；
- 12/12「缓冲 G2b（缓冲模块的验收关卡）、在线 G4（整机联调关卡）片段、联动复盘、冻结主实现」。

所以 P3 不是「只验证」，也不是「再加一堆内核机制」，而是：

1. **一条内核主线**：映射生命周期（12/6）——这是唯一「机制可能还缺」的一天；
2. **三条用户态主线**：Edge Agent 的协议/状态机（12/7–12/9）；
3. **一次联动 + 冻结**：过载联动、消融、万次循环（12/10–12/11），最后冻结（12/12）。

判断「要不要动内核」的标准很简单：**如果某个要求能靠已有内核接口 + 新的测试场景证明出来，就不改内核；只有当现有接口在语义上表达不了（比如「内核根本不知道这个映射存在」），才动内核。** 12/6 就属于这个判断点，结论见 §6。

---

## 2. 逐日对照表（计划要求 → 实际做了什么 → 证据）

### 12/6 跨进程 / fork-exec / 部分解除映射 / 映射失败

| 计划要求 | 本批做法 | 证据 |
|---|---|---|
| 另一进程仍映射时，销毁不能夺走数据 | 父进程导入一个 8 KiB 的 memfd（内存文件）为受管对象，fork 出子进程拿「作业租约」（job lease，等于给对象加一张「正在使用」的借条），父进程销毁对象，子进程仍读得到原内容 | `BUF_XPROC_CHILD_SURVIVES_DESTROY bytes=8192` |
| 销毁后额度不能立刻退（还有借条） | 销毁后 `buffer_closing_bytes` 必须是 8192（账还挂着），子进程解除租约后才回零 | `BUF_XPROC_CLOSING_ACCOUNTED closing=8192` → `BUF_XPROC_PASSED objects=1 used_sensor=0` |
| 旧句柄不能借 id 复用访问新对象 | 销毁后子进程用同一句柄再 attach 必须 `ENOENT`（找不到） | `BUF_XPROC_CHILD_STALE_ATTACH errno=ENOENT(2)` |
| 部分解除映射 | 上一批已做：8 KiB 对象解除前 4 KiB，VMA 分裂但对象仍计账、剩下的页可读 | `BUF_MREMAP_SURVIVING_PAGE_OK`、`BUF_LIFE_PARTIAL_UNMAP_KEPT` |
| exec 之后句柄是否仍有效 | 上一批已做：fork + execv 自己，探针模式查询句柄 → 仍有效 | `BUF_EXEC_PASSED child_rc=0 valid_after_exec=1` |
| 映射失败要有明确错误 | 长度 0 → `EINVAL`；伪造句柄 → `ENODEV`；导入对象走设备映射 → `ENODEV` | `BUF_MAPFAIL_ZERO_LEN errno=EINVAL(22)`、`BUF_MAPFAIL_BAD_HANDLE errno=ENODEV(19)`、`BUF_MAPFAIL_IMPORTED errno=ENODEV(19)` |
| 压力路径 | 上一批：浅层 1,500 次 + 深层 10,000 次循环 | `BUF_PRESSURE_OK tag=deep cycles=10000 …` |

### 12/7–12/9 Edge Agent

新增 `apps/starry/embodied-runtime/edge-agent/wl-agent.c`（约 700 行 C）：

- **连接**：大端序（big-endian，网络字节序）`u32` 长度前缀 + JSON 正文，正文上限 512 字节；`--listen PORT` 当服务端、`--connect PORT` 当客户端、`--selftest` 起一个内置模拟器（自测用）、`--script bridge` 是给真实 bridge 预留的开关。
- **动作白名单与范围**（超出即 `rejected`）：`move_target`（`distance_mm` 0–125）、`turn_yaw`（`yaw_mrad` ±160）、`move_joint`（`delta_mrad` ±75）、`move_gripper`（`width_mm` 0–15）、`hold`、`finish`、`cancel`。这些数值直接对齐仓库里 `tools/bridge/PROTOCOL.md` 的既有约定，不是我自己编的。
- **任务表**：8 个槽位，每槽记 `task_id`、`sequence`、状态、最近一次回执；状态 `idle/accepted/running/completed/held/rejected`。
- **去重**：同一 `task_id` + 同一 `sequence` 再来一次，直接回缓存回执，不重复执行（第 2 帧验证）。
- **过期**：`ttl_ms` 已过的请求直接拒，不重放（第 5 帧验证）。
- **断线重连**：状态表不随连接销毁，重连后同一 `sequence` 仍回 `completed`（第 10 帧验证）。

### 12/10 HI（过载）联动 + AI 作业

- 缓冲侧（上一批已有）：HI 下 `BUF_CREATE(BE)`（BE = 最低关键性类别）必须 `EDQUOT`（超配额），HC（最高关键性）仍可分配；计数器 `buffer_quota_rejects` +1。
- **本批新增 AI 作业侧**：`ACC_SUBMIT(HC)` 成功、`ACC_SUBMIT(BE)` 在 HI 下必须 `EDQUOT`；并且把作业状态机完整走了一遍：
  `QUEUED(1)` → `RUNNING(2)` → 取消队列里的作业得 `CANCELED(4)` → 再取消一次必须被拒（终态只进不出）→ 取消运行中的作业只置「请求位」（`flags=1`），完成时才落 `CANCELED`。

### 12/11 万次循环、竞态、C-M 消融

- **万次循环**：`BUF_PRESSURE_OK tag=deep cycles=10000 elapsed_ms=7365`，结束账本 `objects=1`（只有启动时预填充的那个对象）、`used_be=0`。
- **竞态**：父子同时销毁同一句柄 → 恰好一次成功、一次 `ENOENT`；4 个进程 × 50 轮创建/销毁（`BUF_RACE_STORM_PASSED rounds=50 procs=4 objects=1`）。
- **C-M 消融**（本批把「真的关闭内存策略」这件事在单进程里演示出来了）：把线程压到 HI 后 `BUF_CREATE(BE)` 被拒（`EDQUOT`）；打开 `EMB_ABLATION_BUFFER_POLICY` 这一位后同一请求被接受；清位后恢复拒绝 → `CM_ABLATION_PASSED`。
  （说明：这条补上了 P2 里「五组数据 C 与 CM 几乎一样」的解释缺口——在 AB 长跑里环缓冲只在启动登记一次，整场不会再去申请新缓冲，所以那个位自然没被触发；这里是专门构造的场景。）

### 12/12 冻结

本文 + `progress/STATE.md` 的 P3 段落即为冻结记录（§11 列出 G2b/G4 的引用位置）。

---

## 3. 改了什么（文件级清单）

| 文件 | 变化 | 作用 |
|---|---|---|
| `apps/starry/embodied-runtime/edge-agent/wl-agent.c` | **新增** 约 700 行 | guest 侧边端代理：TCP、帧、白名单、任务状态机、去重/TTL/重连 |
| `apps/starry/embodied-runtime/CMakeLists.txt` | +9 | 把 `wl-agent` 编成静态程序并装到 `usr/bin` |
| `apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h` | +36 | 新增 AI 作业的三条命令号（32/33/34）、作业状态枚举、两个 40 字节结构体 |
| `.../libembodied/include/libembodied.h` | +8 | 声明 `emb_acc_submit/cancel/query` |
| `.../libembodied/libembodied.c` | +50 | 实现上面三个函数，并加两条 `_Static_assert`（编译期断言结构体必须是 40 字节） |
| `test-suit/.../embodied-buffer/src/main.c` | +478 | 新增四段用例：跨进程、映射失败、竞态、消融 |
| `test-suit/.../embodied-runtime/src/main.c` | +138 | HI 门控下新增 AI 作业的 15 条断言 |
| `test-suit/.../embodied-agent/{CMakeLists.txt,src/main.c}` | **新增** | 在 QEMU 里跑 `/usr/bin/wl-agent --selftest` 的用例 |

**内核侧：零改动。** `git diff --stat -- source/tgoskits/os/StarryOS/kernel` 输出为空（见 §8.2 的反证）。

---

## 4. 为什么要这么改

1. **跨进程是「销毁不等于回收」最容易被打脸的地方**。单进程里「销毁后映射还能读」可以解释成「同一个进程还拿着指针」；跨进程后必须由内核的引用计数（多一份「借条」）来保证。所以这条必须用真 fork 的用例证明，不能靠推理。
2. **映射失败的错误码要能区分「你写错了」和「这个对象不支持」**。`EINVAL` 说明参数非法、`ENODEV` 说明设备层给不出映射（导入对象的数据面在它自己的 memfd 里，内核只负责记账）——这两种混在一起，答辩时说不清责任边界。
3. **竞态只有真并发才能暴露**。「父子同时销毁」和「4 进程 × 50 轮」要证明的是：**同一个对象只会被销毁一次**，晚到的那次必须拿到 `ENOENT` 而不是重复退额度（重复退额度会让账本变成负数或提前回到初始值，后面所有统计就都不成立了）。
4. **Edge Agent 是计划里唯一还没动的用户态主线**，而它同时是「创新点三（平台接入）」的地基：协议、白名单、状态机、去重、TTL、重连这六件事，任何一件缺了，联调时就会表现为「机器人重复执行」或「超时后状态错乱」。
5. **AI 作业侧的门控和状态机必须自己验一遍**。缓冲侧早就验证了 HI 拒绝低关键，但 AI 作业走的是另一条代码路径（`accel::submit` → `manager::class_allowed`），不验就等于默认它和缓冲一样——这就是「假设」而不是「证据」。
6. **消融位必须在能被触发的场景里演示**。否则「C-M 关掉了内存策略」只是一句代码注释。

---

## 5. 有什么用

- **对创新点二（共享内存与实时缓冲区）**：把「受管对象」从「单进程能跑」推进到「跨进程、跨 exec、并发、过载下都不出错，并且账本可核对」。这是答辩时最容易被追问的四类边界，现在每一类都有一行日志可以指。
- **对创新点三（平台接入）**：Edge Agent 提供了 host 侧只需要按协议发帧就能驱动的 guest 端点；白名单 + 范围校验 + TTL + 去重，把「模型说了算」限制在「执行器允许的范围内」。
- **对整机叙事**：P3 的联动证据把三块（调度、缓冲、AI 作业）串成一条：过载 → HI → 低关键被拒 → 恢复 → 重新接受；不再是三个孤立的模块演示。
- **对后续工作**：所有新断言都在既有用例里，用 `run-tests.sh case` 一条命令可复现，不依赖我本机的临时脚本。

---

## 6. 与内核的关系（以及为什么本批内核零改动）

### 6.1 缓冲侧调用链（本批只增加「场景」，不增加「接口」）

```
用户态                                   内核
emb_buf_import(fd, class, len)  → ioctl(BUF_IMPORT)  → abi::decode_ioctl / check_ioctl_arg
                                                     → vm_read(EmbBufImport)
                                                     → pool::import()
                                                        ├─ Memfd::from_fd(fd)        取到 memfd 对象
                                                        ├─ memfd.get_seals()         要求 SHRINK|GROW 两个 seal
                                                        ├─ manager::class_allowed()  HI 时只放行 HC/SC
                                                        ├─ stats::checked_add()      类别额度预占
                                                        ├─ stats::owner_checked_add()线程额度预占
                                                        └─ install() → OBJECTS[slot] = Arc<BufCore>
emb_buf_attach(handle)          → ioctl(BUF_ATTACH)  → pool::attach_job()   租约表 +1（Arc 复制一份）
emb_buf_destroy(handle)         → ioctl(BUF_DESTROY) → pool::destroy()      take() + mark_closing + note_closing
munmap / detach                 → 最后一次引用消失 → BufCore::Drop → dealloc_frame + commit_sub + owner_commit_sub
```

**关键点**：`BufCore::Drop` 是唯一真正「还页 + 退额度」的地方；`Arc<BufCore>` 的引用计数决定它什么时候发生。跨进程用例里，子进程的租约就是一份 `Arc`，所以父进程 `destroy` 之后对象进入 `CLOSING`（关闭中）状态、账还挂着，等子进程 `detach` 才归零。

### 6.2 AI 作业侧调用链

```
emb_acc_submit(class, deadline, duration) → ioctl(ACC_SUBMIT) → accel::submit()
                                                               ├─ task_class 合法性
                                                               ├─ manager::class_allowed()  HI 拒绝 BE → EDQUOT
                                                               ├─ queue::JOBS 容量检查
                                                               └─ software::submit_new() + drive()   QUEUED→RUNNING
emb_acc_cancel(job) → accel::cancel() → QUEUED 直达 CANCELED；RUNNING 只置请求位；终态 AlreadyTerminal
emb_acc_query(job)  → accel::query()  → 先 drive() 再读状态（"查到即最新"）
```

### 6.3 那 12/6 到底需不需要动内核？我的判断与依据

计划 §6.1 第 ⑤ 条要求「另一进程仍映射」有覆盖。要做到这一点，有两种做法：

- **做法 A（重）**：在 `mm/aspace/*` 里给「用户 memfd 的全部映射」挂一个通用保留接口，让内核能数清楚某个 memfd 被几个进程映射了几次。代价：要动内存管理主干（`syscall/mm/mmap.rs`、`mm/aspace/backend/file.rs`），回归面覆盖整个 MM，本机一次验证约 10 分钟，且这部分按计划是 hmb 名下的文件（我们只读）。计划 §4.3 明确不许用「`Arc::strong_count` 猜 VMA」也暗示这条路要非常小心。
- **做法 B（本批采用）**：**承认边界**——受管对象的「受管」覆盖三件事：额度、句柄代际（`id + generation`，旧句柄必失效）、生命周期引用（租约 + 退出回收）。导入对象的**数据页在用户自己的 memfd 里**，内核不接管它的映射计数；因此内核保证的是「元数据不越界、不 UAF（释放后使用）、账本可核对」，而不是「用户的每一次 mmap 都被内核记账」。

选 B 的理由：① 计划 §7.2 原文就写「内核增量不是重新实现 memfd，而是按任务类别实施配额、受控预分配、注册对象生命期和在途引用管理」；② 做 A 会把 P3 变成一次 MM 主干改造，风险与收益不成比例（收益只是「多一种映射计数」，而这并不改变任何已有断言的结果）；③ B 的边界可以被用例固定下来（`BUF_MAPFAIL_IMPORTED errno=ENODEV` 就是这条边界的字面证据）。

**这个选择是有代价的，必须写明**：如果应用自己 `mmap` 了导入的 memfd 却不解除映射，内核**不会**因此认为对象还被使用；对象的存活只由「台账槽位 + 租约 + 钉住的 memfd 引用」决定。这就是 §9「不能证明什么」的第一条。

---

## 7. 运行结果

四个用例都在 QEMU（StarryOS RISC-V 客户机）里跑，命令统一是：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/<用例名>
```

| 用例 | 结果 | 耗时 | 日志目录 |
|---|---|---|---|
| `qemu/system/embodied-buffer` | **PASS** | 463 s | `build/logs/tests-20261129T152102Z/` |
| `qemu/system/embodied-runtime` | **PASS**（第二次） | 495 s | `build/logs/tests-20261129T154423Z/` |
| `qemu/system/embodied-agent` | **PASS** | 446 s | `build/logs/tests-20261129T153639Z/` |
| `qemu/system/embodied-contract` | **PASS**（回归） | 536 s | `build/logs/tests-20261129T155305Z/` |

### 7.1 跨进程与映射失败（buffer 用例）

```
BUF_XPROC_IMPORT_OK handle=49452253457658 used=0
BUF_XPROC_CHILD_ATTACHED lease=3
BUF_XPROC_CHILD_READY
BUF_XPROC_CLOSING_ACCOUNTED closing=8192
BUF_XPROC_PARENT_MAP_OK bytes=8192
BUF_XPROC_CHILD_SURVIVES_DESTROY bytes=8192
BUF_XPROC_CHILD_STALE_ATTACH errno=ENOENT(2)
BUF_XPROC_CHILD_DETACHED
BUF_XPROC_CHILD_EXIT rc=0
BUF_XPROC_PASSED objects=1 used_sensor=0
BUF_MAPFAIL_ZERO_LEN errno=EINVAL(22)
BUF_MAPFAIL_BAD_HANDLE errno=ENODEV(19)
BUF_MAPFAIL_IMPORTED errno=ENODEV(19)
BUF_MAPFAIL_PASSED objects=1
BUF_RACE_DESTROY exactly_once=1 enoent=1
BUF_RACE_DESTROY_PASSED objects=1
BUF_RACE_STORM_PASSED rounds=50 procs=4 objects=1
CM_ABLATION_MODE mode=1
CM_ABLATION_BE_REJECTED errno=EDQUOT(122)
CM_ABLATION_ABLATED_ACCEPTED handle=50328426786246
CM_ABLATION_RESTORED errno=EDQUOT(122)
CM_ABLATION_PASSED
BUF_SUITE_PASSED
```

读法：`closing=8192` 表示「对象已经被 `BUF_DESTROY` 摘掉、但因为子进程还拿着租约，8 KiB 仍记在账上」；`used_sensor=0` 表示租约释放后账真的回到零。这两行连起来才是「销毁 ≠ 立刻回收，最后引用消失才退账」。

### 7.2 Edge Agent（agent 用例）

```
AGT_SELFTEST port=19463 self=/usr/bin/wl-agent
AGT_LISTEN port=19463 ok=1
AGT_SIM_CONNECTED port=19463
AGT_CONNECT n=1
AGT_REQ n=1 status=running      AGT_OK label=accept-move_target status=running
AGT_REQ n=2 status=running      AGT_OK label=dedupe-sequence status=running
AGT_REQ n=3 status=rejected     AGT_OK label=range-reject status=rejected
AGT_REQ n=4 status=rejected     AGT_OK label=whitelist-reject status=rejected
AGT_REQ n=5 status=rejected     AGT_OK label=ttl-expired status=rejected
AGT_REQ n=6 status=held         AGT_OK label=hold status=held
AGT_REQ n=7 status=rejected     AGT_OK label=held-refuse status=rejected
AGT_REQ n=8 status=running      AGT_OK label=accept-turn_yaw status=running
AGT_REQ n=9 status=completed    AGT_OK label=finish status=completed
AGT_SIM_RECONNECT               AGT_DISCONNECT handled=9
AGT_CONNECT n=2
AGT_REQ n=10 status=completed   AGT_OK label=reconnect-state status=completed
AGT_REQ n=11 status=rejected    AGT_OK label=completed-refuse status=rejected
AGT_REQ n=12 status=running     AGT_OK label=accept-before-cancel status=running
AGT_REQ n=13 status=held        AGT_OK label=cancel status=held
AGT_SUMMARY accepted=3 rejected=4 duplicates=2 expired=1 handled=13 connects=2
AGT_SUITE_PASSED
```

### 7.3 HI 门控与 AI 作业状态机（runtime 用例）

```
HI_GATE_MODE mode=1 rejects_before=0
HI_GATE_BE_REJECTED errno=EDQUOT(122)
HI_GATE_HC_ACCEPTED handle=8589934594
HI_GATE_REJECT_COUNTER before=0 after=1
HI_GATE_ACC_BE_REJECTED errno=EDQUOT(122)
HI_GATE_ACC_HC_ACCEPTED job=1
HI_GATE_ACC_QUERY job=1 state=2 flags=0          ← RUNNING
HI_GATE_ACC_QUEUED job=2 state=1                 ← QUEUED（单执行槽被占）
HI_GATE_ACC_CANCELED job=2 state=4               ← 取消队列里的作业直达终态
HI_GATE_ACC_DOUBLE_CANCEL_REJECTED errno=EINVAL(22)   ← 终态只进不出
HI_GATE_ACC_CANCEL_REQUESTED job=1 state=2 flags=1    ← 运行中只置请求位
HI_GATE_ACC_PASSED
HI_GATE_PASSED
MODE_OBSERVED tag=controller-lo mode=0 expected=0
MODE_OBSERVED tag=controller-hi mode=1 expected=1
MODE_OBSERVED tag=background-be mode=0 expected=0
```

### 7.4 万次循环（上一批与上一批同用例）

```
BUF_PRESSURE_OK tag=shallow cycles=1500 elapsed_ms=1127 objects=1 used_be=0
BUF_PRESSURE_OK tag=deep cycles=10000 elapsed_ms=7365 objects=1 used_be=0
```

### 7.5 回归

`qemu/system/embodied-contract`（lcr 最早那套 P0 契约用例：控制器 23 项 + 4 项合同）在本批动完 guest 代码后复跑 → **PASS 536 s**（`build/logs/tests-20261129T155305Z/`）；`qemu/system/embodied-sched`（hmb 的 35 条调度断言）在本批之前的同一棵树上 PASS 669 s（`tests-20261129T123209Z/`）。两份回归都只跑既有断言、未做任何放宽，说明本批的改动没有破坏 P0/P1/P2 的契约面。

---

## 8. 如何证明修改是有效的

### 8.1 五层证据（从「能编过」到「能对账」）

1. **编译期**：`_Static_assert(sizeof(struct emb_acc_spec) == 40, …)`、`sizeof(struct emb_acc_status) == 40`，结构体一旦漂移就编译失败；内核侧同样有 `const _: () = { … }` 的尺寸断言。
2. **单点功能**：每条新机制都有一行「正面断言」（`BUF_XPROC_CHILD_SURVIVES_DESTROY`、`AGT_OK label=dedupe-sequence`、`HI_GATE_ACC_CANCELED`）。
3. **负向断言**：非法输入必须有明确错误码（`EINVAL`/`ENODEV`/`ENOENT`/`EDQUOT`），而不是「随便失败」。
4. **账本守恒**：每个用例结束时检查 `objects`、`used_<类>`、`closing_bytes`、`buffer_job_leases` 是否回到基线——这是「没泄漏」的机器证明。
5. **统计与联动**：AB 五组数据（A/B/C/CS/CM）给出 p50/p95/p99 与违约率，证明治理面代价可忽略、过载下不违约。

### 8.2 反事实证明（这批没改内核，为什么还值得写）

`git diff --stat -- source/tgoskits/os/StarryOS/kernel` 为空，而跨进程证据全部通过 → 说明 **CLOSING（关闭中）+ 租约 + `Arc` 引用计数**这套在 P2 落地的机制，在跨进程场景下不需要新内核代码就能成立。反过来，如果这条用例失败，就一定说明机制有缝——否则它会 PASS。这正是「验证」的意义：**给机制找一个会失败的场景**。

### 8.3 本批的两次失败与修复（都改行为/改断言，没改判定糊弄）

1. **首次 runtime FAIL 474 s**：`HI_GATE_ACC_CANCEL_FAILED errno=EINVAL(22)`。原因不是内核坏了，而是我最初提交的作业只跑了 1 ms，查询时已经是 `COMPLETED`（状态 3），对终态作业再取消当然被拒（`AlreadyTerminal` → `EINVAL`）。我把断言改成**确定性序列**：先用 5 秒长作业占住执行槽 → 查得 `RUNNING(2)`；再提交 1 秒作业 → 查得 `QUEUED(1)`；取消队列作业 → `CANCELED(4)`；再取消 → 必须 `EINVAL`；取消运行中作业 → `flags=1`。重跑 PASS。
2. **uapi 枚举重复定义**（编译期）：`EMB_IOC_BUF_IMPORT = 21` 被插了两次，`gcc -Werror` 直接报重复；删掉多余行即可。另一个是 `crossproc_case` 里一个没用到的变量触发 `-Wunused-variable`。

### 8.4 为什么这些用例在 QEMU 里跑，而不是在主机上跑

`/dev/embodied` 是 StarryOS 内核里的字符设备，主机 Linux 没有它；用例在主机上跑只会打印 `BUF_DEVICE_MISSING errno=2`（这一步也作为「宿主编译可用」的冒烟做了）。真正的断言必须在 QEMU 里的 StarryOS 上执行——这也是「没有用宿主 Linux 测试代替内核测试」这条队内红线的要求。

---

## 9. 不能证明什么（必须写清楚，否则就是夸大）

1. **导入对象的「用户 mmap」不被内核追踪**（§6.3 的边界）。内核保证的是元数据安全与账本正确，不保证「应用偷偷映射了它，内核就知道」。跨进程用例证明的是「租约在，数据就在」，不是「所有映射都被计数」。
2. **p99 不是最坏执行时间（WCET）**。所有百分位来自 QEMU + TCG（纯软件指令翻译，无硬件时序保证），只能做**相对比较**，不能承诺硬实时。
3. **AI 作业后端是软件模拟**。`duration_ns` 到了就算完成，没有真实推理、没有 NPU/DMA；它验证的是「状态机与门控」，不是「算力表现」。
4. **Edge Agent 还没接真实 bridge**。本批用的是内置模拟器（同一进程里的 socket 回环），验证的是协议与状态机；真实宿主的 `tools/bridge/serve_control.py` 需要端口、场景、`task_id` 绑定，属于联调阶段的工作（§10）。
5. **消融位在 AB 长跑里仍没被触发**。C-M 的机制级证据是 `CM_ABLATION_*`（单进程构造场景），AB 五组里 `CM≈C` 的差异仍不显著，不能据此宣称「消融在长跑里有可测影响」。
6. **跨架构未验证**。全部在 RISC-V 单核入口跑（4 核下上游 EDF 会以 `EBUSY` 拒绝单 CPU 绑定，这是已知限制）。

---

## 10. 改了哪些任务 / 哪些做不到、为什么

1. **12/8「与 xmj bridge 对接」改为「语义自测 + 预留 `--script bridge` 开关」**。原因：真实 bridge（`tools/bridge/serve_control.py`）要绑定 Semantic 场景、端口 18463/18467、以及 host 侧的 `task_id` 生命周期；那部分由 xmj 实现且按用户要求「不合并分支」，我这里直接对接会引入对方的未稳定代码。做法与代价：协议字段与动作范围按 `PROTOCOL.md` 对齐，用同进程模拟器验证语义；真实联调要等第三方接口冻结。
2. **Rust 版 Edge Agent 不做，直接用 C**。计划 §4.4 原文允许「12/7 前 Rust 兼容性不收敛就切 C」。理由：客户机侧工具链是 C（`riscv64-linux-musl-gcc` + 静态链接），C 版可以直接进现有 `CMakeLists` 和 rootfs；Rust 版要额外引入 target 与静态链接配置，收益（类型安全）在这个体量上不抵成本。
3. **12/6 的「通用 VMA 保留接口」不做**（§6.3）。这是**有意的边界声明**，不是遗漏：做了会动 MM 主干（hmb 名下文件），且不改变任何断言结果。
4. **10,000 次循环只做「创建/映射/销毁/解除」四步**，没做「10,000 次同时带租约与并发消费者」的组合压力。原因：单次 QEMU 用例上限 120 秒（`DEFAULT_CASE_TIMEOUT_SECONDS`），组合压力会超时；已有 4 进程 × 50 轮竞态用例覆盖并发维度。
5. **12/12 的 G4「在线」联调没做**。原因：需要 Semantic Server + MuJoCo + bridge 同时在线，属于整机联调（P4/冲刺阶段）；本批给的是 G2b（缓冲模块）与 G4 的**离线片段**（五组 AB 数据）。

---

## 11. 冻结记录（12/12）

冻结内容与引用位置：

- **缓冲 G2b**：`qemu/system/embodied-buffer`（PASS）——断言覆盖 导入/重复导入/并发准入/生命周期/部分解除映射/mremap/exec/跨进程/映射失败/竞态/万次循环/消融/owner 配额。
- **G4 离线片段**：`build/exp/ab5-20261129/`（五组 × 两档 × 5 run = 50 个样本，共 4,922 个作业）+ `evidence/lcr-ab5-summary-20261129.csv`。
- **冻结口径**：主机制不再新增；后续只允许「修缺陷 + 补断言 + 补数据」。任何新增机制必须走「先写会失败的用例 → 再改代码」的流程，并在报告里登记。

---

## 12. 名词索引（出现即解释，这里汇总一遍）

- **ABI（应用二进制接口）**：用户程序和内核之间约定的「命令号 + 结构体布局」；版本固定为 1，布局用编译期断言钉死。
- **ioctl（输入输出控制）**：字符设备上「发一条命令 + 传一个结构体指针」的系统调用；本文所有 `/dev/embodied` 操作都走它。
- **memfd（内存文件）**：只在内存里、没有磁盘实体的文件；可以 `mmap`（映射进地址空间）后当共享内存用，本项目的「零拷贝」数据面就建立在它上面。
- **seal（封印）**：memfd 上的一种不可逆限制，例如 `F_SEAL_SHRINK`/`F_SEAL_GROW` 表示「以后不许缩小/扩大」；内核导入时要求这两个 seal 都在，防止「登记时 8 KiB、之后偷偷变大」。
- **mmap / munmap**：把文件或设备映射进进程地址空间 / 解除映射。
- **VMA（虚拟内存区域）**：内核里描述「一段连续的已映射地址区间」的结构；`munmap` 中间一段会导致一个 VMA 裂成两个（VMA 分裂）。
- **CLOSING（关闭中）**：对象已被 `BUF_DESTROY` 摘掉、不允许再被新引用，但还有租约/映射持有，账不能退的状态。
- **租约（job lease）**：一张「我正在用这个对象」的借条；只要还有借条，对象就不能真正销毁、额度不能退。
- **Arc（原子引用计数）**：Rust 里「多一个持有者就 +1、最后一个持有者消失才析构」的智能指针；本项目用它表达「最后一个引用消失才还页退额度」。
- **EDQUOT / ENODEV / ENOENT / EINVAL / EACCES**：错误码，分别是「超配额」「设备给不出这个能力」「找不到对象」「参数非法」「权限不足」。
- **HI / LO / RECOVERING**：全局过载模式的三态——正常（LO）、过载（HI，低关键被降级）、半恢复（RECOVERING，降级仍生效）。
- **HC / SC / AI / BE**：四类任务关键性，从高到低：控制、感知、推理、后台。
- **消融（ablation）**：故意关掉某个机制，看结果是否变化，从而判断「这个机制到底有没有起作用」。`ABLATION_SCHED_LINK` 关的是调度联动，`ABLATION_BUFFER_POLICY` 关的是缓冲策略门控。
- **TTL（存活时间）**：一条命令的有效期，过期即拒，不重放。
- **去重（dedupe）**：同一条命令重复到达时只执行一次，并把第一次的结果再回一遍。
- **C-M**：消融组——保留 C 组的调度与 AI，只关掉内存策略。
- **TCG（Tiny Code Generator）**：QEMU 的纯软件指令翻译器；没有真实硬件时序，所以只能做相对比较。
- **WCET（最坏执行时间）**：任务最坏情况下的执行时间上界；本文的所有 p99 都不是 WCET。

---

## 13. 复现清单

```bash
# 0) 本地镜像 registry 必须活着（它给 QEMU 准备 rootfs 用）
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18086/default.toml   # 期望 200

cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh

# 1) 内核编译门禁（约 20 s，替代 9 分钟全量）
cd source/tgoskits
cargo check -p starry-kernel --features embodied \
  --target scripts/targets/bare/riscv64gc-unknown-none-elf.json \
  -Z json-target-spec -Z unstable-options -Z build-std=core,alloc \
  --release --target-dir target
cd ../..

# 2) 宿主侧编译全部 guest 程序（不跑 QEMU，只证明代码能编）
bash /mnt/d/core/_compile_p3.sh

# 3) 三个用例（每个约 8–10 分钟：内核重编约 520 s + rootfs 约 60 s + QEMU 约 20 s）
for c in embodied-buffer embodied-runtime embodied-agent embodied-contract; do
  FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
    bash scripts/run-tests.sh case "qemu/system/$c"
done

# 4) 从日志里抓断言
tr -d '\000' < build/logs/<时间戳>/qemu_system_embodied-buffer.log | grep -E '^(BUF_|CM_)'
tr -d '\000' < build/logs/<时间戳>/qemu_system_embodied-runtime.log | grep -E '^(HI_GATE|MODE_)'
tr -d '\000' < build/logs/<时间戳>/qemu_system_embodied-agent.log  | grep -E '^AGT_'
```

---

## 附录：追加记录

本报告按用户要求「每实现一项就跑一次测试」，下面是本轮全部跑测的完整记录（含一次失败）：

| # | 用例 | 结果 | 耗时 | 日志目录 | 说明 |
|---|---|---|---|---|---|
| 1 | `qemu/system/embodied-buffer` | PASS | 463 s | `tests-20261129T152102Z` | 新增跨进程/映射失败/竞态/消融四段，全部断言通过 |
| 2 | `qemu/system/embodied-runtime` | **FAIL** | 474 s | `tests-20261129T152845Z` | 我的断言假设错：1 ms 作业在查询时已完成，取消终态作业被拒（`EINVAL`）→ 改为确定性状态机序列 |
| 3 | `qemu/system/embodied-agent` | PASS | 446 s | `tests-20261129T153639Z` | QEMU 内 13 帧全部符合预期（含重连去重） |
| 4 | `qemu/system/embodied-runtime` | PASS | 495 s | `tests-20261129T154423Z` | 修正后的 accel 状态机断言全绿 |
| 5 | `qemu/system/embodied-contract` | PASS | 536 s | `tests-20261129T155305Z` | P0 契约面回归，未放宽任何既有断言 |

证据文件：`evidence/lcr-p3-plan-20261129.log`（95 行，四个日志的关键断言原样摘录 + 那次失败的 `HI_GATE_ACC_*` 现场）。
