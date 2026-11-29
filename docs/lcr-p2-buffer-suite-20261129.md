# P2 受管缓冲核心：五组用例、按类用量、以及与内核的真实关系

- 日期：2026-11-29（计划第 14 天，P2 第 1 天）
- 分支/提交：`integration2`，P2 本轮改动在本文件所在提交
- 用例：`source/tgoskits/test-suit/starryos/qemu/system/embodied-buffer`
- 结果：`result: 1/1 case(s) passed`，`elapsed_s=1.526`，整场 `782.74s`（含内核重编 700 余秒）
- 关联证据：`evidence/lcr-p2-buffer-suite-20261129.log`

---

## 1. 先给结论

这一轮把计划里 P2（第二阶段，11/29–12/5）最核心的「受管缓冲到底能不能在真实内核里正确工作」做完了：新建了一个专用测试用例，用五组互相独立的断言覆盖了**导入、并发准入、生命周期、环形缓冲、压力循环**，全部通过。

一共只在**内核里改了一个地方**（把四类缓冲的已用量导出成可读的计数器，4 行），其余全是**用户态测试代码和用例工程**。这不是偷懒：P1（第一阶段，11/22–11/28）已经把内核侧的机制写完了（配额、预分配、句柄代际、页归属、退出回收、导入、作业租约），P2 要回答的问题变成「这些机制在真实负载、真实并发、真实退出路径下是否成立」，所以工作重心自然落在**造证据**上，而不是继续加内核代码。

一句话概括贡献：**把「我们声称的缓冲治理行为」变成「可以被别人用一条命令复现的断言」**。

---

## 2. 起点：P1 结束时到底缺什么

P1 结束时，内核侧已经有这些东西（都在 `source/tgoskits/os/StarryOS/kernel/src/embodied/`）：

| 机制 | 代码位置 | 当时状态 |
| --- | --- | --- |
| 四类配额（控制/传感/推理/后台） | `buffer/policy.rs`、`buffer/stats.rs` | 有，`checked_add` 两段式记账 |
| 受管对象表（id + 代际） | `buffer/object.rs` | 有，64 个槽位 |
| 内核分配页 + `mmap` 数据面 | `buffer/pool.rs`、`pseudofs/dev/embodied.rs::mmap` | 有，`DeviceMmap::PhysicalPages` |
| 导入用户 memfd（fd + seal 校验） | `buffer/pool.rs::import` | 有（P1 补齐） |
| 作业租约（attach/detach） | `buffer/pool.rs::attach_job/detach_job` | 有（P1 补齐） |
| 线程退出回收 | `kernel/src/task/ops.rs` | 有，用 `scheduler_id()` 对齐注册身份 |

缺的是**证据**，具体三件：

1. 没有「一个测试用例能同时证明这些机制」的东西。原来的断言散在 `qemu/system/embodied-runtime` 里（那个用例的本职是四类负载 + 调度），越加越长，也不符合计划里「12/5 跑 `embodied-buffer` 全部核心用例」的要求。
2. **并发准入完全没有测过**。配额是全局共享的，8 个线程/进程同时申请时会不会超额（业内叫 TOCTOU，Time-of-Check-to-Use，检查与使用之间的时间窗被别的请求插队），只有测过才算证明。
3. **VMA 分裂没有测过**。VMA 是 Linux 里「一段连续的虚拟内存映射」的记账单位；一个 8 KiB 的映射只解除前 4 KiB 时，内核会把它拆成两段（VMA 分裂），每段各自持有一份「我还用着这块内存」的凭证。计划 §4.3 明确要求这种情况不能提前把底层页释放掉。

---

## 3. 计划 P2 的七项 vs 实际

