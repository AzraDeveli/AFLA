cmake_minimum_required(VERSION 3.16)
project(afla_mcu_sim CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE RelWithDebInfo)
endif()

find_package(gz-transport13 REQUIRED)
find_package(gz-msgs10 REQUIRED)

# The very same firmware core that is flashed to the UNO Q.
set(AFLA_CORE ${CMAKE_CURRENT_SOURCE_DIR}/../../app/sketch/src)
add_library(afla_core STATIC ${AFLA_CORE}/afla/controller.cpp ${AFLA_CORE}/afla/types.cpp)
target_include_directories(afla_core PUBLIC ${AFLA_CORE})
target_compile_options(afla_core PRIVATE -Wall -Wextra -Werror)

add_executable(afla_mcu_sim main.cpp gz_hal.cpp tcp_bridge.cpp)
target_link_libraries(afla_mcu_sim afla_core gz-transport13::core gz-msgs10::core pthread)
target_compile_options(afla_mcu_sim PRIVATE -Wall -Wextra)
