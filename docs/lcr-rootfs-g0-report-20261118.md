# lcr rootfs / 测试入口接入与 G0 数据验收报告

开发开始2026-11-17，完成验证与交付2026-11-18（北京时间）。仓库`/home/oslab/core_race/EmbodiedOS-Sim`，本次起点`287f90e`，本地lcr分支；与《lcr原生A/B实现报告》配套阅读。

## 1. 本次完成的事情及结论

已完成逐用例rootfs安装、单CPU原生A/B测试入口、原四CPU回归、最小embodied feature开关和G0机器验收。**G0明确四项证据通过；CPU严格精度仍有保留项，完整跨架构Clippy矩阵因环境工具链不足未完成。** 两类限制在日志和报告中单独保留。

rootfs和测试入口使“源码已写好、Ubuntu可运行”变成“本次静态RISC-V程序确实装入客机，并由项目入口实际执行”。G0检查则把启动、用例发现、A/B数据和feature开关这几类证据连接起来，避免只凭一条绿色汇总宣布全部完成。

G0的四项检查按PLAN.md和GUIDE.md明确清单执行。**它不替代上一阶段尚未稳定达标的CPU精度要求，也不表示整个项目或完整P0已无保留项。** 本次未执行完整535项system回归，不把未执行项写成通过。

## 2. 为什么需要接 rootfs 与测试入口

交叉编译只证明能生成目标程序；它不能证明guest镜像包含最新二进制、测试确实被发现、所需系统调用可用，或内部失败能使最外层命令失败。

本次复用原CMake安装、应用源码指纹、现有测试程序和namespace运行器。测试镜像中安装wl-runner、wl-sensor、wl-perception、wl-controller、wl-background，以及测试用fixture和`/usr/bin/starry-test-suit/embodied-controller-test`。客机通过X_OK检查五个正式程序的可执行性，然后运行所有目标场景。

这是**逐用例rootfs副本**，不是修改基础镜像并让所有普通guest自动获得wl程序。QEMU磁盘写入采用测试默认discard/snapshot隔离；基础rootfs与原projects副本保持原状。复现应使用本报告的测试入口；普通run-baseline.sh打开的基础shell不等同于已注入本轮程序的用例镜像。

## 3. 入口装配与生命周期

原4CPU入口继续使用`qemu/system/embodied-runtime`。新的`embodied-baseline`入口只为满足原生Deadline在线域约束，构建和QEMU均为1CPU；两者复用同一C测试工程和common/starry_system_test_runner.cmake。

新入口采用C文件注入流水线，当前QEMU配置使用shell_check_steps执行`/usr/bin/starry-run-system-tests`。运行器为测试程序建立PID与mount namespace，挂载局部procfs，超时/退出后清理后代。没有用普通shell后台化替代隔离，没有为每个内部场景单独启动QEMU。

初版配置按过时文档用了shell_init_cmd，当前工具明确拒绝该键；已按现有cpu-concurrency用例迁移，保留解析失败日志。该次失败发生在启动前，不能计为guest运行成功或失败样本。没有修改公共axbuild工具来兼容旧字段。

## 4. 最小 embodied feature 开关

当前基线骨架原先无条件编译并暴露`/dev/embodied`，没有G0要求的双向开关。用户已明确授权本次补上hmb名下相关文件的最小门控。

| 文件 | 最小改动 |
| --- | --- |
| os/StarryOS/kernel/Cargo.toml | 声明embodied=[]。 |
| os/StarryOS/starryos/Cargo.toml | 声明embodied透传starry-kernel/embodied。 |
| os/StarryOS/kernel/src/root.rs | embodied模块声明加cfg(feature="embodied")。 |
| os/StarryOS/kernel/src/pseudofs/dev/mod.rs | 设备模块声明及register调用分别加同一cfg。 |

现在默认关闭；通过`FEATURES=embodied`由项目构建入口显式开启。run_guest.py的`--embodied-feature off|on`统一设置构建features、客机测试期待和缓存指纹，不临时改公共build配置。开启后沿用原骨架协议，没有新增ioctl、改变布局、修改调度器或实现混合关键级资源管理。

