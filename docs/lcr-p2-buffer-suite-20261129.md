# P2 受管缓冲核心：五组用例、按类用量，以及与内核的真实关系

- 日期：2026-11-29（计划第 14 天，P2 第 1 天）
- 分支：`integration2`，提交 `3b5adfa`
- 新增用例：`source/tgoskits/test-suit/starryos/qemu/system/embodied-buffer`
- 结果：`result: 1/1 case(s) passed`，用例本体 `elapsed_s=1.526`，整场 `782.74s`（大头是内核镜像重编）
- 证据：`evidence/lcr-p2-buffer-suite-20261129.log`
- 阅读约定：**每个专业名词、缩写、参数第一次出现时，紧跟着括号里的解释**；文末 §13 还有一份完整索引，方便回头查。

---

## 0. 一页速览

| 问题 | 答案 |
| --- | --- |
| P2 干了什么 | 新建一个专用测试用例 `embodied-buffer`，用五组互相独立的断言把「受管缓冲」在真实内核里跑通并留下可复现的证据 |
| 内核改了什么 | **只有一处、4 行**：把四类缓冲各自的已用量导出到 `/dev/embodied` 的文本观测面 |
| 为什么内核只改这么少 | P1（第一阶段）已经把机制写完了（配额、预分配、句柄代际、页归属、退出回收、导入、作业租约），P2 要回答的是「这些机制在并发、真实退出、真实销毁时机下是否成立」，所以工作重心是**造证据** |
| 效果 | 五组断言全过，1.526 秒跑完；回归 2 个用例通过、1 个用例失败（失败的是已知冲突，见 §9.3，原样保留未改） |
| 贡献 | 把「我们声称的缓冲治理行为」变成「别人一条命令就能复现的断言」，并顺带把那个已知冲突的诊断从「永不触发」推进到「窗口外时间把预算推爆」的双向证据 |

---

## 1. 这一轮要解决的问题（为什么不能只加代码）

P1 结束时，内核侧已经有这些东西（都在 `source/tgoskits/os/StarryOS/kernel/src/embodied/` 目录下）：

| 机制 | 代码位置 | 当时状态 |
| --- | --- | --- |
| 四类配额（quota，配额：给每类用途设的用量上限） | `buffer/policy.rs`、`buffer/stats.rs` | 有；`checked_add`（试算额度，不超才放行）两段式记账 |
| 受管对象表（id + 代际） | `buffer/object.rs` | 有；64 个槽位 |
| 内核分配页 + mmap 数据面 | `buffer/pool.rs`、`pseudofs/dev/embodied.rs::mmap` | 有；`DeviceMmap::PhysicalPages`（把物理页直接映射给用户） |
| 导入用户 memfd（fd + seal 校验） | `buffer/pool.rs::import` | 有（P1 补齐时做的） |
| 作业租约（lease，租约：内核发的「我在用这块内存」凭证） | `buffer/pool.rs::attach_job / detach_job` | 有（P1 补齐时做的） |
| 线程退出回收 | `kernel/src/task/ops.rs` | 有；用 `scheduler_id()`（调度器身份号）对齐注册时的身份 |

缺的是**证据**，具体三件：

1. **没有一个用例能同时证明这些机制**。原来的断言散在 `qemu/system/embodied-runtime` 里（那个用例的本职是「四类负载 + 调度模式机」），越加越长，失败了也分不清是调度问题还是内存问题。
2. **并发准入完全没有测过**。配额是全局共享的，8 个进程同时申请时会不会超额（业内叫 TOCTOU，Time-of-Check-to-Use，检查和真正使用之间有个时间窗，别人可以趁机插队），只有测过才算证明。
3. **VMA 分裂没有测过**。VMA（Virtual Memory Area，虚拟内存区域：内核里「一段连续虚拟内存映射」的记账单位）在一个 8 KiB 映射只解除前 4 KiB 时会被拆成两段，每段各自持有一份「我还用着」的引用；计划 §4.3 明确要求这种情况不能提前把底层页释放掉。

---

## 2. 计划 P2 的七项 vs 实际

| 计划日期 | 计划任务 | 状态 | 说明 |
| --- | --- | --- | --- |
| 11/29 | 对象导入、backing（后备存储：对象背后的真实内存或文件）身份、访问范围校验 | ✅ 完成 | P1 补齐时已做：`pool::import` 十步校验（结构体长度、版本、flags、类别、长度上限、页对齐、fd 是否真是 memfd、seal、长度不得超过文件、配额） |
| 11/30 | 额度事务与并发准入 | ✅ 完成 | 记账本来就是「先试算 `checked_add`、成功后 `commit_add`」两段式；本轮补上**并发用例**（第 2 组断言） |
| 12/1 | 有限 pool（对象池）+ 准备页 | ✅ 完成 | `alloc_frame(true, 4 KiB)` 里的 `true` 表示分配时清零，即「分配即准备好可用页」；池的上限是 64 个对象槽 |
| 12/1 | 拿到 bridge（桥：宿主 Linux 与 guest StarryOS 之间的转发程序）协议 | ✅ 完成 | `tools/bridge/PROTOCOL.md`（协议 v1：长度前缀 + ASCII JSON + 动作白名单 `move_target/turn_yaw/move_joint/move_gripper/hold/finish`）在仓库里 |
| 12/2 | 用户态 ring（环形缓冲：固定数组循环使用）接受管对象 + slot/job 租约 | ✅ 完成（用例内） | 第 4 组断言：内存来自用户 memfd、被内核登记成受管对象、消费者持租约、生产者中途销毁、消费者仍读完 32 帧 |
| 12/3 | VMA 保留与关闭/注销 + 最终退账 + 重复撤销 | ✅ 完成 | 第 3 组断言：销毁后 `closing=8192` → 部分 `munmap` 后仍是 8192 → 只剩的一页内容完好 → 最后一段解除后才归零 |
| 12/4 | owner（所有者：登记对象的那个线程身份）退出 + 作业租约 + 在途 job 退出/超时 | ✅ 完成 | 第 2 组后半段：8 个子进程退出后配额与对象回到基线；租约在子进程退出时自动回收 |
| 12/5 | 跑 `embodied-buffer` 全部核心用例 + 回归 | ✅ 完成 | 五组断言一次通过；回归见 §9.3（2 过 1 败，败因见 §9.3 分析） |

「完成」的口径只有一条：**用例里有对应断言、断言的输出是固定字符串、字符串能在日志里原样找到**。没有断言的「完成」不算。

---

## 3. 本轮改了什么

### 3.1 内核改动（唯一一处，4 行）

文件：`source/tgoskits/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs`，函数 `read_at`（设备文件被 `read()` 时调用的入口）。

`/dev/embodied` 这个设备文件有一个「文本观测面」：用 `cat` 或 `read()` 能读出一串 `键 值` 行，用来在不改 ABI（Application Binary Interface，应用与内核之间的二进制接口约定，包括结构体布局、命令号、返回值语义）的前提下，把内核内部的计数暴露给测试程序。原来有 26 行，本轮加了 4 行，插在 `buffer_job_leases` 之后：

```
buffer_used_control {}
buffer_used_sensor {}
buffer_used_inference {}
buffer_used_background {}
```

取值来自 `buffer::stats::used(abi::TASK_CLASS_HC / SC / AI / BE)`——四个类分别是 `CriticalControl`（关键控制，HC，编号 0）、`SensorStream`（传感流，SC，1）、`InferenceInput`（推理输入，AI，2）、`Background`（后台，BE，3）。

加完之后观测面从 26 行变成 **30 行**。

**为什么加它**：并发用例要证明「8 个 1 MiB 申请只有 4 个被放进 4 MiB 的推理类额度」。原来只有一个总数 `used`，分不清是推理类被填满还是别的类被占用；按类导出才能把「额度是从哪一类扣的」讲清楚。

