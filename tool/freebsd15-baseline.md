# FreeBSD 15.0 Baseline Remote Development Setup (CLion + FreeBSD 15.1 Host)

This document describes the FreeBSD 15.0-RELEASE baseline toolchain structure
for remote development from CLion on Windows to `camilo@15-1-freebsd-kde-canada2`
(which runs FreeBSD 15.1-RELEASE), mirroring the `ca2/linux-tool/jammy` and
`ca2/linux-main/tool/jammy-glibc.md` pattern.

The goal is to build portable ca2 applications targeting **FreeBSD 15.0-RELEASE
and newer** while **avoiding host `/usr/local/lib` system dynamic libraries**
and loading truly host-facing libraries (such as X11, Wayland, OpenGL/EGL, or
Vulkan) **dynamically at runtime via `dlopen`/`dlsym`** when needed.

---

## 1. Why a Sysroot Toolchain (Instead of Bubblewrap / Jails)

On Linux (`ca2/linux-tool/jammy`), `enter` uses rootless Bubblewrap (`bwrap --unshare-user`)
to mount an Ubuntu 22.04 rootfs over `/`.

FreeBSD does not have Linux user-namespace `bwrap`, and `jail(8)`/`chroot(8)`
require root privileges. However, FreeBSD's base Clang/LLD toolchain natively
supports **unprivileged cross-target sysroot builds**:

- `clang` / `clang++` accept `--target=x86_64-unknown-freebsd15.0 --sysroot=<15.0-sysroot>`
  (or `aarch64-unknown-freebsd15.0` on `arm64`).
- Extracting the official FreeBSD `15.0-RELEASE` `base.txz` archive with
  `tar --no-same-owner --no-same-permissions --no-fflags` requires **no sudo or root**.
- The extracted sysroot contains **only** the FreeBSD 15.0 base headers
  (`/usr/include`, `/usr/include/c++/v1`) and base ABI libraries (`/lib`, `/usr/lib`:
  `libc.so.7`, `libthr.so.3`, `libm.so.5`, `libc++.so.1`, `libcxxrt.so.1`,
  `libgcc_s.so.1`, etc.) — **no `/usr/local/lib` and no `/usr/local/include`**.
- FreeBSD maintains strict forward ABI compatibility across minor releases:
  binaries compiled and linked against the FreeBSD 15.0 base ABI (`FBSD_1.0`..`FBSD_1.8`)
  run natively on FreeBSD 15.0, 15.1, 15.2, and newer without recompilation.

---

## 2. Directory Layout

The toolchain structure mirrors `github.com:ca2/linux-tool/jammy` in two places:

1. **Shared machine-level tool repo on `15-1-freebsd-kde-canada2`** (`ca2/freebsd-tool`):
   ```text
   /home/camilo/code/operating_system/
   ├── tool/
   │   └── freebsd15.0/
   │       ├── _freebsd15.0_environment   # CLion & shell environment file
   │       ├── toolchain.cmake            # CMake sysroot + baseline toolchain file
   │       ├── enter                      # Tool wrapper (dispatches via basename)
   │       ├── setup_rootfs               # Unprivileged 15.0-RELEASE base.txz installer & verifier
   │       ├── audit_elf                  # ELF DT_NEEDED / symbol-version / RPATH auditor
   │       ├── debug-profiles.json-excerpt
   │       └── bin/
   │           ├── clang -> ../enter
   │           ├── clang++ -> ../enter
   │           ├── cmake -> ../enter
   │           ├── ninja -> ../enter
   │           ├── lldb -> ../enter
   │           ├── gdb -> ../enter
   │           └── pkg-config -> ../enter
   ├── freebsd15.0-toolchain/
   │   └── sysroot/                       # Extracted FreeBSD 15.0-RELEASE base.txz
   ├── storage-freebsd/                   # Private ca2 third-party port outputs
   └── external_build/                    # Shared external port build prefixes
   ```

2. **Project checkout (`h:\Users\camilo\freebsd-main` -> `/home/camilo/code/main`)**:
   - `tool/freebsd15.0/` — Checked-in copy of the `freebsd15.0` toolchain files.
   - `tool/build-freebsd15.sh` — CLI helper script to configure and build with Ninja.
   - `tool/freebsd15-baseline.md` — This document.

---

## 3. Initial Setup on `15-1-freebsd-kde-canada2`

