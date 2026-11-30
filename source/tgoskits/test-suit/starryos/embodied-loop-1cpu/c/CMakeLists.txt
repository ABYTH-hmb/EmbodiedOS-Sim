cmake_minimum_required(VERSION 3.20)
project(embodied-loop-1cpu C)
get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../.." ABSOLUTE)
include("${TGOSKITS_ROOT}/test-suit/starryos/qemu/system/common/starry_system_test_runner.cmake")
# 只装闭环控制用例：单 CPU 入口让受管 HC 线程真正拿到 EDF/CBS 预算
# （4 CPU 入口下原生 SCHED_DEADLINE 的 CPU0 affinity 不覆盖 root domain，会被 EBUSY 拒绝）。
add_subdirectory("${TGOSKITS_ROOT}/test-suit/starryos/qemu/system/embodied-loop" loop-test)
