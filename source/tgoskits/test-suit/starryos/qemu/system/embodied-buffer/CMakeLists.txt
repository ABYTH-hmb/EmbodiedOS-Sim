cmake_minimum_required(VERSION 3.20)
project(test-embodied-buffer C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../../.." ABSOLUTE)
add_executable(test-embodied-buffer src/main.c
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/libembodied/libembodied.c")
target_include_directories(test-embodied-buffer PRIVATE
    "${TGOSKITS_ROOT}/apps/starry/embodied-runtime/libembodied/include")
target_compile_options(test-embodied-buffer PRIVATE -Wall -Wextra -Werror)
install(TARGETS test-embodied-buffer RUNTIME DESTINATION usr/bin/starry-test-suit)