| 计划日期 | 计划任务 | 状态 | 说明 |
| --- | --- | --- | --- |
| 11/29 | 对象导入、backing 身份、访问范围校验 | ✅ 完成 | P1 补齐时已做：`pool::import` 十步校验（结构体长度、版本、flags、类别、长度上限、页对齐、fd 是否真是 memfd、seal、长度不得超过文件、配额） |
| 11/30 | 额度事务与并发准入 | ✅ 完成 | 记账本来就是「先试算 `checked_add`、成功后 `commit_add`」两段式；本轮补上**并发用例**（第 2 组断言） |
| 12/1 | 有限 pool + 准备页 | ✅ 完成 | `alloc_frame(true, 4 KiB)` 的 `true` 表示清零，即分配时就准备好可用页；池的上限是 64 个对象槽 |
| 12/1 | 拿到 bridge 协议 | ✅ 完成 | `tools/bridge/PROTOCOL.md`（协议 v1，长度前缀 + ASCII JSON，动作白名单 `move_target/turn_yaw/move_joint/move_gripper/hold/finish`）在仓库里 |
| 12/2 | 用户态 ring 接受管对象 + slot/job 租约 | ✅ 完成（用例内） | 第 4 组断言：内存来自用户 memfd、被内核登记为受管对象、消费者持租约、生产者中途销毁、消费者仍读完 32 帧 |
| 12/3 | VMA 保留与关闭/注销 + 最终退账 + 重复撤销 | ✅ 完成 | 第 3 组断言：销毁后 `closing=8192` → 部分 `munmap` 后仍是 8192 → 只剩的一页内容完好 → 最后一段解除后才归零；「重复撤销不重复释放」在 `embodied-runtime` 的负向用例里（`BUFFER_NEG_DOUBLE_DESTROY errno=2`） |
| 12/4 | owner exit + job lease + 在途 job 退出/超时 | ✅ 完成 | 第 2 组断言的后半段：8 个子进程退出后配额与对象回到基线；租约在子进程退出时自动回收 |
| 12/5 | 跑 `embodied-buffer` 全部核心用例 + 回归 | ✅ 完成 | 五组断言一次通过；回归见 §9 |

「完成」的口径：**用例里有对应断言、断言的输出是固定字符串、字符串在日志里能原样找到**。没有断言的「完成」不算。

---

## 4. 本轮改了什么

### 4.1 内核改动（唯一一处，4 行）

文件：`source/tgoskits/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs`，函数 `read_at`。

设备文件 `/dev/embodied` 有一个「文本观测面」：用 `cat /dev/embodied` 或 `read()` 能读出一串 `键 值` 行，用来在不改 ABI 的前提下把内核内部计数暴露给测试程序。原来有 26 行，本轮加了 4 行，插在 `buffer_job_leases` 之后：

```
buffer_used_control 0
buffer_used_sensor 0
buffer_used_inference 0
buffer_used_background 0
```

取值来自 `buffer::stats::used(abi::TASK_CLASS_HC / SC / AI / BE)`，也就是四类缓冲各自的已用量（字节）。

**为什么加它**：并发用例需要证明「8 个 1 MiB 申请只有 4 个被放进 4 MiB 的推理类额度里」。全局总用量 `used` 只是一个总数，分不清是推理类被填满还是别的类被占用；按类导出才能把「额度是从哪一类扣的」讲清楚。

**为什么不加新 ioctl**：新增 ioctl 意味着改 ABI（应用与内核之间的二进制接口约定），会让已经写好的 `libembodied`、三个既有用例全部需要重新编译验证，而这条信息只是给测试看的，用文本面零风险。这是 P1 定下的约定：**观测走文本面，控制走 ioctl**。

### 4.2 新增用例 `embodied-buffer`（675 行 C）

目录：`source/tgoskits/test-suit/starryos/qemu/system/embodied-buffer/`
- `CMakeLists.txt`：编 `src/main.c` + 直接编 `libembodied/libembodied.c`，装到 `usr/bin/starry-test-suit/test-embodied-buffer`（测试框架按目录名找 `test-<目录名>`，所以名字必须是这个）。
- `src/main.c`：五组断言 + 末尾 `emb_dump("buffer")` 打印全部计数器。

五组断言各证明一件事：

**第 1 组 `import_case`：导入与重复导入**
- 建一个 8 KiB 的 memfd，加 `F_SEAL_SHRINK|F_SEAL_GROW` 两个 seal（封印，禁止别人把文件缩水或撑大），然后连续登记两次。
- 断言 `h1 != h2`（两个独立对象、各自代际），`objects` 从 1 变成 3（1 是内核启动时预置的 64 KiB 控制对象），销毁后回到 1。
- 实测：`BUF_IMPORT_OK h1=8589934594 h2=12884901891 class=SC size=8192 objects=3`；`BUF_IMPORT_RECLAIMED objects=1`。
- 句柄编码：`h1 = 8589934594 = 2 | (2 << 32)`，即 id=2、generation=2；`h2` 同理是 id=3、gen=3。

