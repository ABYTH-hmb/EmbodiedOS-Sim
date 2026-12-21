# StarryOS 自然语言单箱候选 v172c

此目录保留独立复测使用的源码差异。原工作区和原镜像保持不动。默认不应用补丁。

- `language-only.patch` 涉及地图查询、方案生成的工具说明和上位机读取活动方案时的断连处理。只允许在原期限内额外读取一次。不重发用户输入、审批或物理指令。
- `manifest.json` 记录应用前后每个文件、补丁、原镜像、候选镜像和内核的 SHA-256 内容摘要。已在临时副本上验证应用补丁和反向还原，未对原工作区应用。
- 只检查适用性时，在仓库根目录执行 `git apply --check scripts/bench/candidates/nl172/language-only.patch`。这一步不会改文件，也不会构建或启动实验。
- 现有试次使用独立客机和独立客户端副本。只应用源码补丁不足以重建已登记的镜像。构建依据保存在 `build/bench/D2-opt2-integration/postcompare/serial-v135/nl172` 的 `source.json`、`build.json` 和 `registration.json`。镜像由原搬运盘派生，仅替换语义服务。启动、审批和实测须沿用原受控流程，不要复用已有试次目录。
- 满载 v177a 的状态传输、放置偏差的离线估算均不在这个补丁中。单箱结果和其他工况须分开验收。详见[复测报告](../../../../docs/StarryOS_自然语言实测与优化保留_v183.md)。
