cmake_minimum_required(VERSION 3.20)
project(test-embodied-agent C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
get_filename_component(TGOSKITS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../../.." ABSOLUTE)
# Installs the guest Edge Agent (wl-agent) into usr/bin together with the
# existing runtime programs, so the case can exec it from the rootfs.
add_subdirectory("${TGOSKITS_ROOT}/apps/starry/embodied-runtime" "${CMAKE_CURRENT_BINARY_DIR}/runtime")
add_executable(test-embodied-agent src/main.c)
target_compile_options(test-embodied-agent PRIVATE -Wall -Wextra -Werror)
if(CMAKE_CROSSCOMPILING)
    target_link_options(test-embodied-agent PRIVATE -static -no-pie)
endif()
install(TARGETS test-embodied-agent RUNTIME DESTINATION usr/bin/starry-test-suit)
