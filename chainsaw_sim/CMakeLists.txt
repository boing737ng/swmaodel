cmake_minimum_required(VERSION 3.15)
project(chainsaw_cpp)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Find Python
find_package(Python3 COMPONENTS Interpreter Development REQUIRED)

# Find pybind11 - try multiple methods for Windows compatibility
find_package(pybind11 CONFIG QUIET)

if(NOT pybind11_FOUND)
    # Try to find pybind11 headers from pip installation
    execute_process(
        COMMAND ${Python3_EXECUTABLE} -c "import pybind11; print(pybind11.get_include())"
        OUTPUT_VARIABLE PYBIND11_INCLUDE_DIR
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )
    
    if(EXISTS "${PYBIND11_INCLUDE_DIR}/pybind11/pybind11.h")
        message(STATUS "Found pybind11 headers at: ${PYBIND11_INCLUDE_DIR}")
        
        # Create imported target for pybind11
        add_library(pybind11::headers INTERFACE IMPORTED)
        set_target_properties(pybind11::headers PROPERTIES
            INTERFACE_INCLUDE_DIRECTORIES "${PYBIND11_INCLUDE_DIR}"
        )
        
        # Define pybind11_add_module macro manually
        macro(pybind11_add_module target_name)
            add_library(${target_name} MODULE ${ARGN})
            set_target_properties(${target_name} PROPERTIES
                PREFIX ""
                SUFFIX ".pyd"
            )
            target_include_directories(${target_name} PRIVATE ${PYBIND11_INCLUDE_DIR})
            target_link_libraries(${target_name} PRIVATE Python3::Module)
            
            # Set output directory
            set_target_properties(${target_name} PROPERTIES
                LIBRARY_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/gui
                RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/gui
            )
        endmacro()
    else()
        # Fallback: Download pybind11 if headers not found
        include(FetchContent)
        FetchContent_Declare(
            pybind11
            GIT_REPOSITORY https://github.com/pybind/pybind11.git
            GIT_TAG v2.13.6
        )
        FetchContent_MakeAvailable(pybind11)
    endif()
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

# Link libraries (if not already done in macro)
if(NOT TARGET pybind11::headers)
    target_link_libraries(chainsaw_cpp PRIVATE Python3::Module)
endif()

# Install target
install(TARGETS chainsaw_cpp DESTINATION gui)