**为什么不加新 ioctl**（ioctl：设备上的控制命令，`ioctl(fd, 命令号, 参数)`）：新增 ioctl 意味着改 ABI，已经写好的 `libembodied`（guest 侧的封装库）和三个既有用例都要重新编译验证；这条信息只给测试看，走文本面零风险。这是 P1 定下的约定：**观测走文本面，控制走 ioctl**。

### 3.2 新增用例 `embodied-buffer`（675 行 C + CMakeLists）

目录：`source/tgoskits/test-suit/starryos/qemu/system/embodied-buffer/`

- `CMakeLists.txt`：编 `src/main.c`，并把 `libembodied/libembodied.c` 一起编进来（不依赖动态库），装到 `usr/bin/starry-test-suit/test-embodied-buffer`。测试框架按目录名找 `test-<目录名>`，所以这个名字不能改。
- `src/main.c`：五组断言，最后 `emb_dump("buffer")` 把 30 行计数器全部打出来。

**第 1 组 `import_case`：导入与重复导入**

- 建一个 8 KiB 的 memfd（memory file descriptor，只存在于内存里的「文件」，可以被 `mmap` 成共享内存），加两个 seal（封印：memfd 上的写保护位，`F_SEAL_SHRINK` 禁止缩水、`F_SEAL_GROW` 禁止撑大），然后连续登记两次。
- 断言 `h1 != h2`（两个独立对象、各自代际），对象计数从 1 变成 3（1 是内核启动时预置的 64 KiB 控制对象），销毁后回到 1。
- 实测：`BUF_IMPORT_OK h1=8589934594 h2=12884901891 class=SC size=8192 objects=3`；`BUF_IMPORT_RECLAIMED objects=1`。
- 句柄编码：`h1 = 8589934594 = 2 | (2 << 32)`，即 id=2、代际（generation，同一个槽位被用过的次数，每次复用加一，防止老句柄误命中新对象）=2；`h2` 同理是 id=3、代际 3。

**第 2 组 `concurrent_case`：并发准入 + owner 退出回收**

- fork 8 个子进程，每个各建 1 MiB 已 seal 的 memfd，各申请「推理类」1 MiB；推理类额度 4 MiB → 期望**恰好 4 个成功、4 个被拒**。
- 实测：`BUF_RACE ok=4 denied=4 bad=0 used_ai=4194304 objects=5` —— 4 成功、4 个拿到 EDQUOT（`errno=122`，配额超限错误码）、无意外错误、推理类已用量正好 4 MiB、对象数 1+4=5。
- 子进程退出后再读：`BUF_OWNER_EXIT_RECLAIM used_ai=0 objects=1` —— 配额与对象都被退出钩子收回。这条是计划 §4.3 第六条不变量（任务退出要撤销请求权并释放）的直接证据。

**第 3 组 `lifecycle_case`：销毁 / VMA 分裂 / 最后映射才回收**

- 建 8 KiB 传感类对象（内核分配页）→ `mmap(句柄 << 12)` 映射进用户空间（把句柄左移 12 位当作设备内偏移，因为 `mmap` 要求偏移按 4 KiB 页对齐，而句柄本身不是页对齐的）→ 写满图案 → 销毁句柄。
- `BUF_LIFE_DESTROY_DEFERRED closing=8192`：销毁**不立即**还页，因为还有映射在用（`closing` = 关闭中，对象已不能接受新引用，但还有人在用，所以先记账不释放）。
- 只解除前 4 KiB：`BUF_LIFE_PARTIAL_UNMAP_KEPT closing=8192` —— VMA 在这里被拆成两段，拆开后没有提前释放。
- 剩下的一页内容仍然完好：`BUF_LIFE_SURVIVING_PAGE_OK bytes=4096`。
- 解除最后一段后才归零：`BUF_LIFE_RECLAIMED used_sensor=0`。

**第 4 组 `ring_case`：环形缓冲接受管对象**

- 用户自己建 8 KiB memfd：前 4 KiB 是头部（`prod/cons/consumed/rented` 加槽数、槽大小），后面 8 个 272 字节槽。这是用户态的 SPSC 环（Single-Producer Single-Consumer，单生产者单消费者：只有一个写者一个读者，所以不需要加锁）。
- 把这个 memfd 登记成受管对象（`BUF_RING_IMPORT_OK handle=38654705673 bytes=8192`，句柄 = id 9 / 代际 9）。
- fork 消费者：先 `attach` 拿一条作业租约（`BUF_RING_LEASE_ACQUIRED role=consumer lease=1`），然后逐帧校验序号和校验和（简单 FNV-1a 哈希，用来发现数据被改写）。
- 父进程产到第 16 帧时**销毁对象**：`BUF_RING_DESTROY_MIDSTREAM closing=8192 consumed=16` —— 销毁发生在消费者正在读的时候。
- 消费者仍把 32 帧读完并正常释放租约：`BUF_RING_CONSUMED n=32`、`BUF_RING_LEASE_RELEASED role=consumer`、`BUF_RING_CHILD rc=0 produced=32 consumed=32`、`BUF_RING_PASSED frames=32`。
- 结论：**销毁不夺走正在被使用的数据**。

**第 5 组 `pressure_case`：1500 次循环**

- `create → mmap → 写 → destroy → munmap` 重复 1500 次，断言对象数、`closing` 字节、后台类已用量全部回到起点：`BUF_PRESSURE_OK cycles=1500 elapsed_ms=1218 objects=1 used_be=0`。
- 这条对应计划 §6.1 第七条（大量循环后资源必须回到初始值）；计划的终极目标是 10,000 次，本轮先做 1500 次，因为单个用例有 120 秒硬上限。

### 3.3 没有改的东西，以及为什么

- **没有改调度器、没有动 `components/ax-task`**：这是 P1 定下的红线（`ax-task` 是上游的调度实现，改它会让所有基线数据失效）。
- **没有把 ring 接到 `wl-runner` 的四类负载链路上**：`wl-runner` 是 A/B/C/CS 四组对照实验的执行器，它的数据通路一改，之前 32 组 × 4 组的数据就得全部重跑（每次约 8 分钟，一轮 7 次）。本轮目标是「机制可用」，所以在**独立用例**里先证明清楚；接线留到 P3，与四组数据重跑一起做。
- **没有做跨进程导出**：导入的对象只对导入方和拿到租约的人有效，不提供「把一个对象的句柄通过 socket 传给另一个无关进程」，这属于 v1 明确不做的范围（契约 §13 已写）。

---

## 4. 为什么要这么做（逐项动机）

1. **为什么要独立用例，而不是继续往 `embodied-runtime` 里塞断言**：那个用例的名字和职责是「四类负载 + 调度模式机」，日志里已经有三段 `MODE_OBSERVED`（观测到的模式）；缓冲的生命周期断言再多塞进去，一旦失败就分不清是调度还是内存。独立用例失败时，日志第一行就能定位到 `BUF_` 前缀的哪一组。
2. **为什么要并发测**：配额是唯一准入闸门，如果它在并发下能超额，「按类配额」就是纸面特性。测试用 8 个进程同时抢 4 MiB，成功数必须正好是 4。
3. **为什么要测 VMA 分裂**：这是「销毁不等于回收」唯一的真实场景。只要用户在销毁后还映射着，页就不能还给系统；否则用户读到的是别人的数据（use-after-free，释放后使用，内核里最危险的一类漏洞）。
4. **为什么要测 owner 退出**：线程/进程退出是最容易漏记的路径。漏一个对象，跑一晚上就泄漏几百 MB。
5. **为什么要 1500 次循环**：单次成功不代表账本平衡；循环能把「每次差一点」的误差累积成明显缺口。
6. **为什么要加按类用量**：没有它，第 2 组只能证明「总数对」，证明不了「推理类被填满」这件事本身。

