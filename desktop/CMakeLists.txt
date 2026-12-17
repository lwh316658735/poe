cmake_minimum_required(VERSION 3.25)
project(PoeDesktop LANGUAGES CXX)

if(NOT WIN32 OR NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
    message(FATAL_ERROR "PoeDesktop targets Windows x64")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
add_compile_definitions(UNICODE _UNICODE WIN32_LEAN_AND_MEAN NOMINMAX _WIN32_WINNT=0x0A00)
if(MSVC)
    add_compile_options(/utf-8 /W4)
else()
    add_compile_options(-Wall -Wextra)
    add_link_options(-static)
endif()

include(FetchContent)
set(JSON_BuildTests OFF CACHE INTERNAL "")
set(JSON_Install OFF CACHE INTERNAL "")
FetchContent_Declare(nlohmann_json
    URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
    URL_HASH SHA256=42f6e95cad6ec532fd372391373363b62a14af6d771056dbfc86160e6dfff7aa
)
FetchContent_MakeAvailable(nlohmann_json)

set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS workflow-ports.json)
file(READ "${CMAKE_CURRENT_SOURCE_DIR}/workflow-ports.json" POE_FLOW_PORTS)
configure_file(native/flow_ports.hpp.in flow_ports.hpp @ONLY)

add_library(poe_core STATIC
    native/config.cpp native/coordinate_capture.cpp native/workflow.cpp native/flow_graph.cpp native/items.cpp native/map_analysis.cpp
    native/digit_ocr.cpp native/ocr_fonts.cpp native/ocr_profile.cpp native/ocr_monitor.cpp native/ocr_capture.cpp native/flask.cpp
    native/platform.cpp native/task_execution.cpp native/engine.cpp
)
target_include_directories(poe_core PUBLIC native PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
target_link_libraries(poe_core PUBLIC nlohmann_json::nlohmann_json user32 PRIVATE gdi32)

include(CTest)
if(BUILD_TESTING)
    add_executable(poe_core_checks tests/core_checks.cpp)
    target_link_libraries(poe_core_checks PRIVATE poe_core)
    add_test(NAME poe_core_checks COMMAND poe_core_checks)
    add_executable(poe_ocr_checks tests/ocr_checks.cpp)
    target_link_libraries(poe_ocr_checks PRIVATE poe_core)
    add_test(NAME poe_ocr_checks COMMAND poe_ocr_checks)
    add_executable(poe_flask_checks tests/flask_checks.cpp)
    target_link_libraries(poe_flask_checks PRIVATE poe_core)
    add_test(NAME poe_flask_checks COMMAND poe_flask_checks)
endif()

option(POE_BUILD_DESKTOP "Build the WebView2 desktop executable" ON)
if(POE_BUILD_DESKTOP)
    add_subdirectory(native/host)
endif()