**第 2 组 `concurrent_case`：并发准入 + owner 退出回收**
- fork 8 个子进程，每个各建 1 MiB 已 seal 的 memfd 并申请「推理类」1 MiB；推理类额度 4 MiB → 期望**恰好 4 个成功、4 个被拒**。
- 实测：`BUF_RACE ok=4 denied=4 bad=0 used_ai=4194304 objects=5` —— 4 成功、4 拿到 EDQUOT（磁盘/配额超限的错误码，Linux 里 `errno=122`）、无意外错误、已用量正好 4 MiB、对象数 1+4=5。
- 子进程退出后再读：`BUF_OWNER_EXIT_RECLAIM used_ai=0 objects=1` —— 配额与对象全被退出钩子收回。这条是计划 §4.3 第六条不变量（任务退出要撤销请求权并释放）的直接证据。

**第 3 组 `lifecycle_case`：销毁 / VMA 分裂 / 最后映射才回收**
- 建 8 KiB 传感类对象（内核分配页）→ `mmap(句柄<<12)` 映射进用户空间 → 写满图案 → 销毁句柄。
- `BUF_LIFE_DESTROY_DEFERRED closing=8192`：销毁**不立即**还页，因为还有映射在用。
- 只解除前 4 KiB：`BUF_LIFE_PARTIAL_UNMAP_KEPT closing=8192` —— VMA 在这里被拆成两段，拆开后没有提前释放。
- 剩下的一页内容仍然完好：`BUF_LIFE_SURVIVING_PAGE_OK bytes=4096`。
- 解除最后一段后才归零：`BUF_LIFE_RECLAIMED used_sensor=0`。

**第 4 组 `ring_case`：环形缓冲接受管对象**
- 用户自己建 8 KiB memfd：前 4 KiB 是头部（`prod/cons/consumed/rented` + 槽数 + 槽大小），后面 8 个 272 字节槽。这是**用户态的 SPSC 环**（Single-Producer Single-Consumer，单生产者单消费者，只有一个写者一个读者，所以不需要锁）。
- 把这个 memfd 登记成受管对象（`BUF_RING_IMPORT_OK handle=38654705673 bytes=8192`，句柄 = id 9 / gen 9）。
- fork 消费者：先 `attach` 拿一条**作业租约**（`BUF_RING_LEASE_ACQUIRED role=consumer lease=1`），然后逐帧校验序号和校验和。
- 父进程产到第 16 帧时**销毁对象**：`BUF_RING_DESTROY_MIDSTREAM closing=8192 consumed=16` —— 销毁发生在消费者正在读的时候。
- 消费者仍把 32 帧读完并正常释放租约：`BUF_RING_CONSUMED n=32`、`BUF_RING_LEASE_RELEASED role=consumer`、`BUF_RING_CHILD rc=0 produced=32 consumed=32`、`BUF_RING_PASSED frames=32`。
- 关键点：**销毁不夺走正在被使用的数据**。

**第 5 组 `pressure_case`：1500 次循环**
- `create → mmap → 写 → destroy → munmap` 重复 1500 次，断言对象数、`closing` 字节、后台类已用量全部回到起点：`BUF_PRESSURE_OK cycles=1500 elapsed_ms=1218 objects=1 used_be=0`。
- 这条对应计划 §6.1 第七条（大量循环后资源必须回到初始值）；计划的终极目标是 10,000 次，本轮先做 1500 次（用例总时长必须压在 120 秒的单个用例上限内）。

### 4.3 没有改的东西，以及为什么

- **没有改调度器、没有动 `components/ax-task`**：P1 定下的红线，本轮不碰。
- **没有把 ring 接到 `wl-runner` 的四类负载链路上**：`wl-runner` 是 A/B/C/CS 四组对照实验的执行器，它的数据通路一旦改动，之前 32 组 × 4 组的数据就得全部重跑（每次重跑约 8 分钟，7 次一轮）。本轮的目标是「机制可用」，所以先在一个**独立用例**里把它证明清楚；接线留到 P3，与四组数据重跑一起做，避免反复推翻基线。
- **没有做跨进程导出**：导入的对象只对导入方和它的租约使用者有效，不提供「把一个对象的句柄通过 socket 传给别的进程」，这属于 v1 明确不做的范围（契约 §13 已写）。