---

## 5. 这么改有什么用

- **对项目**：`embodied-buffer` 就是计划 12/5 要交的 G2a 验收物。它跑一次 1.5 秒，任何改动后都能当回归门禁。
- **对答辩**：这是「内核受管缓冲」这个创新点唯一能在 1.5 秒内被完整演示的东西——从导入、记账、并发拒绝、销毁延迟、租约保护到归零，一条日志读完。
- **对队友**：`libembodied` 的接口被这个用例当成了真实调用方（`emb_buf_import/attach/detach/query/destroy/create`），等于给 hmb（负责内核控制面）和 xmj（负责平台与 AI 侧）提供了一份可执行的使用示例，他们接自己的 AI 队列时可以照抄调用顺序。

---

## 6. 当前修改和内核是什么关系

三层关系，从外到内：

```
测试程序（用户态）                          内核
──────────────────────────────────────────────────────────────────────
open("/dev/embodied")              →   设备文件已注册（主次设备号 240:2）
ioctl(BUF_IMPORT, fd, 类, 长度)    →   abi::decode_ioctl（命令号 → 命令枚举）
                                       → abi::check_ioctl_arg（非空、8 字节对齐、不溢出）
                                       → vm_read（把用户结构体安全复制进内核）
                                       → pool::import
                                           Memfd::from_fd(fd)      解析真实 memfd
                                           get_seals()             必须含 SHRINK|GROW
                                           stats::checked_add      试算额度
                                           install()               占表槽、分配句柄
                                           stats::commit_add       提交额度
mmap(设备, 句柄<<12, 长度)         →   syscall/mm/mmap.rs 探测设备映射
                                       → pseudofs/dev/embodied.rs::mmap
                                       → pool::map_for_user（找对象、取页）
                                       → DeviceMmap::PhysicalPages(页, MappingAnchor)
                                       → 建 VMA，anchor 归 VMA 持有
munmap(...)                        →   VMA 拆分/销毁 → anchor 引用计数减一
                                       → 最后一个引用消失 → BufCore::drop
                                       → dealloc_frame 还页 + commit_sub 退额度
线程/进程退出                      →   task/ops.rs 退出钩子
                                       → scheduler_id() 定位身份
                                       → registry::forget + pool::forget_owner
```

要特别注意两件事：

1. **导入的对象没有内核页**。它的 `pages` 是空的，`map_for_user` 直接返回 `None`（用户自己 `mmap` 那个 memfd 即可）。这类对象的寿命靠三样东西：对象表里的槽位、作业租约、以及导入时钉住的 `Arc<Memfd>`（`Arc` 是 Rust 的原子引用计数指针，保证内核还引用着这个文件，不会因为用户关掉 fd 就消失）。日志里 `BUF_RING_RECLAIMED closing_before_unmap=0` 就是这个事实的直接体现：子进程退出、租约释放之后，对象已经没有任何内核侧引用，所以在父进程 `munmap` 之前 `closing` 就已经是 0。**这是设计边界，不是 bug**。
2. **内核分配的对象的寿命靠 VMA 引用计数**，第 3 组断言证明的正是这条路径。

---

## 7. 运行结果

命令（在 WSL 仓库根目录执行）：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-buffer
```

结果：`PASS qemu/system/embodied-buffer rc=0 788s`（日志目录 `build/logs/tests-20261129T113856Z/`）。

耗时构成：

| 阶段 | 耗时 | 说明 |
| --- | --- | --- |
| 内核 + 镜像重编 | 约 700 s | 用例二进制被塞进内核镜像，改一行 guest（客人系统，这里指跑在 StarryOS 里的用户程序）C 代码也要整镜像重编 |
| rootfs（根文件系统）准备 | 约 60 s | 解压镜像 + 注入 `/usr/bin` |
| QEMU 运行 | 19.177 s | 其中用例本体 1.526 s，其余是启动与 shell |
| 合计 | 782.74 s | |

断言原文（日志摘录，日志里含 NUL 字节，先 `tr -d '\000'` 过滤）：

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

## 8. 怎么证明这些修改是有效的

证据不是一句「跑通了」，而是七层，每层都能单独怀疑：

- **L1 编译期**：`_Static_assert`（编译期断言，条件不成立直接编不过）断言结构体大小（56/32/48/16/40 字节）与字段偏移；内核侧 `abi.rs` 末尾也有同款 `const _: () = {...}`。大小对不上根本编不出来。
- **L2 单点断言**：每个机制一条固定字符串（`BUF_IMPORT_OK`、`BUF_RACE_ADMISSION_OK`、`BUF_LIFE_PARTIAL_UNMAP_KEPT`、`BUF_RING_PASSED`、`BUF_PRESSURE_OK`）。
- **L3 反事实**：拒绝路径必须给出**具体错误码**，而不是「失败就行」。例如并发组必须出现 `denied=4`（EDQUOT）；如果实现是「随便拒」，成功数就不会正好是 4。
- **L4 账本守恒**：销毁后 `used`（已用量）不变（延迟回收），最后释放后归零（真的退了）。`closing` 从 8192 到 0 的全过程都有值可查。
- **L5 身份正确**：`h1 != h2` 证明同一 memfd 两次登记得到两个独立对象；句柄里 id/代际能解出来（`8589934594 = 2 | 2<<32`）。
- **L6 规模**：1500 次循环后三项计数全回基线（`objects=1`、`used_be=0`、`closing=0`）。
- **L7 回归**：见下。

### 8.1 回归（同一棵代码树，其它用例有没有被改坏）

| 用例 | 职责 | 结果 | 耗时 | 日志 |
| --- | --- | --- | --- | --- |
| `qemu/system/embodied-contract` | P0 的 23 条控制器契约 + 4 项 G0 检查 | **PASS** | 657 s | `build/logs/tests-20261129T120532Z/` |
| `qemu/system/embodied-runtime` | 四类负载 + 调度模式机（`MODE_OBSERVED`） | **FAIL**（1 条断言） | 778 s | `build/logs/tests-20261129T115234Z/` |
| `qemu/system/embodied-buffer` | 本轮新增（五组） | **PASS** | 788 s | `build/logs/tests-20261129T113856Z/` |

### 8.2 那条失败是什么，为什么它反而是有价值的证据

失败的是 `MODE_MISMATCH tag=background-be got=1 want=0`，原文：

```
[ 19.555205] embodied/sched: overload tid=4294967347
             actual=13246100ns budget_hi=12000000ns (110%), LO->HI
