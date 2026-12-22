cmake_minimum_required(VERSION 3.18)

# This file builds the Python package gfootball_engine: the engine module
# (_gameplayfootball), __init__.py, the game data and the font. The usual way
# to run it is through the Python build (uv pip install . or uv build), where
# scikit-build-core calls CMake and puts the installed files into the wheel.
# gfootball/doc/compile_engine.md gives the commands for a direct CMake build.

# A directory that has a compiled engine module (_gameplayfootball.*). When
# it is set, CMake compiles nothing and installs that module. The Dockerfile
# uses this to compile the engine in a stage of its own.
set(GFOOTBALL_PREBUILT_DIR "" CACHE PATH
    "Directory with a compiled engine module to install without a compile")

if(WIN32 AND NOT GFOOTBALL_PREBUILT_DIR AND NOT DEFINED CMAKE_TOOLCHAIN_FILE)
  # vcpkg supplies the C++ libraries. It reads the list from vcpkg.json in
  # this directory and selects the triplet from the target architecture.
  if(NOT DEFINED ENV{VCPKG_ROOT})
    message(FATAL_ERROR "VCPKG_ROOT is not defined. Set it to the location of vcpkg. "
            "See gfootball/doc/compile_engine.md#windows")
  endif()
  set(CMAKE_TOOLCHAIN_FILE "$ENV{VCPKG_ROOT}/scripts/buildsystems/vcpkg.cmake")
  # Copy the DLLs of the vcpkg libraries next to the module at install time.
  set(X_VCPKG_APPLOCAL_DEPS_INSTALL ON)
endif()

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

if(GFOOTBALL_PREBUILT_DIR)
  project(gameplayfootball LANGUAGES NONE)
else()
  project(gameplayfootball LANGUAGES C CXX)
endif()
set(PACKAGE gameplayfootball)

# ---- Files of the Python package ---------------------------------------------
# The destination is relative to the install prefix. scikit-build-core uses
# the root of the wheel as the prefix.
set(GFOOTBALL_PACKAGE_DIR gfootball_engine)
# _gameplayfootball.pyi is the type stub of the engine module (see "Type stub
# of the engine" in gfootball/doc/compile_engine.md). py.typed tells type
# checkers that the package has type information.
install(FILES __init__.py LICENSE _gameplayfootball.pyi py.typed
        DESTINATION ${GFOOTBALL_PACKAGE_DIR})
install(DIRECTORY data DESTINATION ${GFOOTBALL_PACKAGE_DIR})
install(DIRECTORY ../fonts/ DESTINATION ${GFOOTBALL_PACKAGE_DIR}/fonts)

if(GFOOTBALL_PREBUILT_DIR)
  file(GLOB GFOOTBALL_PREBUILT_MODULES
       "${GFOOTBALL_PREBUILT_DIR}/_gameplayfootball.*.so"
       "${GFOOTBALL_PREBUILT_DIR}/_gameplayfootball.*.pyd")
  list(LENGTH GFOOTBALL_PREBUILT_MODULES GFOOTBALL_PREBUILT_COUNT)
  if(NOT GFOOTBALL_PREBUILT_COUNT EQUAL 1)
    message(FATAL_ERROR "GFOOTBALL_PREBUILT_DIR (${GFOOTBALL_PREBUILT_DIR}) must have "
            "one engine module, found ${GFOOTBALL_PREBUILT_COUNT}: ${GFOOTBALL_PREBUILT_MODULES}")
  endif()
  message(STATUS "Install the compiled engine module ${GFOOTBALL_PREBUILT_MODULES}")
  install(PROGRAMS ${GFOOTBALL_PREBUILT_MODULES} DESTINATION ${GFOOTBALL_PACKAGE_DIR})
  return()
endif()

# ---- Compile of the engine ---------------------------------------------------
if(NOT WIN32)
  set(CMAKE_MODULE_PATH ${CMAKE_MODULE_PATH} "${CMAKE_SOURCE_DIR}/CMakeModules")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Debug symbols make the compile slower and the library 15 times larger
# (53 MB, not 3.5 MB), so they are off by default.
option(GFOOTBALL_DEBUG_SYMBOLS "Compile the engine with debug symbols (-g)" OFF)

if(UNIX)
  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${GCC_COVERAGE_COMPILE_FLAGS} -fPIC -O3")
  set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -fPIC -O3")
  if(GFOOTBALL_DEBUG_SYMBOLS)
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -g")
    set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -g")
  endif()
  # The engine does not read errno or floating-point exception flags after a
  # math function. Without these options, each sqrt() has an extra branch and
  # many loops do not use SIMD instructions. The results are the same.
  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fno-math-errno -fno-trapping-math")
  set(OpenGL_GL_PREFERENCE GLVND)
  # The engine code uses assert() for its checks, and the builds before
  # scikit-build-core had no build type, thus no NDEBUG. Keep the checks on
  # in a Release build.
  foreach(flags CMAKE_C_FLAGS_RELEASE CMAKE_CXX_FLAGS_RELEASE)
    string(REPLACE "-DNDEBUG" "" ${flags} "${${flags}}")
  endforeach()
