cmake_minimum_required(VERSION 3.20)
project(test-embodied-ab C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../../.." ABSOLUTE)
# Installs wl-runner / wl-controller / wl-sensor / wl-perception / wl-background
# into /usr/bin, exactly like the contract case does.
add_subdirectory("${TGOSKITS_ROOT}/apps/starry/embodied-runtime"
                 "${CMAKE_CURRENT_BINARY_DIR}/runtime")
add_executable(test-embodied-ab src/main.c)
target_compile_options(test-embodied-ab PRIVATE -Wall -Wextra -Werror)
target_link_options(test-embodied-ab PRIVATE -static -no-pie)
install(TARGETS test-embodied-ab RUNTIME DESTINATION usr/bin/starry-test-suit)