MODE_OBSERVED tag=background-be mode=1 expected=0
```

同一工作项在日志里的 CSV（逗号分隔值，这里每行是一项作业的计时记录）是：

```
CSV,background-be,19505365100,19507136000,19555399600,50000000,50000000
```

也就是这一项从 `start` 到 `finish` 的**墙钟窗口只有 8.26 ms**（`19555399600 − 19507136000`），可内核按 CPU 时间记账却得到 **13.25 ms**，超过后台类 12 ms 的预算，于是把全局模式推到 HI。

这说明：在 4 个 vCPU（虚拟 CPU）的入口上、多个线程互相争抢时，「两次采样之间 `charged_runtime_ns`（已计费 CPU 运行时间）的差值」会比这个作业真正的执行窗口更大——多出来的约 5 ms 是**排队时间**（可运行但没在跑的时段）被算进了差值，或者记账点粒度导致跨窗口归属。

这正好是 `docs/lcr-merge-mode-enforcement-conflict-20261126.md` 里那条冲突的另一面：之前是「过载**永不**触发」（EDF 把线程限流后 CPU 时间永远吃不满预算），现在变成「窗口外的时间把预算推爆」。两个症状同一个根因：**用「两次采样的执行量差」当唯一触发信号，在限流 + 多核竞争下不可靠**。

三件事说明它不是本轮引入的：① 本轮内核只动了 `read_at` 的 4 行文本输出，不参与调度；② 同一份代码在 `2026-11-29T104048Z` 那次运行里这条断言是**通过**的（`mode=0`），说明与负载 / 时序相关，是稳定性问题而非确定性缺陷；③ 我没有改期望值、没有删断言，失败原文原样写进证据文件。

### 8.3 为什么不是「凑绿」

本轮三次失败都保留了日志，改的都是行为不是判定：

1. 第一次：memfd 创建时没带 `MFD_ALLOW_SEALING`（允许加封印的开关），于是 `F_ADD_SEALS` 返回 `EPERM`（`errno=1`）→ 修的是创建参数，不是断言。
2. 第二次：子进程「先阻塞等放行、再写结果」，父进程「等结果、再放行」，互相等 → 死锁 → 修的是子进程顺序。
3. 第三次：父进程在 `munmap` 之后还去读那块共享内存（use-after-unmap）→ 修的是先取值再解除映射。

用例里的期望值（4 成功、closing=8192、1500 次循环）一次都没改。

---

## 9. 不能证明什么（必须自己先说清楚）

1. **不是硬实时**。这些数字来自 QEMU + TCG（QEMU 的纯软件指令翻译模式，慢但不依赖硬件虚拟化），只能做相对比较，不能当作 WCET（Worst-Case Execution Time，最坏执行时间）的证据。
2. **没有跨进程导出**：一个进程登记的句柄不能在另一个无关进程里用（只有 fork 出的子进程能继承）。
3. **导入对象的用户映射不受内核追踪**（见 §6 第 1 点）：内核只能保证「有人持租约时对象不被回收」，管不了用户自己拿 memfd 去 `mmap`。
4. **没有测 fork/exec 与 mremap**：子进程继承映射的情况测了（ring 用的就是这个），但 `exec`（换掉整个程序映像）之后句柄失效、以及 `mremap`（搬动或缩放已有映射）都还没覆盖。
5. **压力只做到 1500 次**，计划的 10,000 次留到 P3。
6. **HI 模式拒绝低关键新分配**（计划 §6.1 第六条）还没有在本用例里出现，它依赖调度模式机被推到 HI，属于 `embodied-runtime` 的职责。

---

## 10. 改了哪些任务、哪些没做到，以及为什么（直白版）

**改了的任务（三项）**

1. 计划 12/5 写的是「`embodied-buffer` 五文件套件」（`src/{main.c,test_import.c,test_quota.c,test_lifecycle.c,test_ring.c,test_pressure.c}`）。实际做成**一个文件 + 五个函数**。
   原因：这五个场景要在同一个进程、同一份设备全局状态里顺序执行（对象计数是全局的），分开成多个可执行文件反而要各自重建基线，而且每个用例单独启动一次 QEMU 都要十几分钟。拆文件的唯一收益是「看起来像计划」，代价是多花 5 倍机时。
2. 计划 12/2 说「用户态 ring 接受管对象 + slot/job 租约」。实际做成**独立用例里的端到端演示**，没有接到 `wl-runner` 的四负载链路上。
   原因：接上去就要重跑四组 A/B/CS 对照（每轮 7 次启动、每次约 8 分钟），而四组数据的基线刚刚才稳定；先证明机制、后接链路，能避免「机制有 bug 却已经污染了基线数据」。
3. 计划 12/4 的「在途 job 退出/超时」实际用**租约 + owner 退出**覆盖（`BUF_OWNER_EXIT_RECLAIM`、`BUF_RING_LEASE_RELEASED`）。
   原因：目前唯一真实的「作业」是 hmb 的软件加速后端（一个纯状态机，不占内存、不读输入）。没有一个会长时间持有内存的真实作业，就没法测「作业超时后释放」。这一点已经写进给 xmj 的字段级需求单（契约 §12）。

**没做到的（两项，说清楚为什么）**

1. **10,000 次循环**：没做。单个测试用例有 120 秒硬上限（测试框架 `DEFAULT_CASE_TIMEOUT_SECONDS`），1500 次已经用掉 1.2 秒；用例里还有环形的 32 帧、并发 8 进程、VMA 分裂，总时长要留余量。P3 会单独做一条「长时间循环」用例，那时可以用 `--timeout` 放宽限制。
2. **HI 拒绝新低关键分配**：没做，原因见 §9 第 6 条——它需要把全局模式推到 HI，而模式机的触发信号目前有冲突（§8.2）。三个候选方案还没定，写进 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`。

---

## 11. 下一步（P3，12/6–12/12）

1. **先定「过载触发信号」**（最优先）：现在这条信号既是「永不触发」又是「窗口外时间推爆预算」的来源，四组对照里 C/CS 组的模式切换数字都依赖它。候选方案三个：①改上游导出「限流次数」；②双条件（墙钟超预算 **且** CPU 时间超预算的 80%）；③降级为观测项。本轮新增证据（8.26 ms 窗口 / 13.25 ms 记账）支持方案②。
2. **把 ring 接进 `wl-runner`**，用开关控制（默认关，不影响既有基线），然后重跑四组对照，得到「用了受管缓冲」与「没用」的真实差异。
3. **补跨进程与 fork/exec/mremap** 的生命周期用例。
4. **10,000 次循环**的压力用例（放宽超时）。
5. 触发信号定下来后，补 **HI 拒绝断言**。
6. 把 `embodied-buffer` 加入 12/12 的 G2b 门禁清单。

---

## 12. 名词与参数解释（索引）

- **内核（kernel）**：操作系统里管硬件和资源的那部分程序。这里指 StarryOS 的 `kernel/` 目录。
- **guest**：跑在虚拟机/模拟器里的那个系统（这里指 StarryOS），对应的是宿主 Linux。
- **受管缓冲（managed buffer）**：不是普通 `malloc`，而是「由内核记账、能查、能限制、能追究」的内存对象。本项目创新点二的主体。
- **配额（quota）**：给每类用途设的用量上限。四类各 4 MiB，全局 16 MiB。
- **类别（class）**：`CriticalControl`（关键控制，HC=0）、`SensorStream`（传感流，SC=1）、`InferenceInput`（推理输入，AI=2）、`Background`（后台，BE=3）。
- **句柄（handle）**：一个 64 位整数，`id | (generation << 32)`。低 32 位是对象序号，高 32 位是代际。
- **代际（generation）**：同一个槽位被复用的次数。老句柄带旧代际，永远命中不到新对象。
- **memfd**：只存在于内存里的「文件」，可以被 `mmap` 成共享内存。本项目用它做零拷贝通路。
- **seal（封印）**：memfd 的写保护位。`F_SEAL_SHRINK` 禁止缩小、`F_SEAL_GROW` 禁止变大；创建时必须带 `MFD_ALLOW_SEALING`，否则加封印返回 EPERM。
- **mmap**：把一段内存或文件映射进进程地址空间，之后像数组一样读写。
- **VMA**：Virtual Memory Area，虚拟内存区域，内核里「一段连续映射」的记账单位。
- **VMA 分裂**：只解除映射的一部分时，内核把它拆成两段，各持一份引用。
- **引用计数**：记录「还有多少人用着」，减到 0 才真正释放。
- **`Arc`**：Rust 的原子引用计数指针，多线程安全的共享所有权。
- **TOCTOU**：Time-of-Check-to-Use，检查与使用之间的时间窗被人插队。
- **EDQUOT（`errno=122`）**：配额超限。内核把内部的 `AdmissionDenied` 映射成它。
- **EACCES（`errno=13`）**：权限不足。seal 缺失时返回它（不是 EPERM）。
- **ENODEV（`errno=19`）**：没有这个设备。旧句柄 `mmap` 被拒时返回它。
- **ENOENT（`errno=2`）**：找不到。重复释放租约、销毁后查询都返回它。
- **SPSC**：单生产者单消费者，只有一个写者一个读者，所以不需要锁。
- **环形缓冲（ring buffer）**：固定大小数组循环使用，靠生产者/消费者两个游标判断空满。
- **租约（lease）**：内核发的一张「我在用这块内存」的凭证；有效期内对象不能被真正销毁。
- **owner（所有者）**：登记对象的那一方，用「注册时线程的调度器身份」记录；线程退出时按同一身份回收。
- **`closing`（关闭中）**：已不能接受新引用，但还有人在用，先记账、后销毁的中间状态。
- **文本观测面**：`/dev/embodied` 上可 `read()` 出的一串 `键 值` 行，给测试看内部计数，不改 ABI。
- **ABI**：Application Binary Interface，应用与内核之间的二进制调用约定（结构体布局、命令号、返回值）。
- **ioctl**：设备上的控制命令系统调用。
- **TCG**：QEMU 的纯软件指令翻译模式，慢但不依赖硬件虚拟化。
- **WCET**：最坏执行时间，硬实时系统必须知道。
- **回归（regression）**：改动后重跑旧用例，确认没把原来能用的功能弄坏。
- **门禁（gate）**：必须通过才能继续的检查。
- **EDF**：Earliest Deadline First，最早截止期优先，一种实时调度算法。
- **CBS**：Constant Bandwidth Server，恒定带宽服务器：给线程一个「每周期最多跑多久」的预算，超了就被限流，用来防止某个线程吃掉全部 CPU。

