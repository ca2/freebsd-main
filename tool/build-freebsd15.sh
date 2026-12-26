#!/bin/sh
# Configure and build ca2 against the FreeBSD 15.0-RELEASE baseline sysroot.
# Mirrors ca2/linux-main/tool/build-jammy.sh.
set -eu

script="$(realpath -- "$0")"
root="$(cd -- "$(dirname -- "$script")/.." && pwd -P)"
tool_dir="${CA2_FREEBSD15_TOOL_DIR:-$HOME/code/operating_system/tool/freebsd15.0}"
if [ ! -x "$tool_dir/enter" ]; then
    tool_dir="$root/tool/freebsd15.0"
fi

build_type="${1:-Debug}"
shift || true

case "$build_type" in
    Debug|debug)
        cmake_build_type=Debug
        build_dir="$root/cmake-build-freebsd15-debug"
        ;;
    Release|release)
        cmake_build_type=Release
        build_dir="$root/cmake-build-freebsd15-release"
        ;;
    RelWithDebInfo|relwithdebinfo)
        cmake_build_type=RelWithDebInfo
        build_dir="$root/cmake-build-freebsd15-relwithdebinfo"
        ;;
    *)
        printf 'Usage: %s [Debug|Release|RelWithDebInfo] [cmake-build-args...]\n' "$0" >&2
        exit 2
        ;;
esac

"$tool_dir/bin/cmake" \
    -S "$root" \
    -B "$build_dir" \
    -G Ninja \
    -DCMAKE_BUILD_TYPE="$cmake_build_type" \
    -DCMAKE_TOOLCHAIN_FILE="$tool_dir/toolchain.cmake" \
    -DFREEBSD_BASELINE_BUILD=ON

if [ "$#" -gt 0 ]; then
    "$tool_dir/bin/cmake" --build "$build_dir" "$@"
else
    "$tool_dir/bin/cmake" --build "$build_dir"
fi
