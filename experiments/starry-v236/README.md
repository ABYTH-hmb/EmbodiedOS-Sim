# StarryOS 双核 v236 正式实验源码快照

本目录保留 2026 年 12 月 20 日 07:30:46（北京时间）锁定的 Opt1+Opt2 双核版。内核版本、调度与平台优化已经冻结。核验范围为源码、实验定义和已经结束的固定四步两组实测。快照不代表整个 705 项矩阵已经通过。

## 版本与结果

- 运行内核的 SHA-256 摘要为 `5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96`。KVM 为 Linux 内核提供的硬件虚拟化，客机为 x86-64 StarryOS，2 个虚拟处理器、4096 MiB 内存，物理求解上限 3 秒。物理仿真和试次调度在 Linux 宿主运行。
- 仓库中的 `source/tgoskits` 维持对照基线。实跑内核使用独立树。与基线相比有 8 个源码文件不同，包括继承的 TCP 传输、图像缓冲池和本轮 6 个内核文件，详见 [version.json](version.json)。[kernel236/src](kernel236/src) 保存完整替换文件。[starry236.patch](kernel236/starry236.patch) 只描述相对上一个内核基底的增量，单独套用无法从仓库基线还原完整版本。
- [锁版记录](已锁版.json)、[构建参数与摘要](kernel236/build/seal.json)、[正式矩阵](formal-241/matrix.json) 和 [调度适配说明](formal-241/dispatch-fixed-cpu01/manifest.json) 保留原实验路径与原始摘要。双核负载审核要求每个线程的用时不超过采样窗口，合计不超过双核容量，且四项干扰同轮生效。调度适配没有改变内核或物理门槛。
- [正式入口](formal-241/resume_fixed_cpu01.py) 和各阶段代码取自锁版时的实验目录与后续审核适配。平台脚本分别保留在 [scripts/bench](../../scripts/bench)、[platform/guest/patches](../../platform/guest/patches) 和 [build/bench/D2-opt2-integration](../../build/bench/D2-opt2-integration)。部分旧脚本是锁版校验依赖。
- 截至 16:44:17，已归档 56 个试次目录、115/705 条判定，106 通过、9 失败。并发及时性失败 2 条、急停严格判定失败 5 条、自然语言满载双箱失败 2 条。资格试验、对照候选和旧复验不计入正式总数。仍有 590 条待测。

### 固定四步搬运

每轮执行空载导航、抓取、携物导航、放置。下表列十轮的中位数。耗时和首动统计所有提交，落点只统计严格通过的箱子。两版均保持同一求解预算，处理器数量不同。

|工况|版本|严格通过|整箱耗时（秒）|首动（秒）|落点误差（毫米）|
|---|---|---:|---:|---:|---:|
|空闲|原联合单核|10/10|191.006|5.480|1.860|
|空闲|v236 双核|10/10|179.240|5.033|1.633|
|满载|原联合单核|6/10|423.669|31.982|1.904|
|满载|v236 双核|10/10|236.212|14.235|1.326|

[满载对照分析](formal-241/固定四步满载正式对照.md)包括仍落后的导航误差和平滑度。空闲版相对原联合改善，但仍慢于 Opt2 历史十轮的 170.522 秒，误差也高于其 1.611 毫米。可查[空闲五组对照](formal-241/固定四步-idle-10轮五组对照.csv)、[空闲逐轮记录](formal-241/固定四步-idle-10轮逐项核验.json)、[满载五组对照](formal-241/固定四步-S4-10轮五组对照.csv)和[满载逐轮记录](formal-241/固定四步-S4-10轮逐项核验.json)。固定四步不经过自然语言生成，不可直接当作自然语言成功率。

## 离线核验和还原源码

在干净的 Linux 检出目录根部执行。需要 Python 3 和 Git。第一条只读验证新增文件摘要、基线、锁版、矩阵和固定四步数据。第二条在仓库外的新目录中导出构建树，目标存在时停止。请使用空闲磁盘中尚不存在的路径。

```bash
python3 -B experiments/starry-v236/verify.py
python3 -B experiments/starry-v236/verify.py --export-kernel "$HOME/starry-v236-kernel"
```

以下为原构建参数。要构建需预先安装仓库指定的 Rust 工具链、x86_64-linux-musl 工具和离线依赖，参见 [build236.py](kernel236/build236.py)。不同构建路径和工具版本可能影响最终文件摘要。

```bash
cd "$HOME/starry-v236-kernel"
export PATH="$HOME/.cargo/bin:$HOME/local/bin:$PATH"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=3 MALLOC_ARENA_MAX=2
export FEATURES=starry-kernel/embodied
cargo xtask starry build --preset qemu-x86_64 --smp 2
```

此快照不含运行密钥、私有配置、磁盘镜像、编译产物、实时锁、未完成的试次目录或完整原始轨迹。历史实验脚本依赖原有客机与宿主环境、场景、预置镜像、运行档案及机器上的调度状态。请勿将原环境的续跑脚本当作全新部署入口。离线核验只能证明文件和归档指标的一致性，不会调用云端或启动机器人。
