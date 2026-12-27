#!/usr/bin/env python3
"""
Stage a self-contained portable FreeBSD 15.0-baseline application bundle and
verify every ELF file in the bundle with audit_elf.

Usage:
  tool/check-portable-freebsd.py <stage_dir> \
      --arch <x86_64|amd64|aarch64|arm64> \
      --app <app_id> \
      --from-build <build_dir> \
      --generated-source <generated_source_dir> \
      [--no-audit] [--dry-run]
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path

ALLOWED_BASE_LIBS = {
    "libc.so.7",
    "libthr.so.3",
    "libm.so.5",
    "libc++.so.1",
    "libcxxrt.so.1",
    "libgcc_s.so.1",
    "librt.so.1",
    "libexecinfo.so.1",
    "libutil.so.9",
    "libdl.so.1",
    "libpthread.so.0",
    "libz.so.6",
    "libelf.so.2",
    "libkvm.so.7",
    "libcrypto.so.35",
    "libssl.so.35",
    "libarchive.so.7",
    "libbz2.so.4",
    "liblzma.so.5",
}

ALLOWED_HOST_X11_LIBS = {
    "libX11.so.6",
    "libX11-xcb.so.1",
    "libXext.so.6",
    "libXrender.so.1",
    "libXrandr.so.2",
    "libXi.so.6",
    "libXfixes.so.3",
    "libXcursor.so.1",
    "libxcb.so.1",
    "libxcb-randr.so.0",
    "libxcb-shm.so.0",
    "libxcb-render.so.0",
    "libXau.so.6",
    "libXdmcp.so.6",
    "libGL.so.1",
    "libEGL.so.1",
    "libGLdispatch.so.0",
    "libGLX.so.0",
}

NEEDED_RE = re.compile(r"\(NEEDED\).*Shared library:\s*\[([^\]]+)\]")


def app_id_to_target(app_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", app_id.strip("/"))


def read_dt_needed(elf_path: Path) -> list[str]:
    proc = subprocess.run(
        ["readelf", "-d", str(elf_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    return NEEDED_RE.findall(proc.stdout)


def read_packages(generated_source: Path, app_id: str) -> list[str]:
    packages_file = generated_source / app_id / "__implement" / "_packages.txt"
    if not packages_file.is_file():
        return []
    libs: list[str] = []
    for raw in packages_file.read_text(encoding="utf-8", errors="replace").splitlines():
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        if name.endswith(".so"):
            libs.append(name)
        elif name.startswith("lib"):
            libs.append(f"{name}.so")
        else:
            libs.append(f"lib{name}.so")
    return libs


def find_library(soname: str, search_dirs: list[Path]) -> Path | None:
    for d in search_dirs:
        candidate = d / soname
        if candidate.exists():
            return candidate
    return None


def copy_resolved(src: Path, dst: Path) -> None:
    real_src = src.resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(real_src, dst)


def find_audit_elf(project_root: Path) -> Path | None:
    candidates = [
        project_root / "tool" / "freebsd15.0" / "audit_elf",
        project_root.parent / "operating_system" / "tool" / "freebsd15.0" / "audit_elf",
        Path.home() / "code" / "operating_system" / "tool" / "freebsd15.0" / "audit_elf",
    ]
    for c in candidates:
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage a portable FreeBSD 15.0-baseline app bundle.")
    parser.add_argument("stage_dir", help="Destination stage directory")
    parser.add_argument("--arch", default="x86_64", help="Target architecture (x86_64/amd64/aarch64/arm64)")
    parser.add_argument("--app", required=True, help="Application id (e.g. app-core/hello_multiverse)")
    parser.add_argument("--from-build", required=True, help="Build output directory containing binaries/.so")
    parser.add_argument("--generated-source", required=True, help="Generated source directory containing _packages.txt")
    parser.add_argument("--no-audit", action="store_true", help="Skip audit_elf verification")
    parser.add_argument("--dry-run", action="store_true", help="Report what would be staged without writing")
    args = parser.parse_args()

    project_root = Path.cwd()
    stage_dir = Path(args.stage_dir)
    build_dir = Path(args.from_build)
    generated_source = Path(args.generated_source)

    target_name = app_id_to_target(args.app)
    exe_name = f"_{target_name}"
    exe_path = build_dir / exe_name
    if not exe_path.is_file():
        print(f"check-portable-freebsd: missing executable {exe_path}", file=sys.stderr)
        return 1

    arch_short = "arm64" if args.arch in ("arm64", "aarch64") else "x64"
    config_name = build_dir.name.lower() if build_dir.name.lower() in ("debug", "release") else "release"

    storage_root = project_root.parent / "operating_system" / "storage-freebsd"
    if not storage_root.is_dir():
        storage_root = Path.home() / "code" / "operating_system" / "storage-freebsd"

    search_dirs: list[Path] = [build_dir]
    for extra in (
        storage_root / arch_short / config_name / "library",
        storage_root / "third" / "lib",
    ):
        if extra.is_dir():
            search_dirs.append(extra)

    # Seed with the executable, the app's own shared library (if present), and all _packages.txt plugins
    staged_map: dict[str, Path] = {exe_name: exe_path}
    queue: deque[Path] = deque([exe_path])

    app_so = f"lib{target_name}.so"
    app_so_path = find_library(app_so, search_dirs)
    if app_so_path is not None:
        staged_map[app_so] = app_so_path
        queue.append(app_so_path)

    for pkg_so in read_packages(generated_source, args.app):
        if pkg_so in staged_map:
            continue
        found = find_library(pkg_so, search_dirs)
        if found is not None:
            staged_map[pkg_so] = found
            queue.append(found)

    missing: list[tuple[str, str]] = []
    visited_elfs: set[Path] = set()

    while queue:
        current = queue.popleft()
        real_cur = current.resolve()
        if real_cur in visited_elfs:
            continue
        visited_elfs.add(real_cur)

        for soname in read_dt_needed(current):
            if soname in ALLOWED_BASE_LIBS or soname in ALLOWED_HOST_X11_LIBS:
                continue
            if soname in staged_map:
                continue
            found = find_library(soname, search_dirs)
            if found is None:
                missing.append((current.name, soname))
                continue
            staged_map[soname] = found
            queue.append(found)

    if missing:
        print(f"check-portable-freebsd: unresolved non-base dependencies for {args.app}:", file=sys.stderr)
        for owner, soname in sorted(set(missing)):
            print(f"  {owner} -> {soname}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"[dry-run] Would stage {len(staged_map)} files into {stage_dir}")
        for name in sorted(staged_map):
            print(f"  {name} <- {staged_map[name]}")
        return 0

    stage_dir.mkdir(parents=True, exist_ok=True)
    staged_files: list[Path] = []
    for name, src in sorted(staged_map.items()):
        dst = stage_dir / name
        copy_resolved(src, dst)
        staged_files.append(dst)

    # Ensure executable bit on the main binary
    os.chmod(stage_dir / exe_name, 0o755)

    if not args.no_audit:
        audit_elf = find_audit_elf(project_root)
        if audit_elf is None:
            print("check-portable-freebsd: warning: audit_elf not found; skipping ELF audit", file=sys.stderr)
        else:
            cmd = [str(audit_elf), "--allow-colocated", str(stage_dir), "--allow-x11"] + [
                str(p) for p in staged_files
            ]
            proc = subprocess.run(cmd, check=False)
            if proc.returncode != 0:
                return proc.returncode

        # Write audited _baseline_packages.txt manifest for application_build_helper --package
        manifest_lines = ["# Audited FreeBSD baseline runtime"] + sorted(
            name for name in staged_map if name != exe_name
        )
        manifest_text = "\n".join(manifest_lines) + "\n"
        (stage_dir / "._baseline_packages.txt").write_text(manifest_text, encoding="utf-8")

        baseline_manifest = build_dir / "source" / args.app / "_baseline_packages.txt"
        baseline_manifest.parent.mkdir(parents=True, exist_ok=True)
        baseline_manifest.write_text(manifest_text, encoding="utf-8")

    print(f"Staged {args.app}: {len(staged_files)} files -> {stage_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