Run `setup_rootfs` once as your regular user (`camilo`, no `sudo` needed):

```sh
ssh camilo@15-1-freebsd-kde-canada2 '~/code/operating_system/tool/freebsd15.0/setup_rootfs'
```

What `setup_rootfs` does:
1. Downloads `base.txz` for `15.0-RELEASE` from the official FreeBSD archive
   (`http://ftp-archive.freebsd.org/pub/FreeBSD-Archive/old-releases/amd64/15.0-RELEASE/base.txz`).
2. Verifies the SHA-256 digest against the official `15.0-RELEASE/MANIFEST`:
   - `amd64`: `ac0c933cc02ee8af4da793f551e4a9a15cdcf0e67851290b1e8c19dd6d30bba8`
   - `arm64`: `d63d5c5bd01a1e2d8b990102abd5077a26e8232bb1d02234deaed420e71f1343`
3. Extracts `base.txz` into `~/code/operating_system/freebsd15.0-toolchain/sysroot`.
4. Verifies `__FreeBSD_version` is `1500xxx`, compiles a C++20 (`<format>`) probe
   binary with `bin/clang++`, runs it on the 15.1 host, and audits it with `audit_elf`.

To re-verify an existing sysroot without downloading:

```sh
ssh camilo@15-1-freebsd-kde-canada2 '~/code/operating_system/tool/freebsd15.0/setup_rootfs --check'
```

---

## 4. Configuring Remote Development in CLion (Windows Host -> FreeBSD)

### 4.1 SSH & Deployment Mapping

In `h:\Users\camilo\freebsd-main\.idea\deployment.xml`, the deployment server
`15-1-freebsd-kde-canada2` already maps:

- **Local path**: `H:\Users\camilo\freebsd-main` (`$PROJECT_DIR$`)
- **Deployment path on remote**: `/home/camilo/code/main` (relative `/code/main`)
- **SSH Credentials**: `camilo@15-1-freebsd-kde-canada2`

Add excluded paths for the baseline build directories in **Settings -> Build, Execution, Deployment -> Deployment -> Excluded Paths**:
- `cmake-build-freebsd15-debug`
- `cmake-build-freebsd15-release`

### 4.2 Remote SSH Toolchain

Open **Settings -> Build, Execution, Deployment -> Toolchains** and add a new
**Remote Host** toolchain named **`FreeBSD 15.0 Baseline (canada2)`**:

| Setting | Value |
|---|---|
| **Credentials** | `camilo@15-1-freebsd-kde-canada2` |
| **Add environment -> From file** | `/home/camilo/code/operating_system/tool/freebsd15.0/_freebsd15.0_environment` |
| **CMake** | `/home/camilo/code/operating_system/tool/freebsd15.0/bin/cmake` |
| **Build Tool** | `/home/camilo/code/operating_system/tool/freebsd15.0/bin/ninja` |
| **C Compiler** | `/home/camilo/code/operating_system/tool/freebsd15.0/bin/clang` |
| **C++ Compiler** | `/home/camilo/code/operating_system/tool/freebsd15.0/bin/clang++` |
| **Debugger** | `/home/camilo/code/operating_system/tool/freebsd15.0/bin/lldb` (or `.../bin/gdb`) |

### 4.3 CMake Profiles

Open **Settings -> Build, Execution, Deployment -> CMake** and create profiles:

1. **`FreeBSD 15.0 Debug`**
   - **Build type**: `Debug`
   - **Toolchain**: `FreeBSD 15.0 Baseline (canada2)`
   - **Generator**: `Ninja`
   - **Build directory**: `cmake-build-freebsd15-debug`
   - **CMake options**:
     ```text
     -DCMAKE_TOOLCHAIN_FILE=/home/camilo/code/operating_system/tool/freebsd15.0/toolchain.cmake -DFREEBSD_BASELINE_BUILD=ON
     ```

2. **`FreeBSD 15.0 Release`**
   - **Build type**: `Release`
   - **Toolchain**: `FreeBSD 15.0 Baseline (canada2)`
   - **Generator**: `Ninja`
   - **Build directory**: `cmake-build-freebsd15-release`
   - **CMake options**:
     ```text
     -DCMAKE_TOOLCHAIN_FILE=/home/camilo/code/operating_system/tool/freebsd15.0/toolchain.cmake -DFREEBSD_BASELINE_BUILD=ON
     ```