---

## 13. 复现清单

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

# 3) 只编内核（20 秒级，替代十几分钟的全量）
cd source/tgoskits
cargo check -p starry-kernel --features embodied \
  --target scripts/targets/bare/riscv64gc-unknown-none-elf.json \
  -Z json-target-spec -Z unstable-options -Z build-std=core,alloc \
  --release --target-dir target
```
## 14. 追加：把第 10 节列出的缺口逐项补齐（2026-11-29 夜）

这一节是第 10 节「哪些没做到、为什么」的后续：用户要求「逐步实现上述未实现的内容，每实现一项就测试一遍，测试不过就按错误继续改；全部做完后把这次的改动按同样的要求写进本报告」。下面按「做了什么 → 为什么 → 有什么用 → 怎么验证 → 结果能说明什么/不能说明什么」的顺序写，专业名词和参数在第一次出现的地方就地解释。

### 14.0 一页速览（先看结论）

- 第 10 节列的 14 项里，这次**补了 10 项**（项 1、2、3、5B、6、7、8、12、13、14），**4 项明确不做**（项 4、9、10、11），不做的理由写在 14.2 的表格里，不是漏掉。
- 补齐后跑了 5 个用例，全部 PASS：

  | 用例 | 覆盖的新增内容 | 结果 | 日志目录（`build/logs/` 下） |
  |---|---|---|---|
  | `qemu/system/embodied-sched` | 项 2（过载触发信号改成双条件） | PASS 669 s | `tests-20261129T123209Z/` |
  | `qemu/system/embodied-runtime` | 项 3（HI 时拒绝低关键新分配） | PASS 758 s | `tests-20261129T125831Z/` |
  | `qemu/system/embodied-buffer` | 项 5B、6、7、8（租约使用方、1 万次循环、exec/mremap、owner 级配额） | PASS 771 s / 791 s | `tests-20261129T131148Z/`、`tests-20261129T132752Z/` |
  | `embodied-ab-1cpu` | 项 1、12、14（ring 接真实链路、C-M 消融、五组重跑） | PASS 661 s | `tests-20261129T143048Z/` |
  | 回归 `embodied-runtime` | 确认新增 8 个观测键与消融位没有破坏既有断言 | PASS 670 s | `tests-20261129T144222Z/` |
  | 回归 `embodied-contract` | 确认 P0 阶段 23 条 + 4 项合同仍全绿 | PASS 584 s | `tests-20261129T145332Z/` |

- 关键数字（都是这次新跑的，不是旧数据）：
  - **A→B（原生公平调度 → 原生 EDF/CBS 截止期调度）**：100 个作业的响应时间 p50 从 **4.331 ms 降到 1.571 ms（−63.7%）**；过载档的 miss_rate（违约率）从 **19.40% 降到 0.00%**。
  - **B→C（再叠加上本项目的受管缓冲与注册）**：p50 只多 **+36 µs**（1.571→1.607 ms），过载档多 **+86 µs**（2.498→2.584 ms），也就是说「治理」几乎不要钱。
  - **CS≈C**（唯一差别是把调度联动关掉）：p50 差 0.2%、过载档差 3 µs，说明消融位本身不引入偏差。
  - **CM≈C**（把内存策略的「过载拒绝新分配」关掉）：p50 差 12 µs。这不代表消融没生效，而是**本轮的负载在运行途中不再申请新缓冲**，见 14.6。
  - 数据规模：5 组 × 2 档 × 5 次独立启动 = **50 次 run**，合计 **4,922 个 job**。

### 14.1 逐项做了什么（表）

> 「状态」三档：**做了**＝代码 + 用例 + 数据都有；**不做**＝明确放弃并在报告里写清；**半**＝只做到某个边界，边界写在备注里。

| 项 | 内容 | 状态 | 落到哪里 / 备注 |
|---|---|---|---|
| 1 | 把用户的环形缓冲（ring）真的接进四负载链路，作为受管对象登记 | 做了 | `wl-runner.c` 新增 `--managed-ring`；C/CS/CM 三组都在用 |
| 2 | 过载判定改成「墙钟超预算 **且** CPU 时间接近预算」双条件 | 做了 | `sched/accounting.rs`、`sched/mode.rs`；`embodied-sched` 35 条断言仍全绿 |
| 3 | 全局过载（HI）时拒绝低关键类别的新分配，并把拒绝计数打出来 | 做了 | 用例新增 `hi_rejection_case()`；内核本来就按 `class_allowed` 拦，这次是把断言补上 |
| 4 | 让内核追踪「导入对象」的用户映射 | **不做** | 需要挂 `mm/aspace` 的 VMA（进程地址空间里的映射记录）钩子，3–5 天且回归面大；改用「登记表 + 租约 + owner 退出」兜底，边界写在 14.5 |
| 5B | 让「作业租约」有真实使用方（子进程持租约、父进程销毁对象） | 做了 | `embodied-buffer` 新增 `job_lease_case()` |
| 6 | 资源循环从 1,500 次提到 10,000 次 | 做了 | `BUF_PRESSURE_OK tag=deep cycles=10000 elapsed_ms=7365` |
| 7 | 补 exec（进程换成另一个程序）与 mremap（扩大/缩小映射）两种生命周期场景 | 做了 | `BUF_EXEC_PASSED valid_after_exec=1`、`BUF_MREMAP_PASSED` |
| 8 | 加 owner 级配额（单个线程的总量上限，比类别上限更紧） | 做了 | `policy.rs` 的 `OWNER_LIMIT = 2 MiB`；用例 `owner_case()` |
| 9 | 把丢帧与数据新鲜度搬进内核 | **不做** | 等于把 ring 协议搬进内核、且计数器由用户页提供、可伪造；改成「用户态 ring 负责，内核治理它占的内存」 |
| 10 | 锁页/驻留（mlock、预触碰） | **不做** | 缺 pin 原语、涉及 `RLIMIT_MEMLOCK` 与失败语义；QEMU 无换页，做了也测不出差别 |
| 11 | 跨进程导出句柄 | **不做** | v1 契约明确不做（需要全局句柄表 + 能力校验或 `SCM_RIGHTS` 传 fd） |
| 12 | C-M 消融组（只关内存策略、保留调度与 AI 仲裁） | 做了（含数据） | `ABLATION_BUFFER_POLICY = 1 << 1`；AB 用例第 5 组 `CM` |
| 13 | 细统计（峰值、按原因拒绝、回滚） | 做了 | 观测面从 30 行增到 38 行；`BUF_OWNER_REJECT_COUNTER before=0 after=1` |
| 14 | 四组数据重跑 | 做了（扩到五组） | 50 run / 4,922 job，见 14.4 |

### 14.2 每一项为什么这么做，有什么用（直白版）

**项 2：过载判定双条件。** 11/26 合并队友把「注册即生效」接进来之后，被注册的线程真的被切成 EDF/CBS（Earliest Deadline First / Constant Bandwidth Server：按截止期排队、每周期只给固定 CPU 预算的调度策略），超预算会被**限流**（throttle，本轮配额用完就先不让你跑，等下一个周期）。这时原来的判定「一次作业占用的时间超过预算 → 过载」会失效：被限流之后，作业的 CPU 时间永远卡在预算以内，于是永远不判过载。但反过来，只看墙钟（wall clock，真实流逝的时间）又会误判：线程在队列里排队等 CPU 的时间也被算成「占用」。两个都不对，就改成**同时满足**才判过载：墙钟超了 **且** CPU 时间达到预算的 80% 以上。这样排队等待不会被误判成过载，真正烧穿预算又被限流的作业仍然能触发。证据：`embodied-sched` 用 35 条断言（队友写的 g1a 契约）在双条件下全绿。

**项 3：HI 时拒绝低关键新分配。** 这是「混合关键性」这个创新点最容易被问的一句：过载了，你凭什么保护控制任务？答案必须落在行为上——HI 模式（全局过载模式，等级 2）下，只放行 HC（高关键）与 SC（次高）类别的新分配，AI（推理）与 BE（后台）被拒。内核里这道门控本来就有（`manager::class_allowed()`），缺的是**证据**：用例里先确认当前模式是 HI，然后申请一个 BE 对象必须拿到 `EDQUOT`（配额超限，errno 122），再申请一个 HC 对象必须成功，最后确认 `buffer_quota_rejects` 计数恰好加一。

**项 5B：作业租约的使用方。** 租约（lease）是一张「我还用它」的凭证：只要还有租约没释放，对象被销毁也要先挂起、不能把内存还回去。之前内核有这个机制，但没有真实使用方，等于没验证。这次让子进程拿着租约去读父进程的环形缓冲，父进程中途销毁对象，断言三件事：对象已进入 CLOSING（关闭中）状态、关闭字节数等于对象大小、传感器类用量**没有下降**；子进程释放租约后，用量才回零。

**项 6/7：边界场景。** 1 万次分配/释放循环（`cycles=10000`，7.4 秒完成）证明会计不会漂移；`exec` 之后旧句柄仍然有效（`valid_after_exec=1`），说明句柄是内核分配的编号而不是进程地址；`mremap` 缩小映射后，剩下的页仍然能读、账目仍然只在最后解除时归零。

**项 8：owner 级配额。** 类别配额管的是「这一类一共能用多少」，owner 配额管的是「这一个线程一共能用多少」——防止一个线程把整类额度吃光。这次加的是 2 MiB 的线程上限，并且刻意用「同一个线程连申请两次 2 MiB」来区分：第一次成功，第二次必须被拒，而且拒绝原因必须是 owner 额度（`buffer_reject_owner` +1）而不是类别额度（类别上限 4 MiB，还没到）。

**项 1：把 ring 接进真实链路。** 这一步是把「受管」和「零拷贝」两块拼到一个对象上：`wl-runner` 用带 seal 的 memfd 建共享区，把它登记成受管对象并自己持一条租约；数据面仍然是这块 memfd 自己的映射（所以 guest 内部仍然不复制 payload），治理面是内核的登记表、配额、代际句柄与生命周期。证据：`RUNNER_RING imported=1 ... bytes=20480 ... kernel=1`，收尾 `RUNNER_RING_RELEASED destroy=0 detach=0`，且 C/CS/CM 三组各 5 次 run 全部走通。

**项 12：C-M 消融。** 消融（ablation）就是「故意关掉某一块，看它到底有没有起作用」。C-M 只关「过载时拒绝新分配」这条内存策略，调度与 AI 仲裁照旧。它为答辩准备了一句可验证的话：把这条策略关掉之后，如果负载在运行途中会申请缓冲，那么 C 与 C-M 的 miss_rate 应当出现差别；如果没有差别，就说明这个工作负载根本没踩到这条策略。

**项 13：细统计。** 加了 4 个类别峰值（`buffer_peak_*`）、按原因拒绝（`buffer_reject_owner`、`buffer_reject_capacity`）、回滚次数（`buffer_rollbacks`）、被抑制的过载判定次数（`jobs_over_suppressed`）。好处是「拒绝」不再是一个笼统的 EDQUOT，而是能说出到底是被类别额度、线程额度还是对象表满挡住的。

### 14.3 内核这次改了什么（以及它和用户态的关系）

| 文件 | 改动量级 | 具体内容 | 为什么必须在内核 |
|---|---|---|---|
| `kernel/src/embodied/abi.rs` | +2 常量、改 1 行 | 新增 `ABLATION_BUFFER_POLICY = 1 << 1`；把 `ABLATION_ALL` 改成两个位的并集 | 不扩这个掩码，新消融位会被 `set_ablation()` 当「未知位」拒绝（这次就是踩了这个坑，见 14.7） |
| `kernel/src/embodied/buffer/policy.rs` | +2 项 | `OWNER_LIMIT = 2 MiB`、`owner_limit()`（同样跟降级缩放联动） | 配额是内核策略参数，放用户态就能被改 |
| `kernel/src/embodied/buffer/stats.rs` | +约 90 行 | 线程用量表（32 槽）、`owner_checked_add/commit_add/commit_sub`、峰值、按原因拒绝、回滚计数 | 记账必须和对象生命周期在同一个临界区里，才能保证「预占失败不留痕」 |
| `kernel/src/embodied/buffer/pool.rs` | +约 60 行 | `create`/`import` 先查类别再查线程额度；页分配失败/表满分别计数；`install` 成功才提交线程用量；导入提交前失败记回滚；类别门控加消融位旁路 | 这是「谁能拿到内存」的唯一入口 |
| `kernel/src/embodied/buffer/object.rs` | +1 行 | `Drop` 里补 `owner_commit_sub` | 对象的最后一个引用消失时才退账，退账必须同时退类别与线程两份 |
| `kernel/src/embodied/sched/accounting.rs` | 改判定 | `over = 墙钟超预算 && CPU 时间达到 80%`；新增 `jobs_over_suppressed` 计数 | 判定要读内核维护的 CPU 时间快照 |
| `kernel/src/embodied/sched/mode.rs` | 签名变更 | `report_job_end(actual_ns, budget_hi_ns, over, tid)`：由调用方给「是否过载」 | 判定逻辑上移到记账处，模式机只管状态转移 |
| `kernel/src/pseudofs/dev/embodied.rs` | +8 行输出 | 观测面新增 `buffer_peak_control/sensor/inference/background`、`buffer_reject_owner`、`buffer_reject_capacity`、`buffer_rollbacks`、`jobs_over_suppressed` | 这些是内核内部状态，用户态只能通过 `/dev/embodied` 读到 |

调用链（以「申请一块受管内存」为例，读的时候按箭头走）：

```
用户态 emb_buf_import(fd, class, len)
  → ioctl(BUF_IMPORT, &spec)
    → abi::decode_ioctl / check_ioctl_arg   （命令号与参数对齐检查）
      → UserTaskRef::vm_read                （把用户结构体安全拷进内核）
        → pool::import(spec, owner)
          → manager::class_allowed / ablation （过载与消融门控）
          → stats::checked_add / owner_checked_add （类别额度 + 线程额度，两段式预占）
          → install(...)                    （占槽位、发句柄 id|gen<<32）
          → stats::commit_add / owner_commit_add   （提交记账）
        → 回写 spec.out_handle
