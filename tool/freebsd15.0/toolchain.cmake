get_filename_component(freebsd15_wrapper_directory
    "${CMAKE_CURRENT_LIST_DIR}/bin" ABSOLUTE)

set(CMAKE_SYSTEM_NAME FreeBSD)
set(CMAKE_SYSTEM_VERSION "15.0")
if(CMAKE_HOST_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
    set(CMAKE_SYSTEM_PROCESSOR "aarch64")
else()
    set(CMAKE_SYSTEM_PROCESSOR "amd64")
endif()

if(DEFINED ENV{CA2_FREEBSD15_SYSROOT} AND NOT "$ENV{CA2_FREEBSD15_SYSROOT}" STREQUAL "")
    set(CA2_FREEBSD15_SYSROOT "$ENV{CA2_FREEBSD15_SYSROOT}" CACHE PATH "FreeBSD 15.0-RELEASE sysroot")
else()
    get_filename_component(_freebsd15_default_sysroot
        "${CMAKE_CURRENT_LIST_DIR}/../../freebsd15.0-toolchain/sysroot" ABSOLUTE)
    if(NOT EXISTS "${_freebsd15_default_sysroot}/usr/include/sys/param.h"
            AND EXISTS "$ENV{HOME}/code/operating_system/freebsd15.0-toolchain/sysroot/usr/include/sys/param.h")
        set(_freebsd15_default_sysroot "$ENV{HOME}/code/operating_system/freebsd15.0-toolchain/sysroot")
    endif()
    set(CA2_FREEBSD15_SYSROOT "${_freebsd15_default_sysroot}" CACHE PATH "FreeBSD 15.0-RELEASE sysroot")
endif()

if(DEFINED ENV{CA2_FREEBSD15_TARGET} AND NOT "$ENV{CA2_FREEBSD15_TARGET}" STREQUAL "")
    set(_freebsd15_target "$ENV{CA2_FREEBSD15_TARGET}")
elseif(CMAKE_HOST_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
    set(_freebsd15_target "aarch64-unknown-freebsd15.0")
else()
    set(_freebsd15_target "x86_64-unknown-freebsd15.0")
endif()

set(CMAKE_SYSROOT "${CA2_FREEBSD15_SYSROOT}" CACHE PATH "FreeBSD 15.0-RELEASE sysroot" FORCE)
set(CMAKE_C_COMPILER "${freebsd15_wrapper_directory}/clang" CACHE FILEPATH "FreeBSD 15.0 C compiler wrapper")
set(CMAKE_CXX_COMPILER "${freebsd15_wrapper_directory}/clang++" CACHE FILEPATH "FreeBSD 15.0 C++ compiler wrapper")
set(CMAKE_C_COMPILER_TARGET "${_freebsd15_target}" CACHE STRING "FreeBSD 15.0 C target triple")
set(CMAKE_CXX_COMPILER_TARGET "${_freebsd15_target}" CACHE STRING "FreeBSD 15.0 C++ target triple")
set(CMAKE_MAKE_PROGRAM "${freebsd15_wrapper_directory}/ninja" CACHE FILEPATH "FreeBSD 15.0 Ninja wrapper")

if(CMAKE_HOST_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
    set(_freebsd15_storage_arch "arm64")
else()
    set(_freebsd15_storage_arch "x64")
endif()

# Keep library/header/package discovery strictly inside the 15.0 sysroot and
# ca2 private port/storage prefixes — never host /usr/local/lib.
set(CMAKE_FIND_ROOT_PATH
    "${CA2_FREEBSD15_SYSROOT}"
    "$ENV{HOME}/code/operating_system/storage-freebsd/${_freebsd15_storage_arch}/debug"
    "$ENV{HOME}/code/operating_system/storage-freebsd/${_freebsd15_storage_arch}/release"
    "$ENV{HOME}/code/operating_system/storage-freebsd"
    "$ENV{HOME}/code/operating_system/storage-freebsd/third"
    "$ENV{HOME}/code/operating_system/storage-freebsd/x11-dev"
    "$ENV{HOME}/code/operating_system/external_build/_prefix")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)

# Explicitly ignore host ports/packages in /usr/local so host dynamic libraries
# cannot be pulled in accidentally.
list(APPEND CMAKE_IGNORE_PATH
    /usr/local/lib
    /usr/local/include
    /usr/local/libdata/pkgconfig
    /usr/local/share/cmake)

# Resolve colocated ca2/port shared objects from $ORIGIN at runtime.
set(CMAKE_SKIP_BUILD_RPATH FALSE)
set(CMAKE_BUILD_WITH_INSTALL_RPATH TRUE)
set(CMAKE_INSTALL_RPATH "$ORIGIN")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-Wl,-z,origin -Wl,--enable-new-dtags")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-Wl,-z,origin -Wl,--enable-new-dtags")

set(FREEBSD_BASELINE_BUILD ON CACHE BOOL "Build FreeBSD 15.0 baseline dependencies from ca2 ports")
set(FREEBSD_BASELINE_RELEASE "15.0" CACHE STRING "Target FreeBSD baseline release")