### 4.4 Command-Line Build via SSH

```sh
ssh camilo@15-1-freebsd-kde-canada2 'cd ~/code/main && tool/build-freebsd15.sh Debug --target _app_simple_drawing'
```

---

## 5. Avoiding Host System Dynamic Libraries (`/usr/local/lib`)

### How Isolation Is Enforced

1. **Compiler & Linker (`enter` + `toolchain.cmake`)**:
   - `clang` and `clang++` are invoked with `--target=x86_64-unknown-freebsd15.0 --sysroot=<15.0-sysroot>`.
   - `LD_LIBRARY_PATH`, `CPATH`, `C_INCLUDE_PATH`, `CPLUS_INCLUDE_PATH`, `LIBRARY_PATH`, and `PKG_CONFIG_PATH` are unset.
   - `CMAKE_FIND_ROOT_PATH_MODE_LIBRARY`, `_INCLUDE`, and `_PACKAGE` are set to `ONLY`.
   - `CMAKE_IGNORE_PATH` explicitly blocks `/usr/local/lib`, `/usr/local/include`, `/usr/local/libdata/pkgconfig`, and `/usr/local/share/cmake`.
   - `PKG_CONFIG_LIBDIR` points only to private ca2 port/storage `.pc` directories, never `/usr/local/libdata/pkgconfig`.
   - `CMAKE_INSTALL_RPATH` is `$ORIGIN` (`-Wl,-z,origin -Wl,--enable-new-dtags`) so colocated ca2/port `.so` files resolve next to the executable.

2. **Watch Out for Legacy `/usr/local` Paths in `operating_system-freebsd/_.cmake`**:
   Currently, `operating_system/operating_system-freebsd/_.cmake` unconditionally contains:
   ```cmake
   link_directories(/usr/lib)
   link_directories(/usr/local/lib)
   include_directories(/usr/local/include)
   ```
   When adopting `FREEBSD_BASELINE_BUILD` across `operating_system-freebsd/_.cmake`,
   wrap those legacy host paths in `if(NOT FREEBSD_BASELINE_BUILD)` and build
   required third-party libraries (e.g., `openssl`, `curl`, `sqlite3`, `freetype`,
   `cairo`, `pango`, `freeimage`, `fluidsynth`, `ffmpeg`, `mpg123`, `unac`) from
   `port/` into `~/code/operating_system/storage-freebsd` (static `.a` or
   `$ORIGIN`-colocated `.so`).

3. **Auditing Built Binaries (`audit_elf`)**:
   After building any executable or shared library, run:
   ```sh
   ~/code/operating_system/tool/freebsd15.0/audit_elf \
       --allow-colocated ~/code/main/build/freebsd/x64/debug \
       ~/code/main/build/freebsd/x64/debug/<binary-or-lib>
   ```
   `audit_elf` fails if:
   - Any `DT_NEEDED` entry is outside the FreeBSD 15.0 base ABI (`libc.so.7`,
     `libthr.so.3`, `libm.so.5`, `libc++.so.1`, `libcxxrt.so.1`, `libgcc_s.so.1`,
     `librt.so.1`, `libexecinfo.so.1`, `libutil.so.9`, `libdl.so.1`, `libz.so.6`)
     and not colocated beside the executable.
   - Any symbol version is newer than FreeBSD 15.0 (`FBSD_1.8`, e.g., `FBSD_1.9+`).
   - `RPATH` or `RUNPATH` hardcodes `/usr/local/lib`.

---

## 6. Dynamically Accessing Required System Libraries (e.g., X11, Wayland, OpenGL/EGL)

**Yes — when a host-side system library is required (such as X11, XCB, Wayland,
EGL, OpenGL, Vulkan, or D-Bus), it can and should be accessed dynamically at
runtime via `dlopen()` / `dlsym()` with zero link-time `DT_NEEDED` dependency.**

### Why This Works Cleanly on FreeBSD

1. **Zero link-time dependency**: Your binary links **only** against FreeBSD 15.0
   base libraries (`libc.so.7`, `libc++.so.1`, etc.). It passes `audit_elf` and
   starts cleanly even on a minimal/headless FreeBSD 15.0 server without X11 installed.