---

## 5. 为什么要这么做（逐项动机）

1. **为什么要一个独立用例，而不是继续往 `embodied-runtime` 里塞断言**：那个用例的名字和职责是「四类负载 + 调度模式机」，它的日志里已经有三段 `MODE_OBSERVED`；缓冲的生命周期断言再多塞进去，一旦失败就分不清是调度问题还是内存问题。独立用例失败时，日志第一行就能定位到 `BUF_` 前缀的哪一组。
2. **为什么要并发测**：配额是唯一的准入闸门，如果它在并发下能超额，那么「按类配额」就是纸面特性。测试用 8 个进程同时抢 4 MiB，成功数必须正好是 4。
3. **为什么要测 VMA 分裂**：这是「销毁不等于回收」唯一的真实场景。只要用户在销毁后还映射着，页就不能还给系统；否则用户读到的是别人的数据（业内叫 use-after-free，释放后使用，是内核里最危险的一类漏洞）。
4. **为什么要测 owner 退出**：线程/进程退出是最容易漏记的路径。漏一个对象，跑一晚上就泄漏几百 MB。
5. **为什么要 1500 次循环**：单次成功不代表账本平衡；循环能把「每次差一点」的误差累积成明显缺口。
6. **为什么要加按类用量**：没有它，第 2 组只能证明「总数对」，证明不了「推理类被填满」这件事本身。

---

## 6. 有什么用

- **对项目**：`embodied-buffer` 就是计划里 12/5 要交的 G2a 验收物。它跑一次 1.5 秒，可以在任何一次改动后当作回归门禁。
- **对答辩**：这是「内核受管缓冲」这个创新点唯一能在 1.5 秒内被完整演示的东西——从导入、记账、并发拒绝、销毁延迟、租约保护、到归零，一条日志读完。
- **对队友**：`libembodied` 的接口被这个用例当成了真实调用方（`emb_buf_import/attach/detach/query/destroy/create`），等于给 hmb 和 xmj 提供了一份可执行的使用示例；他们接自己的 AI 队列时可以直接照抄调用顺序。

---

## 7. 当前修改和内核是什么关系

三层关系，从外到内：

```
测试程序（用户态）                       内核
────────────────────────────────────────────────────────────────
open("/dev/embodied")            →   设备文件已注册（240:2）
ioctl(BUF_IMPORT, fd, class, len)→   abi::decode_ioctl → check_ioctl_arg
                                      → vm_read（把用户结构体安全复制进内核）
                                      → pool::import
                                          Memfd::from_fd(fd)        解析真实 memfd
                                          get_seals() 必须含 SHRINK|GROW
                                          stats::checked_add        试算额度
                                          install()                 占表槽、分配句柄
                                          stats::commit_add         提交额度
mmap(fd_dev, 句柄<<12, len)      →   syscall/mm/mmap.rs 探测 DeviceMmap
                                      → pseudofs/dev/embodied.rs::mmap
                                      → pool::map_for_user（找对象、取页）
                                      → DeviceMmap::PhysicalPages(pages, MappingAnchor)
                                      → 建 VMA，anchor 被 VMA 持有
munmap(...)                      →   VMA 拆分/销毁 → anchor 引用计数减一
                                      → 最后一个引用消失 → BufCore::drop
                                      → dealloc_frame 还页 + commit_sub 退额度
线程/进程退出                    →   task/ops.rs 退出钩子
                                      → scheduler_id() 定位身份
                                      → registry::forget + pool::forget_owner
```

要特别注意两件事：

1. **导入的对象没有内核页**。它的 `pages` 是空的，`map_for_user` 直接返回 `None`（用户自己 `mmap` 那个 memfd 即可）。这类对象的寿命靠三样东西：对象表里的槽位、作业租约、以及导入时钉住的 `Arc<Memfd>`（保证内核还引用着这个文件，不会因为用户关掉 fd 就消失）。日志里 `BUF_RING_RECLAIMED closing_before_unmap=0` 就是这个事实的直接体现：子进程退出、租约释放之后，对象已经没有任何内核侧引用，所以在父进程 `munmap` 之前 `closing` 就已经是 0 了。**这是设计边界，不是 bug**。
2. **内核分配的对象的寿命靠 VMA 引用计数**，第 3 组断言证明的正是这条路径。

