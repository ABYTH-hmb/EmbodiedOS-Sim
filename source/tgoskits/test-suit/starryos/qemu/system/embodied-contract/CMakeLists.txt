cmake_minimum_required(VERSION 3.20)
project(embodied-contract-test C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../../.." ABSOLUTE)
add_subdirectory("${TGOSKITS_ROOT}/apps/starry/embodied-runtime"
                 "${CMAKE_CURRENT_BINARY_DIR}/runtime")
add_executable(embodied-controller-test src/main.c
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/tests/runner_contract.c"
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/tests/ring_contract.c"
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/tests/loads_contract.c"
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/tests/g0_contract.c")
target_link_libraries(embodied-controller-test PRIVATE wl-shared)
target_include_directories(embodied-controller-test PRIVATE
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/workloads")
add_dependencies(embodied-controller-test runner-peer-fixture)
install(TARGETS runner-peer-fixture RUNTIME DESTINATION usr/bin)
target_compile_options(embodied-controller-test PRIVATE -Wall -Wextra -Werror)
target_link_options(embodied-controller-test PRIVATE -static -no-pie)
install(TARGETS embodied-controller-test RUNTIME DESTINATION usr/bin/starry-test-suit)

if("$ENV{WL_EXPECT_EMBODIED}" STREQUAL "1")
    target_compile_definitions(embodied-controller-test PRIVATE WL_EXPECT_EMBODIED=1)
else()
    target_compile_definitions(embodied-controller-test PRIVATE WL_EXPECT_EMBODIED=0)
endif()

if("$ENV{WL_SINGLE_CPU_BASELINE}" STREQUAL "1")
    target_compile_definitions(embodied-controller-test PRIVATE WL_SINGLE_CPU_BASELINE=1)
else()
    target_compile_definitions(embodied-controller-test PRIVATE WL_SINGLE_CPU_BASELINE=0)
endif()
