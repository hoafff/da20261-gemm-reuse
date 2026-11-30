"""Compile a Verilator testbench against the pinned DA20261 r4.5 SoC sources."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile

from sdk_layout import FILELIST, FRONTEND, ROOT, frontend_inputs


def build_root():
    # GNU Make in Verilator checks its physical working directory for whitespace.
    root = Path(tempfile.gettempdir()).resolve()
    if root.is_relative_to(ROOT) or any(c.isspace() for c in str(root)):
        return Path("/tmp")
    return root


def cache_directory(path):
    """Keep executable cache entries under owner-controlled Linux directories."""
    path = path.expanduser().resolve()
    uid = os.getuid()
    for directory in (*reversed(path.parents), path):
        # A sticky ancestor such as /tmp protects entries owned by this user.
        directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
        shared_write = bool(info.st_mode & 0o022)
        sticky_parent = directory != path and bool(info.st_mode & stat.S_ISVTX)
        allowed_owners = {uid} if directory == path else {0, uid}
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in allowed_owners
                or (shared_write and not sticky_parent)):
            raise RuntimeError(f"Unsafe simulator cache directory {directory}. Choose a cache owned by your account.")
    return path


def cached_simulator(exe):
    try:
        info = exe.lstat()
    except FileNotFoundError:
        return False
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o022 or not info.st_mode & stat.S_IXUSR):
        raise RuntimeError(f"Unsafe simulator cache entry {exe}. Choose a fresh cache.")
    return True


def verilator_flags(top):
    return ["--binary", "--timing", "--assert", "-j", "1",
            "-Wno-WIDTHEXPAND", "-Wno-WIDTHTRUNC", "-Wno-TIMESCALEMOD",
            "--top-module", top, "-f", FILELIST]


def simulator(work, cache, offline, *, testbench, prefix):
    """Build or reuse a runner for this testbench and the selected r4.5 source tree."""
    cache = cache_directory(cache)
    top = testbench.stem
    tb = testbench.relative_to(FRONTEND).as_posix()
    flags = verilator_flags(top)
    if launcher := os.environ.get("EDA_LAUNCHER"):
        tool = [launcher, "verilator"]
    elif tool_path := shutil.which("verilator"):
        tool = [tool_path]
    elif launcher := shutil.which("ic-eda"):
        tool = [launcher, "verilator"]
    else:
        raise RuntimeError("Chưa tìm thấy Verilator. Thêm verilator hoặc ic-eda vào PATH.")
    version = subprocess.check_output([*tool, "--version"], text=True, timeout=20).strip()
    inputs = frontend_inputs(tb)
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in inputs.items()}
    tb_hash = hashes.pop(tb)
    build = [tool, version, platform.machine(), flags, hashes, tb, tb_hash]
    fingerprint = hashlib.sha256(json.dumps(build, sort_keys=True).encode()).hexdigest()
    reference = "modular RTL SHA-256 " + hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()

    exe = cache / (prefix + "-" + fingerprint)
    with (cache / (fingerprint + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not cached_simulator(exe):
            print("Đang biên dịch mô phỏng RTL cho bộ nguồn này…", file=sys.stderr, flush=True)
            # Compile exactly the bytes in the cache key, using frontend-relative paths
            # even when the checkout, installed SDK or cache name contains spaces.
            for name, data in inputs.items():
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            cmd = [*tool, *flags, "--Mdir", "obj", tb]
            proc = subprocess.run(cmd, cwd=work, env={**os.environ, "TMPDIR": str(work)},
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=390)
            if proc.returncode:
                raise RuntimeError("Biên dịch RTL thất bại.\n" + proc.stdout[-4000:])
            # Build and cache may live on different filesystems. Publish only a complete binary.
            with tempfile.TemporaryDirectory(prefix=".publish-", dir=cache) as stage:
                pending = Path(stage) / exe.name
                shutil.copy2(work / "obj" / ("V" + top), pending)
                pending.chmod(0o700)
                pending.replace(exe)
    return exe, version, fingerprint, reference