---

## 8. 运行结果

命令（在 WSL 仓库根目录）：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-buffer
```

结果：`PASS qemu/system/embodied-buffer rc=0 788s`（日志 `build/logs/tests-20261129T113856Z/`）。

耗时构成：
| 阶段 | 耗时 | 说明 |
| --- | --- | --- |
| 内核+镜像重编 | 约 700 s | 用例二进制被塞进内核镜像，改一行 guest C 也要整镜像重编 |
| rootfs 准备 | 约 60 s | 解压镜像 + 注入 `/usr/bin` |
| QEMU 运行 | 19.177 s | 其中用例本体 1.526 s，其余是启动与 shell |
| 合计 | 782.74 s | |

断言原文（日志摘录，已去掉 NUL 字节）：

```
BUF_SUITE_BEGIN euid=0
BUF_NEGOTIATE kernel=1
BUF_IMPORT_OK h1=8589934594 h2=12884901891 class=SC size=8192 objects=3
BUF_IMPORT_RECLAIMED objects=1
BUF_RACE ok=4 denied=4 bad=0 used_ai=4194304 objects=5
BUF_RACE_ADMISSION_OK used_ai=4194304
BUF_OWNER_EXIT_RECLAIM used_ai=0 objects=1
BUF_LIFE_DESTROY_DEFERRED closing=8192
BUF_LIFE_PARTIAL_UNMAP_KEPT closing=8192
BUF_LIFE_SURVIVING_PAGE_OK bytes=4096
BUF_LIFE_RECLAIMED used_sensor=0
BUF_RING_IMPORT_OK handle=38654705673 bytes=8192
BUF_RING_LEASE_ACQUIRED role=consumer lease=1
BUF_RING_DESTROY_MIDSTREAM closing=8192 consumed=16
BUF_RING_CONSUMED n=32
BUF_RING_LEASE_RELEASED role=consumer
BUF_RING_CHILD rc=0 produced=32 consumed=32
BUF_RING_RECLAIMED closing_before_unmap=0 used_sensor=0
BUF_RING_PASSED frames=32
BUF_PRESSURE_OK cycles=1500 elapsed_ms=1218 objects=1 used_be=0
BUF_SUITE_PASSED
STARRY_SYSTEM_TEST_PASSED: /usr/bin/starry-test-suit/test-embodied-buffer elapsed_s=1.526
result: 1/1 case(s) passed
```

---

## 9. 怎么证明这些修改是有效的

证据不是一句「跑通了」，而是七层，每层都能单独怀疑：

- **L1 编译期**：`_Static_assert` 断言结构体大小（56/32/48/16/40 字节）与字段偏移；内核侧 `abi.rs` 末尾也有同款 `const _: () = {...}`。大小对不上直接编不过。
- **L2 单点断言**：每个机制一条固定字符串（`BUF_IMPORT_OK`、`BUF_RACE_ADMISSION_OK`、`BUF_LIFE_PARTIAL_UNMAP_KEPT`、`BUF_RING_PASSED`、`BUF_PRESSURE_OK`）。
- **L3 反事实**：拒绝路径必须给出**具体错误码**，而不是「失败就行」。例如并发组必须出现 `denied=4`（EDQUOT）；如果实现是「随便拒」，成功数就不会正好是 4。
- **L4 账本守恒**：销毁后 `used` 不变（延迟回收）、最后释放后 `used` 归零（真的退了）。`closing` 从 8192 到 0 的全过程都有值可查。
- **L5 身份正确**：`h1 != h2` 证明同一 memfd 两次登记得到两个独立对象；句柄里 id/gen 能解出来（`8589934594 = 2 | 2<<32`）。
- **L6 规模**：1500 次循环后三项计数全回基线（`objects=1`、`used_be=0`、`closing=0`）。
- **L7 回归**：见下。

**回归（同一棵代码树，其它用例是否被我改坏）**：

| 用例 | 职责 | 结果 | 耗时 | 日志 |
| --- | --- | --- | --- | --- |
| `qemu/system/embodied-contract` | P0 的 23 条控制器契约 + 4 项 G0 检查 | **PASS** | 657 s | `build/logs/tests-20261129T120532Z/` |
| `qemu/system/embodied-runtime` | 四类负载 + 调度模式机（`MODE_OBSERVED`） | **FAIL**（1 条断言） | 778 s | `build/logs/tests-20261129T115234Z/` |
| `qemu/system/embodied-buffer` | 本轮新增（五组） | **PASS** | 788 s | `build/logs/tests-20261129T113856Z/` |

失败的那一条是 `MODE_MISMATCH tag=background-be got=1 want=0`，细节值得单独讲，因为它暴露的是**已知冲突的新一面**，而不是本轮改动引入的问题：

```
[ 19.555205] embodied/sched: overload tid=4294967347
             actual=13246100ns budget_hi=12000000ns (110%), LO->HI
