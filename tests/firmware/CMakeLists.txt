cmake_minimum_required(VERSION 3.16)
project(afla_firmware_tests CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(AFLA_CORE ${CMAKE_CURRENT_SOURCE_DIR}/../../app/sketch/src)
add_library(afla_core STATIC ${AFLA_CORE}/afla/controller.cpp ${AFLA_CORE}/afla/types.cpp)
target_include_directories(afla_core PUBLIC ${AFLA_CORE})
target_compile_options(afla_core PRIVATE -Wall -Wextra -Werror)

add_executable(test_controller test_controller.cpp)
target_link_libraries(test_controller afla_core)
target_compile_options(test_controller PRIVATE -Wall -Wextra)

enable_testing()
add_test(NAME controller COMMAND test_controller)