endif(UNIX)

# Only the module initialization function must be visible. Calls between the
# functions of the engine are then faster.
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)

# With the Ninja generator, limit the number of compile jobs by the available
# memory (about 0.5 GB for each job). Too many jobs can use all the memory of
# a small machine. CMake reads the memory of the machine: it does not see the
# memory limit of a container (docker run --memory). There, set the
# environment variable CMAKE_BUILD_PARALLEL_LEVEL.
cmake_host_system_information(RESULT GFOOTBALL_FREE_MB QUERY AVAILABLE_PHYSICAL_MEMORY)
cmake_host_system_information(RESULT GFOOTBALL_CORES QUERY NUMBER_OF_LOGICAL_CORES)
math(EXPR GFOOTBALL_COMPILE_JOBS "(${GFOOTBALL_FREE_MB} - 1000) / 500")
if(GFOOTBALL_COMPILE_JOBS LESS 1)
  set(GFOOTBALL_COMPILE_JOBS 1)
elseif(GFOOTBALL_COMPILE_JOBS GREATER GFOOTBALL_CORES)
  set(GFOOTBALL_COMPILE_JOBS ${GFOOTBALL_CORES})
endif()
message(STATUS "Compile jobs (Ninja): ${GFOOTBALL_COMPILE_JOBS}")
set_property(GLOBAL PROPERTY JOB_POOLS gfootball_compile=${GFOOTBALL_COMPILE_JOBS})
set(CMAKE_JOB_POOL_COMPILE gfootball_compile)

# Link-time optimization makes the simulation approximately 8 % faster. A
# change of one source file then needs a longer link step: turn it off for
# work on the engine.
option(GFOOTBALL_LTO "Compile the engine with link-time optimization" ON)
if(GFOOTBALL_LTO)
  include(CheckIPOSupported)
  check_ipo_supported(RESULT GFOOTBALL_LTO_SUPPORTED OUTPUT GFOOTBALL_LTO_ERROR LANGUAGES CXX)
  if(GFOOTBALL_LTO_SUPPORTED)
    set(CMAKE_INTERPROCEDURAL_OPTIMIZATION ON)
    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
      # CMake uses -flto=auto: the link step starts one job for each CPU. Use
      # the limit from above, or that of the user.
      set(GFOOTBALL_LINK_JOBS ${GFOOTBALL_COMPILE_JOBS})
      if("$ENV{CMAKE_BUILD_PARALLEL_LEVEL}" MATCHES "^[1-9][0-9]*$" AND
         "$ENV{CMAKE_BUILD_PARALLEL_LEVEL}" LESS GFOOTBALL_LINK_JOBS)
        set(GFOOTBALL_LINK_JOBS $ENV{CMAKE_BUILD_PARALLEL_LEVEL})
      endif()
      set(CMAKE_CXX_COMPILE_OPTIONS_IPO -flto=${GFOOTBALL_LINK_JOBS} -fno-fat-lto-objects)
    endif()
  else()
    message(STATUS "Link-time optimization is not available: ${GFOOTBALL_LTO_ERROR}")
  endif()
endif()

# Find required libraries
FIND_PACKAGE(OpenGL REQUIRED)
include_directories(${OPENGL_INCLUDE_DIR})

FIND_PACKAGE(SDL2 REQUIRED)
include_directories(${SDL2_INCLUDE_DIRS})

if(UNIX AND NOT APPLE)
  FIND_PACKAGE(EGL REQUIRED)
  include_directories(${EGL_INCLUDE_DIR})
endif()

if(WIN32)
  FIND_PACKAGE(SDL2-image REQUIRED)
  FIND_PACKAGE(SDL2-ttf REQUIRED)
  FIND_PACKAGE(SDL2-gfx REQUIRED)
else()  # Unix
  FIND_PACKAGE(SDL2_image REQUIRED)
  FIND_PACKAGE(SDL2_ttf REQUIRED)
  FIND_PACKAGE(SDL2_gfx REQUIRED)
endif()

include_directories(${SDL2_IMAGE_DIRS})
include_directories(${SDL2_TTF_DIRS})
include_directories(${SDL2_GFX_DIRS})

# The Python module is a pybind11 extension. scikit-build-core tells CMake
# where Python and pybind11 are. In a direct CMake build, set
# Python_EXECUTABLE to select the Python version, and pybind11_DIR
# (python3 -m pybind11 --cmakedir) if CMake does not find pybind11.
find_package(Python COMPONENTS Interpreter Development.Module REQUIRED)
find_package(pybind11 3.0 CONFIG REQUIRED)
message("Using Python: ${Python_VERSION}, pybind11: ${pybind11_VERSION}")

