<!--
提交前自查：
1. 本 PR 只解决一个可验收任务，有效代码建议不超过约 500 行（机械生成文件除外）。
2. Commit 前缀符合规范：build / feat(sched) / feat(buffer) / feat(accel) / feat(runtime)
   / feat(semantic) / test / bench / docs / fix
3. 已运行本模块测试，结果如实填写（失败也要写，不许粉饰）。
4. 是否动了共享文件（root.rs、Cargo.toml、embodied/{mod,abi,manager}.rs、
   pseudofs/dev/{embodied.rs,mod.rs}、QEMU build wrapper）？只有 hmb 可以合入这些文件；
   其他人需要新增 UAPI 时先走 docs/embodied/uapi-change-request.md。
-->

## 关联任务

<!-- 看板任务编号或 Issue 编号，例如看板 [P2·11/22·xmj] 或 #123 -->

## 目标

<!-- 解决哪个可验收任务，达到什么标准算完成 -->

## 修改文件

<!-- 列出全部修改/新增的文件路径 -->

## 新增/修改接口

<!-- 新增或变更的 UAPI、函数签名、数据结构；没有写"无" -->

## 运行命令

<!-- 复现本 PR 验证所需的确切命令，例如：
     cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-accel -->

## 预期结果

## 实际结果

<!-- 通过/失败/部分通过；失败时附关键输出 -->

## 风险与回滚方法

<!-- 最坏情况是什么；出问题如何回滚（revert commit / feature 开关 / 配置还原） -->

## 是否影响其他成员

<!-- 影响谁的模块、是否需要对方同步操作；无影响写"无" -->