**兼容性变化**：此前无条件存在的设备，现在在默认关闭构建中不存在；依赖它的调试/用户程序必须显式开启feature。旧程序在off状态应得到明确ENOENT，不能假装设备已可用。回滚为还原本次提交并重建同版本内核/rootfs，不涉及持久数据迁移。

## 5. 如何直接验证开关，而不只看日志

`tests/g0_contract.c`先核对五个正式程序可执行，再执行：

- off：open `/dev/embodied`必须失败，errno必须ENOENT；其他失败不算通过。
- on：实际open成功，直接syscall ioctl命令1(GET_VERSION)返回8字节且版本1；命令2(GET_INFO)返回32字节且其abi_version等于版本1，随后close。

这里只读取现有版本和统计快照，不提交job、不修改计数。8/32是既有私有设备ABI的返回值，不能误套“所有ioctl成功均返回0”的假设。设备存在本身不等于注册、配额或调度管理完成。

## 6. G0四项及数据格式检查

| G0项目 | 机器检查到的证据 | 结果 |
| --- | --- | --- |
| 固定基座与串口启动/所选测试 | 固定upstream记录、工具/镜像摘要、3份真实启动日志，所选程序total=1/passed=1/failed=0 | 通过 |
| 测试清单与发现 | --list中有embodied-baseline与qemu/system；定向命令实际选择并执行对应程序 | 通过 |
| A/B各至少1run | 单CPUoff主基线A/B各1轮，另有on回归数据，完整CSV/元数据/源码/预算匹配 | 通过 |
| 骨架feature开/关编译和回归 | off节点ENOENT；on两项只读ioctl与ABI通过，负载画像和原生策略一致 | 通过 |

实际机器结果：`G0_FOUR_ITEMS_PASSED cpu_accuracy_all_within_10_percent=false`。前半是本次明确四项清单，后半保留未解决的严格CPU精度问题。它不是“所有风险均已关闭”的总体承诺。


`tests/check_g0.py`检查完整off/on/SMP日志与测试清单。每条CONFIG都按元数据解析并核对源码，不能靠只匹配合法SHA的正则忽略坏身份。两种feature配置分别先验证各自A/B画像一致，再跨feature比较Controller、Background、RUNNER画像与策略，避免因工作负载不同造成假回归结论。

所有CSV继续使用既有v1列：job八列、frame十列；原始日志保留初始化、子进程回收、策略回读与设备探测。数据校验重算CPU总量、late/skipped、计划网格、CRC、帧数/丢新帧及复制字节，核对A/B预约和CPU mask。校验失败返回非零，不能先创建看起来成功的导出目录。

新增组别、预算、亲和性和native回读位于元数据，不向CSV列插入实现细节。xmj的旧解析器需按lcr规范对齐新元数据，尚无外部确认；本次不修改其工具或替他宣布验收。

## 7. 实际执行与结果

最终验收共3场成功启动，每场1个test program、23个内部场景、4个合同检查（ring/IO/Background/rootfs），并有1个设备开关证明。四CPU的baseline-B是要求在GO前拒绝的负例，不能算作正向Deadline成功。

| 配置 | feature | 内部场景 | 合同/设备检查 | 构建准备及运行总时长 | QEMU阶段 |
| --- | --- | --- | --- | --- | --- |
| 1CPU | off | 23/23 | 4项合同与设备证明通过 | 262.35s | 23.13s |
| 1CPU | on | 23/23 | 4项合同与设备证明通过 | 253.87s | 22.63s |
| 4CPU | off | 23/23 | 4项合同与设备证明通过 | 257.35s | 20.55s |

开发阶段另有1次4CPU失败启动，用于发现原生在线域约束；另1次旧配置解析失败未启动guest。正式验收的三场分别覆盖互斥CPU拓扑或feature状态，其他兼容场景都复用已有批次，没有为每个内部场景单独启动。没有隐藏失败或把整个535项清单写成已执行。