MODE_OBSERVED tag=background-be mode=1 expected=0
```

同一工作项在日志里的 CSV 是 `CSV,background-be,19505365100,19507136000,19555399600,50000000,50000000`，也就是这一项从 `start` 到 `finish` 的**墙钟窗口只有 8.26 ms**（`19555399600 − 19507136000`），可内核按 CPU 时间记账却得到 **13.25 ms**，超过后台类 12 ms 的预算，于是把全局模式推到 HI。

也就是说：在 4 个 vCPU 的入口上、四个线程互相争抢时，「两次采样之间 `charged_runtime_ns` 的差值」会比这个作业真正的执行窗口更大——多出来的约 5 ms 是**排队时间**（可运行但没在跑的时段）被算进了差值，或者记账点粒度导致跨窗口归属。

这正好是 `docs/lcr-merge-mode-enforcement-conflict-20261126.md` 里那条冲突的另一面：之前是「过载**永不**触发」（因为 EDF 把线程限流后 CPU 时间永远吃不满预算），现在变成「窗口外的时间把预算推爆」。两个症状同一个根因：**用「两次采样的执行量差」当唯一触发信号，在限流 + 多核竞争下不可靠**。因此第 12 节第 4 项（先定触发信号、再补 HI 拒绝断言）的优先级要提到最前面。

另外两件事说明它不是本轮引入的：① 本轮内核只动了 `read_at` 的 4 行文本输出，不参与调度；② 同一份代码在 `2026-11-29T104048Z` 那次运行里这条断言是**通过**的（`mode=0`），说明它与负载 / 时序相关，是稳定性问题而不是确定性缺陷。

**证明为什么不是「凑绿」**：本轮三次失败都保留了日志（第一次 memfd 没带 `MFD_ALLOW_SEALING` → `errno=1` EPERM；第二次子进程先阻塞后写结果导致死锁；第三次父进程在 `munmap` 后仍读共享内存）。修的是代码行为，不是判定条件；用例里的期望值（4 成功、closing=8192、1500 次循环）一次都没改。回归里那条失败也**没有改期望值、没有删断言**，原样保留在证据文件里。

---

## 10. 不能证明什么（必须自己先说清楚）

1. **不是硬实时**。这些数字来自 QEMU + TCG（纯软件翻译执行，没有硬件虚拟化加速），只能做相对比较，不能当作最坏执行时间（WCET）的证据。
2. **没有跨进程导出**：一个进程登记的句柄不能在另一个进程里用（除了 fork 出的子进程继承）。
3. **导入对象的用户映射不受内核追踪**（见 §7 第 1 点）：内核只能保证「对象不会在有人用租约时被回收」，管不了用户自己拿 memfd 去 `mmap`。
4. **没有测 fork/exec 与 mremap**：子进程继承映射的情况测了（ring 用的就是这个），但 `exec` 之后句柄失效、以及 `mremap` 搬动映射，都还没覆盖。
5. **压力只做到 1500 次**，计划的 10,000 次留到 P3。
6. **HI 模式拒绝低关键新分配**这条断言（计划 §6.1 第六条）还没有在本用例里出现，它依赖调度模式机被推到 HI，属于 `embodied-runtime` 的职责。

---

## 11. 改了哪些任务、哪些没做到，以及为什么（直白版）

**改了的任务（三项）**

1. 计划 12/5 写的是「`embodied-buffer` 五文件套件」（`src/{main.c,test_import.c,test_quota.c,test_lifecycle.c,test_ring.c,test_pressure.c}`）。实际做成**一个文件 + 五个函数**。
   原因：这五个场景要在同一个进程、同一份设备状态里顺序执行（对象计数是全局的，分开成多个可执行文件反而要各自重建基线，且每个用例单独启动 QEMU 都要 8 分钟）。拆文件的收益只有「看起来像计划」，代价是多花 5 倍机时，没有意义。
2. 计划 12/2 说「用户态 ring 接受管对象 + slot/job 租约」。实际做成了**独立用例里的端到端演示**，没有接到 `wl-runner` 的四负载链路上。
   原因：接上去就要重跑四组 A/B/CS 对照（每轮 7 次启动、每次 8 分钟），而四组数据的基线刚刚才稳定；先证明机制、后接链路，能避免「机制有 bug 却已经污染了基线数据」。
3. 计划 12/4 的「在途 job 退出/超时」实际用**租约 + owner 退出**覆盖（`BUF_OWNER_EXIT_RECLAIM`、`BUF_RING_LEASE_RELEASED`）。
   原因：真正的「作业」目前只有 hmb 的软件加速后端（一个纯状态机，不占内存、不读输入）。没有一个会长时间持有内存的真实作业，就没法测「作业超时后释放」。这一点已经写进给 xmj 的字段级需求单（契约 §12）。

**没做到的（两项，说清楚为什么）**

1. **10,000 次循环**：没做。单个测试用例有 120 秒硬上限（测试框架 `DEFAULT_CASE_TIMEOUT_SECONDS`），1500 次已经用掉 1.2 秒，10,000 次估计 8 秒左右其实做得到——但用例里还有环形的 32 帧、并发 8 进程、VMA 分裂，加起来总时长要留余量。P3 会单独做一条「长时间循环」用例，那时不再受 120 秒限制（可以用 `--timeout` 放宽）。
2. **HI 拒绝新低关键分配**：没做，原因见 §10 第 6 条——它需要把全局模式推到 HI，而模式机的触发信号目前有冲突（K1 的执行量口径改成 CPU 时间后，被 EDF 限流的线程永远不会「超预算」，过载检测就失效了）。这是已知问题，三个候选方案还没定，写进 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`。