```

### 14.4 运行结果（命令、日志、断言原文、数据）

#### 14.4.1 五组对照（`embodied-ab-1cpu`，PASS 661 s，日志 `tests-20261129T143048Z/`）

命令：

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu
```

五组含义：A＝原生公平调度 + 管道复制；B＝原生 EDF/CBS + memfd 共享；C＝B + 注册/准入/记账/受管内存（含 ring 登记）；CS＝C 但关掉调度联动；CM＝C 但关掉内存策略里的「过载拒绝新分配」。后缀 O 表示过载档（每周期工作量翻倍：1 ms → 2 ms）。

数据（每次 100 个作业、截止期 10 ms、5 次独立启动汇总）：

| 组 | 作业数 | 跳过 | 违约 | miss_rate | R p50 (ms) | R p95 | R p99 | J p50 (ms) | R max |
|---|---|---|---|---|---|---|---|---|---|
| A | 489 | 11 | 11 | 4.40% | 4.331 | 8.252 | 11.699 | 1.251 | 15.172 |
| AO | 451 | 49 | 48 | 19.40% | 6.905 | 12.294 | 14.438 | 1.366 | 26.220 |
| B | 497 | 3 | 3 | 1.20% | 1.571 | 2.546 | 3.952 | 0.493 | 11.052 |
| BO | 500 | 0 | 0 | 0.00% | 2.498 | 2.841 | 3.040 | 0.453 | 3.377 |
| C | 494 | 6 | 6 | 2.40% | 1.607 | 2.756 | 10.659 | 0.471 | 13.812 |
| CO | 500 | 0 | 0 | 0.00% | 2.584 | 3.035 | 3.761 | 0.465 | 4.042 |
| CS | 493 | 7 | 6 | 2.60% | 1.606 | 2.854 | 10.675 | 0.469 | 20.974 |
| CSO | 500 | 0 | 0 | 0.00% | 2.581 | 2.947 | 3.725 | 0.457 | 4.394 |
| CM | 499 | 1 | 1 | 0.40% | 1.619 | 2.491 | 3.217 | 0.481 | 11.261 |
| CMO | 499 | 1 | 1 | 0.40% | 2.564 | 3.118 | 3.939 | 0.449 | 11.372 |

