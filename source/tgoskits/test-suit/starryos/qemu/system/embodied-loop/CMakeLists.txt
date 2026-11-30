cmake_minimum_required(VERSION 3.20)
project(test-embodied-loop C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../../.." ABSOLUTE)
set(RUNTIME "${TGOSKITS_ROOT}/apps/starry/embodied-runtime")

add_executable(test-embodied-loop src/main.c "${RUNTIME}/libembodied/libembodied.c")
target_include_directories(test-embodied-loop PRIVATE "${RUNTIME}/libembodied/include")
target_compile_options(test-embodied-loop PRIVATE -Wall -Wextra -Werror)
target_link_options(test-embodied-loop PRIVATE -static -no-pie)
target_link_libraries(test-embodied-loop PRIVATE m)
install(TARGETS test-embodied-loop RUNTIME DESTINATION usr/bin/starry-test-suit)