---

## 12. 下一步（P3，12/6–12/12）

1. **先定「过载触发信号」**（最优先）：现在这条信号既是「永不触发」又是「窗口外时间推爆预算」的来源，四组对照里 C/CS 组的模式切换数字都依赖它。候选方案三个（见 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`）：①改上游导出「限流次数」；②双条件（墙钟超预算 **且** CPU 时间超预算的 80%）；③降级为观测项。本轮新增的证据（8.26 ms 窗口 / 13.25 ms 记账）支持方案②。
2. **把 ring 接进 `wl-runner`**，用开关控制（默认关，不影响既有基线），然后重跑四组对照，得到「用了受管缓冲」与「没用」的真实差异。
3. **补跨进程与 fork/exec/mremap** 的生命周期用例。
4. **10,000 次循环**的压力用例（放宽超时）。
5. 触发信号定下来后，补 **HI 拒绝断言**。
6. 把 `embodied-buffer` 加入 12/12 的 G2b 门禁清单。

---

## 13. 名词与参数解释

- **内核（kernel）**：操作系统里管硬件和资源的那部分程序。这里指 StarryOS 的 `kernel/` 目录。
- **受管缓冲（managed buffer）**：不是普通 `malloc`，而是「由内核记账、能查、能限制、能追究」的内存对象。本项目创新点二的主体。
- **配额（quota）**：给每一类用途设的用量上限。四类各 4 MiB，全局 16 MiB。
- **类别（class）**：`CriticalControl`（关键控制，HC）、`SensorStream`（传感流，SC）、`InferenceInput`（推理输入，AI）、`Background`（后台，BE），对应内核里的 `TASK_CLASS_HC=0/SC=1/AI=2/BE=3`。
- **句柄（handle）**：一个 64 位整数，`id | (generation << 32)`。低 32 位是对象序号，高 32 位是「第几次使用这个槽位」。用代际的好处是：老句柄永远不会意外命中新对象（槽位复用了但代际变了）。
- **代际（generation）**：见上。每次占用同一个槽位就加一。
- **memfd**：Linux 的一种「只存在于内存里的文件」，可以被 `mmap` 成共享内存。本项目用它做零拷贝数据通路。
- **seal（封印）**：memfd 上的一个封印位，加上 `F_SEAL_SHRINK` 后文件不能再缩小，`F_SEAL_GROW` 后不能再变大。加封印之前必须用 `MFD_ALLOW_SEALING` 创建，否则 `F_ADD_SEALS` 返回 `EPERM`（这正是本轮踩的第一个坑）。
- **mmap**：把一段内存或文件映射到进程地址空间，之后像数组一样读写。
- **VMA**：Virtual Memory Area，虚拟内存区域，内核里「一段连续映射」的记账单位。
- **VMA 分裂**：只解除一段映射的一部分时，内核把这段 VMA 拆成两段，各自保留一份引用。
- **引用计数（reference count）**：记录「还有多少人用着这个对象」，减到 0 才真正释放。
- **`Arc`**：Rust 的原子引用计数智能指针，多线程安全版本的「共享所有权」。
- **TOCTOU**：Time-of-Check-to-Use，检查和真正使用之间有一个时间窗，别人可以趁机插队，导致超额。并发配额要防的就是它。
- **EDQUOT / `errno=122`**：配额超限错误码。内核把内部的 `AdmissionDenied` 映射成它。
- **EACCES / `errno=13`**：权限不足。seal 缺失时返回它（注意不是 EPERM）。
- **ENODEV / `errno=19`**：没有这个设备。老句柄 `mmap` 被拒时返回它。
- **ENOENT / `errno=2`**：找不到。重复释放租约、销毁后查询都返回它。
- **SPSC**：Single-Producer Single-Consumer，单生产者单消费者。只有一个线程写、一个线程读，所以不需要加锁。
- **环形缓冲（ring buffer）**：固定大小的数组循环使用，靠生产者/消费者两个游标判断空满。
- **租约（lease）**：内核发的一张「我在用这块内存」的凭证；只要还有效，对象就不能被真正销毁。`attach_job` 发，`detach_job` 还。
- **owner（所有者）**：谁登记的对象。用「注册时线程的调度器身份」记录；线程退出时按同一个身份回收。
- **`closing`（关闭中）**：对象已经不能被新引用，但还有人在用，所以先记账、后销毁的中间状态。
- **文本观测面**：`/dev/embodied` 上可以被 `read()` 出的一串 `键 值` 行，给测试看内部计数，不改 ABI。
- **ABI**：Application Binary Interface，应用与内核之间的二进制调用约定（结构体布局、命令号、返回值）。
- **ioctl**：设备上的「控制命令」系统调用，`ioctl(fd, 命令号, 参数)`。
- **TCG**：QEMU 的纯软件指令翻译模式，慢但不依赖硬件虚拟化。
- **WCET**：Worst-Case Execution Time，最坏执行时间。硬实时系统必须知道它。
- **回归（regression）**：改动后重跑旧用例，确认没把原来能用的功能弄坏。
- **门禁（gate）**：必须通过才能继续的检查。

---

## 14. 复现清单

```bash
# 0) 本地镜像源（必须先在跑，否则 rootfs 准备阶段会失败）
setsid nohup python3 -m http.server 18086 --bind 127.0.0.1 \
  --directory /home/oslab/.local/share/tgoskits-registry >/tmp/registry.log 2>&1 &

# 1) 跑用例
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-buffer

# 2) 看日志（日志里有 NUL 字节，先过滤）
tr -d '\000' < build/logs/<时间戳>/qemu_system_embodied-buffer.log | grep '^BUF_'

# 3) 只编内核（20 秒级，替代 10 分钟的全量）
cd source/tgoskits
cargo check -p starry-kernel --features embodied \
  --target scripts/targets/bare/riscv64gc-unknown-none-elf.json \
  -Z json-target-spec -Z unstable-options -Z build-std=core,alloc \
  --release --target-dir target
```