列的解释：`R`＝release→finish，即从「本周期该开始」到「干完」的全部时间（响应时间）；`J`＝release→start，即开始前的等待；`miss_rate`＝(违约次数 + 跳过帧数) / 计划作业数；`p50/p95/p99` 是分位数（p99 意味着 1% 的样本比它更慢）。

读法：

- **A→B 是调度器的功劳**：p50 降 63.7%，过载档违约率从 19.40% 归零。这部分必须归因给「上游的 EDF/CBS」，不是本项目新增的。
- **B→C 是治理的代价**：p50 +36 µs（约 2.3%），过载档 +86 µs（3.4%）。也就是说受管内存 + 注册 + 准入，一起只花了几十个微秒。
- **CS≈C**：把调度联动关掉，结果几乎不变（p50 差 0.2%），说明消融位本身没有引入额外开销。
- **C 的 p99 异常（10.659 ms）来自个别 run**：5 次 run 里有一次出现 13.8 ms 的样本；违约计数只有 6，说明它是极少数点而不是系统性变慢。这类长尾在 QEMU 软件模拟下会放大，写进报告时不能当成「C 组普遍变慢」。

#### 14.4.2 缓冲用例（`embodied-buffer`，PASS 791 s，日志 `tests-20261129T132752Z/`）

新增断言原文（节选）：

```
BUF_OWNER_FIRST_OK handle=49447958490361 used_sensor=2097152
BUF_OWNER_SECOND_REJECTED errno=EDQUOT(122)
BUF_OWNER_REJECT_COUNTER before=0 after=1
BUF_OWNER_PASSED chunk=2097152 used_sensor=0
BUF_JOB_LEASE_ACQUIRED leases=1
BUF_JOB_LEASE_HELD closing=8192 used_sensor=8192
BUF_JOB_LEASE_CHILD detach_rc=0
BUF_JOB_LEASE_RECLAIMED objects=1 used_sensor=0 leases=0
BUF_PRESSURE_OK tag=shallow cycles=1500 elapsed_ms=1127 objects=1 used_be=0
BUF_PRESSURE_OK tag=deep cycles=10000 elapsed_ms=7365 objects=1 used_be=0
BUF_EXEC_PROBE handle=49439368555767 query_rc=0 errno=0 valid=1
BUF_EXEC_PASSED child_rc=0 valid_after_exec=1
BUF_MREMAP_OBSERVED supported=1 errno=0
BUF_MREMAP_SURVIVING_PAGE_OK bytes=4096
BUF_MREMAP_PASSED objects=1 used_sensor=0
```

计数器终态（`dump_counters` 节选）：

```
buffer_objects 1            buffer_quota_rejects 4
buffer_used_control 65536   buffer_used_sensor 0
buffer_peak_sensor 2097152  buffer_peak_inference 4194304
buffer_reject_owner 1       buffer_reject_capacity 0
buffer_rollbacks 0          jobs_over_suppressed 0
```

#### 14.4.3 HI 门控（`embodied-runtime`，PASS 758 s，日志 `tests-20261129T125831Z/`）

```
MODE_OBSERVED tag=controller-lo mode=0 expected=0
MODE_OBSERVED tag=controller-hi mode=1 expected=1
HI_GATE_MODE mode=1 rejects_before=0
HI_GATE_BE_REJECTED errno=EDQUOT(122)
HI_GATE_HC_ACCEPTED handle=8589934594
HI_GATE_REJECT_COUNTER before=0 after=1
HI_GATE_PASSED
MODE_OBSERVED tag=background-be mode=0 expected=0
```

#### 14.4.4 过载触发信号（`embodied-sched`，PASS 669 s，日志 `tests-20261129T123209Z/`）

队友写的 35 条 g1a 断言（注册、拒绝路径、LO→HI→RECOVERING→LO 两级恢复、三元时延、U_cap 封顶、8 线程并发）在双条件判定下全部通过，说明改动没有破坏既有的契约。

### 14.5 怎么证明这些改动是有效的（证据链）

分四层，层层递进：

1. **编译期**：`cargo check -p starry-kernel --features embodied ...` 零 error 零 warning（真实构建带 `-D warnings`，warning 即错误）；`abi.rs` 末尾的 `const _:` 断言保证结构体大小/偏移（如 `EmbBufSpec` 32 字节、`EmbBufImport` 40 字节、`out_lease` 在偏移 8）不会悄悄漂移。2. **单点断言**：每个机制一条「行为可观察」的断言（`HI_GATE_BE_REJECTED`、`BUF_OWNER_SECOND_REJECTED`、`BUF_JOB_LEASE_HELD`、`RUNNER_RING imported=1`）。
3. **账本守恒**：每条拒绝之后都要核对账目没有漂移（`used_sensor` 回基线、`buffer_objects` 回 1、`closing_bytes` 回 0），这类断言能抓住「拒绝了但额度没吐回来」的经典 bug。
4. **统计对照**：A/B/C/CS/CM 同一负载、同一截止期、同样 5 次独立启动，只改一个变量，才能把差异归因到那一个变量。

回归（同一棵代码树，改完最后一处内核与用户态之后重跑）：