include_directories(${PROJECT_SOURCE_DIR}/src)
include_directories(${PROJECT_SOURCE_DIR}/src/cmake)

# Include the sources
include(sources.cmake)

add_library(baselib OBJECT ${BASE_SOURCES} ${BASE_HEADERS}
   ${BASE_GEOMETRY_HEADERS} ${BASE_MATH_HEADERS})
add_library(systemsgraphicslib OBJECT ${SYSTEMS_GRAPHICS_SOURCES} ${SYSTEMS_COMMON_HEADERS}
   ${SYSTEMS_GRAPHICS_HEADERS} ${SYSTEMS_GRAPHICS_OBJECTS_HEADERS}
   ${SYSTEMS_GRAPHICS_RESOURCES_HEADERS} ${SYSTEMS_GRAPHICS_RENDERING_HEADERS})
add_library(loaderslib OBJECT ${LOADERS_SOURCES} ${LOADERS_HEADERS} ${MANAGERS_HEADERS})
add_library(typeslib OBJECT ${TYPES_SOURCES} ${TYPES_HEADERS})
add_library(scenelib OBJECT ${SCENE_SOURCES} ${SCENE_HEADERS}
   ${SCENE2D_HEADERS} ${SCENE3D_HEADERS} ${SCENE_OBJECTS_HEADERS}
   ${SCENE_RESOURCES_HEADERS})
add_library(utilslib OBJECT ${UTILS_SOURCES} ${UTILS_HEADERS}
   ${UTILS_EXT_HEADERS})
add_library(gui2lib OBJECT ${UTILS_GUI2_SOURCES} ${UTILS_GUI2_HEADERS}
   ${UTILS_GUI2_WIDGETS_HEADERS})

# Join all created static libraries into a single static or shared one.
set(OWN_LIBRARIES $<TARGET_OBJECTS:baselib> # $<TARGET_OBJECTS:systemscommonlib>
   $<TARGET_OBJECTS:systemsgraphicslib> $<TARGET_OBJECTS:loaderslib>
   $<TARGET_OBJECTS:typeslib> $<TARGET_OBJECTS:scenelib>
   $<TARGET_OBJECTS:utilslib> $<TARGET_OBJECTS:gui2lib>)

# Compile it as multiple static libraries
add_library(blunted2 ${BLUNTED_CORE_SOURCES} ${BLUNTED_CORE_HEADERS} ${OWN_LIBRARIES})
add_library(gamelib ${GAME_SOURCES} ${GAME_HEADERS})
add_library(menulib ${MENU_SOURCES} ${MENU_HEADERS})
add_library(datalib ${DATA_SOURCES} ${DATA_HEADERS})

if(UNIX)
  set(SDL2_LIBS_ALL ${SDL2_IMAGE_LIBRARIES} ${SDL2_TTF_LIBRARIES} ${SDL2_GFX_LIBRARIES} ${SDL2_LIBRARIES})
elseif(WIN32)
  set(SDL2_LIBS_ALL SDL2::SDL2 SDL2::SDL2_image SDL2::SDL2_ttf SDL2::SDL2_gfx SDL2::SDL2main)
endif()

set(LIBRARIES gamelib menulib datalib blunted2
   ${SDL2_LIBS_ALL} ${EGL_LIBRARIES} ${OPENGL_LIBRARIES})

# The Python module. pybind11_extension gives the file name the tag of the
# Python version, for example _gameplayfootball.cpython-312-x86_64-linux-gnu.so.
# pybind11_add_module is not used: it removes the symbols from the module,
# and GFOOTBALL_DEBUG_SYMBOLS=ON must keep them.
add_library(_gameplayfootball MODULE ${CORE_SOURCES} ${CORE_HEADERS} ${AI_HEADERS} ${AI_SOURCES})
target_link_libraries(_gameplayfootball PRIVATE pybind11::module pybind11::windows_extras ${LIBRARIES})
pybind11_extension(_gameplayfootball)

install(TARGETS _gameplayfootball
        LIBRARY DESTINATION ${GFOOTBALL_PACKAGE_DIR}
        RUNTIME DESTINATION ${GFOOTBALL_PACKAGE_DIR})

if(WIN32)
  # After the link step, vcpkg copies the DLLs of its libraries into the
  # directory of the module. Install the DLLs from there.
  # X_VCPKG_APPLOCAL_DEPS_INSTALL (above) also copies them at install time,
  # but it copies nothing, and gives no error, if no tool that reads the DLL
  # list (dumpbin, llvm-objdump, objdump) is in PATH.
  install(CODE "
    file(GLOB gfootball_dlls \"$<TARGET_FILE_DIR:_gameplayfootball>/*.dll\")
    if(gfootball_dlls)
      file(INSTALL \${gfootball_dlls}
           DESTINATION \"\${CMAKE_INSTALL_PREFIX}/${GFOOTBALL_PACKAGE_DIR}\")
    endif()
  ")
endif()
