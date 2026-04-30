cmake_minimum_required(VERSION 3.4)
project(chainsaw_cpp)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Find Python
find_package(Python3 COMPONENTS Interpreter Development REQUIRED)

# Find pybind11
find_package(pybind11 CONFIG QUIET)
if(NOT pybind11_FOUND)
    # Download pybind11 if not found
    include(FetchContent)
    FetchContent_Declare(
        pybind11
        GIT_REPOSITORY https://github.com/pybind/pybind11.git
        GIT_TAG v2.10.4
    )
    FetchContent_MakeAvailable(pybind11)
endif()

# Include directories
include_directories(${CMAKE_SOURCE_DIR}/include)
include_directories(${Python3_INCLUDE_DIRS})

# Source files
set(SOURCES
    src/chainsaw_engine.cpp
    src/tube_amplifier.cpp
    src/digital_processor.cpp
    src/audio_engine.cpp
    src/bindings.cpp
)

# Create the module
pybind11_add_module(chainsaw_cpp ${SOURCES})

# Link libraries
target_link_libraries(chainsaw_cpp PRIVATE Python3::Module)

# Set output directory
set_target_properties(chainsaw_cpp PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/gui
    RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/gui
)

# Install target
install(TARGETS chainsaw_cpp DESTINATION gui)
