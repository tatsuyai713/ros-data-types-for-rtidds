cmake_minimum_required(VERSION 3.16.3)
project(ros_data_types_for_rtidds LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 14)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
add_compile_options(-Wno-narrowing -Wno-deprecated-declarations)

set(NDDSHOME "$ENV{NDDSHOME}" CACHE PATH "RTI Connext DDS installation")
set(CONNEXTDDS_ARCH "$ENV{CONNEXTDDS_ARCH}" CACHE STRING "RTI Connext target architecture")
if(NOT NDDSHOME)
    message(FATAL_ERROR "NDDSHOME is not set. Source an RTI rtisetenv script first.")
endif()
if(NOT CONNEXTDDS_ARCH)
    message(FATAL_ERROR "CONNEXTDDS_ARCH is not set. Source an RTI rtisetenv script first.")
endif()

find_program(RTIDDSGEN_EXECUTABLE rtiddsgen HINTS "${NDDSHOME}/bin" REQUIRED)
find_package(Python3 COMPONENTS Interpreter REQUIRED)
include_directories(
    "${NDDSHOME}/include"
    "${NDDSHOME}/include/ndds"
    "${NDDSHOME}/include/ndds/hpp")
link_directories("${NDDSHOME}/lib/${CONNEXTDDS_ARCH}")
add_compile_definitions(RTI_UNIX RTI_LINUX)

# Keep the existing per-package CMake files backend-neutral by satisfying
# their historical transport target names with the RTI Modern C++ runtime.
add_library(fastrtps INTERFACE)
target_link_libraries(fastrtps INTERFACE nddsmetp nddscpp2 nddsc nddscore dl m pthread rt)
add_library(fastdds INTERFACE)
target_link_libraries(fastdds INTERFACE fastrtps)
add_library(fastcdr INTERFACE)

add_subdirectory(src)
