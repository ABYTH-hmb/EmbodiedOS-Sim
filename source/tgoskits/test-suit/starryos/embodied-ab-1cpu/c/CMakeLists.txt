cmake_minimum_required(VERSION 3.20)
project(embodied-ab-1cpu C)
get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../.." ABSOLUTE)
include("${TGOSKITS_ROOT}/test-suit/starryos/qemu/system/common/starry_system_test_runner.cmake")
# 只装 A/B/C/CS 对照用例：单 CPU 入口下原生 SCHED_DEADLINE 的 CPU0 affinity
# 覆盖整个 root domain，B 组才真正拿到 Deadline，而不是在 4 CPU 入口被准入拒绝。
add_subdirectory("${TGOSKITS_ROOT}/test-suit/starryos/qemu/system/embodied-ab" ab-test)