Ubuntu行为/验收测试共23个方法通过；五个当前身份RISC-V程序均确认静态ELF，无INTERP/NEEDED。cargo fmt已执行，本次改动的两个Rust文件定向检查通过。项目Clippy的完整88项矩阵因AArch64工具链缺失未完成；特殊配置例外下，本次RISC-V两个软件包feature off/on定向Clippy均通过（38.01s/8.34s）。

全日志CPU严格校准off/on/SMP均返回3；主A/B的超差情况见另一份报告。格式有效、工作负载运行成功与精度达标分开记录，不把校准失败洗成0。


## 8. 验收器自身如何防止假绿

格式化记录：已执行cargo fmt；定向rustfmt检查本次两个Rust文件时关闭子模块递归，检查通过。额外递归检查暴露未修改子模块的既有格式差异，完整日志保留，未将其伪报全树通过，也未扩大修改范围。

host保留Controller7项、runner5项、SPSC/CSV2项、loads5项，新增native接口2项；成对数据与G0验收器各增加1个行为方法，总计23个方法。新增测试按行为组织，不把每个参数或字段单独变成一个用例。

原生接口先取得“baseline参数未实现”的红灯，再验证真实Linux设置/回读和不可用CPU在GO前失败、全部回收。正向Deadline成功仍由真实Starry guest证明，host不冒充guest证据。

A/B校验器用真实guest日志验证通过，再修改B预算、回读policy、源码身份，必须拒绝且不落成功产物。G0校验器去除off设备证明、破坏非A/B的源码身份、改变on侧两组Background画像，均必须拒绝。

独立只读审查发现：原4CPU负例初版仅期待“失败”，可能把GO后的任意故障当成准入拒绝；已补epoch=0、所有start=0、无native成功集合、无CSV和全部回收。审查还发现验收器可能忽略格式异常源码或遗漏跨开关工作画像，已用同一真实日志的红绿证据修复。审查没有代替本地运行。