2. **FreeBSD `rtld` finds `/usr/local/lib` at runtime**: On any desktop FreeBSD
   system where `libX11` (or `wayland`, `mesa-libs`, etc.) is installed, FreeBSD's
   runtime linker (`ld-elf.so.1`) searches `/var/run/ld-elf.so.hints`, which
   includes `/usr/local/lib`. You can also include `/usr/local/lib/<soname>` as an
   explicit fallback path.
3. **Already an established ca2 idiom**: `source/app/acme/platform/platform_platform.cpp`
   already probes `libspeechd.so.2` via `::dlopen(name, RTLD_NOW | RTLD_LOCAL)`.

### Recommended Pattern for X11 (`libX11.so.6`)

Do **not** link `-lX11` in CMake. Instead:
1. Keep only minimal C type/constant declarations (or compile-only headers) for
   the subset of Xlib/XCB/Wayland APIs you call.
2. Load the shared object lazily at runtime with `dlopen(..., RTLD_LAZY | RTLD_LOCAL)`
   and resolve only the needed symbols with `dlsym()`.

```cpp
#include <dlfcn.h>
#include <cstdint>

struct _XDisplay;
using Display = _XDisplay;
using Window = unsigned long;

struct x11_runtime_api
{
   void * m_handle = nullptr;

   Display * (*XOpenDisplay)(const char *) = nullptr;
   int (*XCloseDisplay)(Display *) = nullptr;
   int (*XDefaultScreen)(Display *) = nullptr;
   Window (*XRootWindow)(Display *, int) = nullptr;

   bool load()
   {
      if (m_handle)
         return true;

      for (const char * candidate : {
              "libX11.so.6",
              "/usr/local/lib/libX11.so.6",
              "libX11.so",
              "/usr/local/lib/libX11.so" })
      {
         m_handle = ::dlopen(candidate, RTLD_LAZY | RTLD_LOCAL);
         if (m_handle)
            break;
      }

      if (!m_handle)
         return false;

      auto load_sym = [this](auto & fn, const char * name) -> bool {
         fn = reinterpret_cast<decltype(fn)>(::dlsym(m_handle, name));
         return fn != nullptr;
      };

      bool ok = true;
      ok &= load_sym(XOpenDisplay, "XOpenDisplay");
      ok &= load_sym(XCloseDisplay, "XCloseDisplay");
      ok &= load_sym(XDefaultScreen, "XDefaultScreen");
      ok &= load_sym(XRootWindow, "XRootWindow");

      if (!ok)
      {
         unload();
         return false;
      }
      return true;
   }

   void unload()
   {
      if (m_handle)
      {
         ::dlclose(m_handle);
         m_handle = nullptr;
      }
      XOpenDisplay = nullptr;
      XCloseDisplay = nullptr;
      XDefaultScreen = nullptr;
      XRootWindow = nullptr;
   }
};
```

### Which System Libraries Are Good vs. Bad Candidates for `dlopen`

| Category | Examples | Dynamic (`dlopen`) Approach |
|---|---|---|
| **C ABI display / GPU / audio** | `libX11.so.6`, `libXext.so.6`, `libXrandr.so.2`, `libXi.so.6`, `libxcb.so.1`, `libwayland-client.so.0`, `libEGL.so.1`, `libGL.so.1`, `libvulkan.so.1`, `libpulse.so.0`, `libsndio.so` | **Ideal for `dlopen`/`dlsym`** — stable C ABI, versioned SONAMEs, zero `DT_NEEDED` in main binary. |
| **Desktop services** | File dialogs, notifications, dark mode, global shortcuts, accessibility | **Prefer D-Bus / XDG Desktop Portal** (or `dlopen("libdbus-1.so.3")`) instead of linking GTK/Qt. |
| **C++ ABI desktop toolkits** | Qt5/Qt6, KDE Frameworks (KF5/KF6) | **Do NOT `dlopen` directly** (mangled C++ symbols & ABI churn). If needed, isolate in a separate optional ca2 plugin `.so` loaded via `dlopen` only when that desktop environment is active, or replace with native Wayland/X11 + XDG Desktop Portal. |
| **General third-party libs** | OpenSSL, libcurl, SQLite, FreeType, Cairo, Pango, FreeImage, FluidSynth, FFmpeg, mpg123 | **Avoid host `/usr/local/lib`** — build from `port/` against the FreeBSD 15.0 sysroot and link statically (`.a`) or ship beside the executable with `$ORIGIN` RPATH. |