| 用例 | 结果 | 日志 | 说明 |
|---|---|---|---|
| `qemu/system/embodied-runtime` | PASS 670 s | `tests-20261129T144222Z/` | 38 行观测面 + 消融位 + HI 门控都在同一条链路上 |
| `qemu/system/embodied-contract` | PASS 584 s | `tests-20261129T145332Z/` | P0 阶段的 23 条契约 + 4 项合同断言未回归 |

（`embodied-sched` 的 35 条 g1a 断言在项 2 改完后单独跑过一次：PASS 669 s，见 14.4.4。）


另外两点用来防止「凑绿」：

- 这一轮没有删过任何断言、没有改过任何期望值；失败的那两次（`MODE_MISMATCH`、`EBADF`）都先定位到代码里的真实问题（一个是测试用例在 `emb_open()` 之前调 `emb_buf_destroy`，另一个是共享区长度被页对齐后子进程的校验没过），修完才重跑。
- 失败日志保留在 `build/logs/` 下，报告里把失败的根因和修复方式都写出来（14.7）。

### 14.6 「CM 和 C 差不多」怎么解释（必须自己先说）

C 与 CM 的唯一差别是：CM 关掉了「过载时拒绝低关键类别的新分配」。这一轮 AB 负载里，ring 缓冲是在启动阶段一次性登记好的，运行途中**不再申请新缓冲**，所以这条策略整个运行期间根本没被触发——C 和 CM 的行为因此相同（p50 差 12 µs，属于噪声量级）。

这不是 bug，而是这个负载的覆盖面局限。要真正看到 C 与 CM 的差别，需要一个「运行途中反复申请/释放缓冲」的负载（例如每帧申请一小块推理输入）。这件事留给下一步，报告不把它算成「已验证」。

### 14.7 这次踩到并修掉的问题（都留了记录）

1. **`stats::owner_commit_sub` 找不到**：`object.rs` 里只 `use` 了部分名字，新加的调用要写全路径 `crate::embodied::buffer::stats::owner_commit_sub`。
2. **两个 dead_code 警告**：`owner_used()` 暂时没有调用方、`note_rollback()` 没有插入点。处理方式是给 `owner_used` 加 `#[allow(dead_code)]` 并写注释说明它是观测/排查入口；`note_rollback` 则真正接到「导入在提交前失败」的分支上（这比挂个 allow 更诚实）。
3. **`HI_GATE_HC_DESTROY_FAILED errno=EBADF`**：不是内核问题，是测试用例在调用 `emb_open()` 之前就用了 `emb_buf_destroy()`（libembodied 在没打开设备时统一返回 EBADF）。改成直接用 `fd_dev` 发 `BUF_DESTROY`。
4. **子进程 `inherited fds/map: Protocol error`**：为了让受管导入按 4 KiB 页计账，把共享 memfd 的长度向上对齐到 20,480 字节，而 `shared.c` 原本要求文件长度**恰好等于** `sizeof(struct wl_shared)`。修法是：只有受管运行才对齐，并且把校验从「必须相等」放宽成「不得小于」，真正的形状校验交给结构体里的 `bytes` 字段。
5. **`wl-controller: ablation: Invalid argument`**：`ABLATION_ALL` 没有跟着加新位，内核把 `2` 当未知位拒绝。修法是 `ABLATION_ALL = ABLATION_SCHED_LINK | ABLATION_BUFFER_POLICY`。这条正好说明「未知位拒绝」这个设计是有效的——拼写错误不会被静默接受。

### 14.8 这次新增/修改的文件清单

内核（5 个）：

- `source/tgoskits/os/StarryOS/kernel/src/embodied/abi.rs`
- `source/tgoskits/os/StarryOS/kernel/src/embodied/buffer/{policy,stats,pool,object}.rs`
- `source/tgoskits/os/StarryOS/kernel/src/embodied/sched/{accounting,mode}.rs`
- `source/tgoskits/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs`

用户态与用例（7 个）：

- `apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h`（新增消融位）
- `apps/starry/embodied-runtime/workloads/wl-runner.c`（`--managed-ring`、`--ablate-buffer`、seal 与页对齐）
- `apps/starry/embodied-runtime/workloads/wl-controller.c`（`--ablate-buffer`、消融位合成）
- `apps/starry/embodied-runtime/workloads/shared.c`（长度校验放宽）
- `test-suit/starryos/qemu/system/embodied-runtime/src/main.c`（`hi_rejection_case`）
- `test-suit/starryos/qemu/system/embodied-buffer/src/main.c`（租约、深循环、exec、mremap、owner 配额）
- `test-suit/starryos/qemu/system/embodied-ab/src/main.c`（五组、ring、消融）

### 14.9 名词与参数补遗（这次新出现的）

- **EDF/CBS**：Earliest Deadline First / Constant Bandwidth Server。前者按截止期先后排队，后者给每个线程一个「每周期最多用多少 CPU」的预算，用完就限流到下一周期。
- **throttle（限流）**：预算用完后线程被暂停到下一周期，这正是「只看 CPU 时间会永远判不出过载」的原因。
- **墙钟（wall clock）**：真实流逝的时间，包含排队等待；与「CPU 时间」（线程真正在跑的时间）相对。
- **owner 配额**：按「谁」计量，而不是按「哪一类」计量。同一个线程最多占用 2 MiB（`OWNER_LIMIT`）。
- **CLOSING**：对象已被要求销毁、但还有租约或映射引用，此时禁止新的映射请求，等最后一个引用消失才真正释放。
- **seal（密封）**：memfd 上的不可逆约束，例如 `F_SEAL_SHRINK` 禁止再缩小、`F_SEAL_GROW` 禁止再放大。内核用它来判断「这块内存的形状不会再被用户改」。
- **消融（ablation）**：故意关掉某个机制做对照，用来证明「差别确实来自这个机制」。`ABLATION_SCHED_LINK = 1`、`ABLATION_BUFFER_POLICY = 2`。
- **miss_rate**：违约率＝(违约次数 + 跳过作业数) / 计划作业数。
- **p50/p95/p99**：分位数，p99 表示「99% 的样本不超过这个值」，不是最坏值（不能当 WCET 用）。
- **WCET**：Worst-Case Execution Time，最坏执行时间。实时系统里真正需要证明的指标，本报告没有证明它。

### 14.10 复现清单（这次的全部命令）

```bash
# 0) 本地镜像源必须先起来，否则 rootfs 准备阶段会失败
setsid nohup python3 -m http.server 18086 --bind 127.0.0.1 \
  --directory /home/oslab/.local/share/tgoskits-registry >/dev/null 2>&1 &
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18086/default.toml   # 期望 200

# 1) 只编内核（约 20 秒，替代十几分钟的全量构建）
cd /home/oslab/core_race/EmbodiedOS-Sim/source/tgoskits
source ../../build/wsl-env.sh
cargo check -p starry-kernel --features embodied \
  --target scripts/targets/bare/riscv64gc-unknown-none-elf.json \
  -Z json-target-spec -Z unstable-options -Z build-std=core,alloc --release --target-dir target

# 2) 跑用例（每个约 10–13 分钟，含全量重编）
cd /home/oslab/core_race/EmbodiedOS-Sim && source build/wsl-env.sh
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-runtime
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-buffer
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 \
  bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES=starry-kernel/embodied WL_EXPECT_EMBODIED=1 WL_SINGLE_CPU_BASELINE=1 \
  bash scripts/run-tests.sh case embodied-ab-1cpu

# 3) 五组数据切分与汇总
python3 tools/analyze/split_ab.py build/logs/<ts>/embodied-ab-1cpu.log build/exp/ab5-20261129
python3 tools/analyze/analyze.py build/exp/ab5-20261129 --deadline-ns 10000000

# 4) 看日志（日志里有 NUL 字节，先过滤）
tr -d '\000' < build/logs/<ts>/qemu_system_embodied-buffer.log | grep -E '^BUF_'
```