## 9. 如何复现与提交验收

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
cd source/tgoskits
cargo xtask starry test qemu --arch riscv64 --list
python3 apps/starry/embodied-runtime/tests/run_guest.py --single-cpu --embodied-feature off --log ../../build/logs/native-g0-off-20261117.log
python3 apps/starry/embodied-runtime/tests/run_guest.py --single-cpu --embodied-feature on --log ../../build/logs/native-g0-on-20261117.log
python3 apps/starry/embodied-runtime/tests/run_guest.py --embodied-feature off --log ../../build/logs/native-g0-smp-20261117.log
cargo xtask clippy --package starry-kernel --package starryos
```

上述Clippy命令实际会展开88项跨架构矩阵，当前环境在首项AArch64检查因缺少aarch64-linux-musl-gcc而中止，不能说完整矩阵通过。已检查axbuild的ClippyArgs与cargo_invocation实现，CLI没有目标/feature组合筛选参数；按照AGENTS允许的“任务工具没有相应特殊配置入口”例外，使用与其相同的bare target/JSON/build-std/no-deps/-D warnings规则，对本次RISC-V两个软件包进行off/on定向检查。实际结果见第7节。

```bash
CARGO_UNSTABLE_JSON_TARGET_SPEC=true cargo clippy --no-deps -p starry-kernel -p starryos --target scripts/targets/bare/riscv64gc-unknown-none-elf.json -Z json-target-spec -Z build-std=core,alloc -- -D warnings
CARGO_UNSTABLE_JSON_TARGET_SPEC=true cargo clippy --no-deps -p starry-kernel -p starryos --features starryos/embodied --target scripts/targets/bare/riscv64gc-unknown-none-elf.json -Z json-target-spec -Z build-std=core,alloc -- -D warnings
```

同一工作区不得并行两场QEMU。前两次是互斥feature，第三次是互斥CPU拓扑；其余兼容场景均复用各自同一次启动。第一次新build配置可能需要较长重编译，不能只依据等待时间判失败。

从仓库根目录运行四项机器检查（重跑需换未存在输出文件）：

```bash
APP=source/tgoskits/apps/starry/embodied-runtime
python3 "$APP/tests/check_g0.py" --off-log build/logs/native-g0-off-20261117.log --on-log build/logs/native-g0-on-20261117.log --smp-log build/logs/native-g0-smp-20261117.log --list-log build/logs/native-test-list-20261117.log --expected-source-sha e5040e02cab76523de7a526269d1e550483c26c35ed8a8a149f9f8de7c19a3b1 --out build/g0-recheck.json
```

代码、测试、规范、两份报告纳入本地lcr提交，原始日志/CSV/manifest放材料包。提交哈希另记delivery.json，避免报告嵌入自身提交号造成循环。未推送、未合并到main，也未发送给hmb/xmj；材料已整理为可审阅交付。

## 10. 结果说明与下一步

本次让lcr的用户态基线具备统一入口和可追溯证据，后续修改可以重复执行，发现安装陈旧、未运行用例、预算不一致或feature接线错误。它不能证明整个Embodied内核创新已实现。

CPU1ms严格误差、正式>=10独立run、真实感知/控制闭环、受管quota/句柄/lease、三项创新与消融实验仍未完成。原生Deadline本次在1CPU在线域验证；4CPU内仅绑CPU0会被原生约束拒绝，需要与hmb确定后续拓扑方案。即使G0四项通过，也应向队伍明确保留CPU校准风险。

下一步先交付本次身份/预算/拓扑/CSV规范给队友审阅，处理CPU误差和正式实验条件，再进入受管接口设计与缓冲区内核机制。不把测试入口完整等同于内核资源隔离完成。

## 11. 系统调用使用范围与兼容性记录

本次新增的是用户态调用与设备编译门控，不重写系统调用实现。下表只记录本任务直接使用的范围，不能据此宣称完整Linux ABI兼容；源码编号以RISC-V64为准。

| 系统调用/编号 | Linux 基准与稳定链接 | Linux 可观察语义 | StarryOS 入口与调用链 | 实现结论 | 测试与证据 |
| --- | --- | --- | --- | --- | --- |
| sched_setattr / riscv64 274 | [Linux v6.12](https://github.com/torvalds/linux/blob/v6.12/kernel/sched/syscalls.c) | 设置线程策略，Deadline受权限与在线域/带宽准入；不是无条件成功 | syscall/task/schedule.rs → parse_sched_attr/apply_scheduler_update → ThreadHandle → root_domain/owner rq；状态属线程与调度域 | 无法确认 | 本轮直接证明pid0、v1、Fair/DL指定参数及SMP拒绝；未穷举错误顺序与所有flags。 |
| sched_getattr / riscv64 275 | [Linux v6.12](https://github.com/torvalds/linux/blob/v6.12/kernel/sched/syscalls.c) | 读取线程调度属性到给定大小结构 | sys_sched_getattr → scheduler_policy/reset元数据 → Vm写回 | 无法确认 | 本轮56B有效路径回读与预约一致，未覆盖全部旧结构/用户指针语义。 |
| sched_setaffinity / riscv64 122 | [Linux v6.12](https://github.com/torvalds/linux/blob/v6.12/kernel/sched/syscalls.c) | 限定允许CPU，受目标/权限与调度约束 | sys_sched_setaffinity → scheduler_task/permission → set_affinity_and_wait | 无法确认 | 当前peer绑定与错误传播有直接证据，未声称跨任务/所有竞争兼容。 |
| sched_getaffinity / riscv64 123 | [Linux v6.12](https://github.com/torvalds/linux/blob/v6.12/kernel/sched/syscalls.c) | raw接口返回写出mask的字节数，区别于libc包装 | sys_sched_getaffinity → ThreadHandle.affinity → Vm写回 | 无法确认 | 检查raw返回>0和完整单CPU mask，未穷举各种长度。 |

“无法确认”指完整Linux兼容性未在本任务范围内证明，不表示本轮已验证的有效路径失败。设备GET_VERSION/GET_INFO属于既有私有ABI，与通用Linux ioctl号没有同一语义；编号及返回字节数以上述设备源和直接guest测试为准。

## 12. 专有名词与缩写

| 名词 | 说明 |
| --- | --- |
| rootfs | Root File System，客机根文件系统，承载程序、libc、配置及设备访问路径。 |
| CMake / install / staging | 构建工具/安装规则/装入镜像前的暂存目录。 |
| static ELF / musl / cross compile | 静态可执行文件/所用C运行库/在host为另一CPU架构编译。 |
| xtask / wrapper / pipeline | 项目统一任务入口/构建运行配置容器/文件注入流程。 |
| shell_check_steps | 当前QEMU分步命令及成功检查配置；shell_init_cmd已被移除。 |
| namespace / PID / procfs | 隔离的系统视图/进程编号/进程信息文件系统；本次隔离PID与挂载。 |
| feature / cfg / Cargo | 功能开关/条件编译/所用Rust包和构建工具。 |
| G0 / P0 / gate | 基础证据门禁/基座阶段/必须满足的检查集合。 |
| ioctl / ABI / ENOENT | 设备控制调用/二进制接口/节点不存在错误。 |
| GET_VERSION / GET_INFO | 读取设备协议版本/读取现有统计快照。 |
| discard / snapshot / cache | 丢弃测试磁盘写入/临时写入隔离/构建产物缓存，三者不等价。 |
| SHA-256 / fingerprint / manifest | 内容摘要/输入指纹/身份与运行配置清单。 |
| Clippy / rustfmt | Rust静态检查器/格式化工具；它们不代替guest运行。 |
| smoke / regression / run | 冒烟连通检查/回归验证/一次独立实验，不把同run内周期当独立重复。 |
| vCPU / SMP / root domain | 虚拟CPU/对称多处理配置/调度资源域。 |
| raw / CSV / schema / NA | 原始数据/逗号分隔数据/格式契约/不适用。 |
| CPU / RSS / quota / lease | 处理器/驻留集/配额/在途租约，本次入口接入没有实现后三者的受管机制。 |

## 13. 交付材料与身份

组合生产源码SHA-256：`e5040e02cab76523de7a526269d1e550483c26c35ed8a8a149f9f8de7c19a3b1`。工具：QEMU emulator version 8.2.2，riscv64-linux-musl-gcc (GCC) 11.2.1 20211120，rustc 1.100.0-nightly (a69a63265 2026-09-03)，cmake version 3.31.6。guest RAM512M，正向A/B为1vCPU，SMP拒绝回归4vCPU。upstream冻结原文、基础镜像archive SHA-256及三场内核ELF摘要保存在environment.json与*-kernel-elf.json。

- `build/native-evidence-20261117/g0-check.json`：四项机器检查、逐组摘要、CPU误差和全部原始日志摘要。
- `build/logs/native-test-list-20261117.log`：实际发现清单。
- `build/logs/native-g0-{off,on,smp}-20261117.log`：3场原始串口/构建/执行日志。
- `build/logs/native-g0-regression-red-20261118.log`与`native-g0-validator-20261118.log`：验收器两项漏检的同一测试红绿记录。
- `build/logs/native-clippy-20261118.log`：完整矩阵在首项因工具链缺失失败；`native-clippy-riscv-{off,on}-20261118.log`：本次目标定向通过。
- `build/logs/native-rustfmt-recursive-baseline-20261118.log`：未修改子模块既有格式差异；`native-rustfmt-20261118.log`：两个修改文件定向通过。
- `build/native-evidence-20261117/source-manifest.json`与交付包`SHA256SUMS.json`：源码/材料身份。
- `artifacts/embodied/20261118-native-ab-g0/`：按项目归档目录保存；该目录仅本地忽略，原始CSV不纳入git。

Windows交付：`D:\core`下的两份MD报告和材料ZIP。zip附本地提交patch及delivery.json，并进行解包摘要、源码组合身份、数据和G0验收器复核。两份报告属于同一已验证集成改动，提交不拆成中间不可运行状态。


本次按用户要求检查额度：11/17晚窗口接近上限后保存检查点并暂停，24点复查仍不足，实际00:31:57重置后恢复。没有花费免费重置credit；等待不计为实现或测试性能耗时。
