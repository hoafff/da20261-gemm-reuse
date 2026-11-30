"""Make a byte-reproducible, offline source kit from the canonical project files."""
import gzip
import hashlib
import io
import os
from pathlib import Path
import tarfile
import tempfile

from sdk_layout import SDK, frontend_inputs, source_path

NAME = "da20261-sdk-r4.5"
SDK_FILES = (
    "README.md", "da20261.py", "pack_sdk.py", "rtl_sim.py", "sdk_layout.py", "runtime.c", "memory.c",
    "host.ld", "include/da20261.h", "include/string.h", "examples/gemm/main.c", "tests/test_sdk.py",
    "bsp/start.S", "bsp/ram.ld", "bsp/job.c", "bsp/gemm.h",
)


def add(archive, name, data):
    entry = tarfile.TarInfo(f"{NAME}/{name}")
    entry.size = len(data)
    entry.mode = 0o755 if name == "sdk/da20261.py" else 0o644
    archive.addfile(entry, io.BytesIO(data))


def pack(output):
    output = Path(os.path.abspath(output))
    if not output.name.endswith(".tar.gz"):
        raise ValueError("Choose a .tar.gz output file")
    output.parent.mkdir(parents=True, exist_ok=True)
    readme = b"# DA20261 bare-metal SDK (r4.5)\n\n[SDK guide](sdk/README.md)\n\n`python3 sdk/da20261.py run sdk/examples/gemm/main.c`\n"
    members = frontend_inputs()
    members["README.md"] = readme
    for name in SDK_FILES:
        members["sdk/" + name] = source_path(SDK, name).read_bytes()
    checksums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(members.items()))
    members["SHA256SUMS"] = checksums.encode("utf-8")
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".sdk-pack-") as stage:
        pending = Path(stage) / output.name
        with pending.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=9, mtime=0) as gz:
            with tarfile.open(mode="w", fileobj=gz, format=tarfile.USTAR_FORMAT) as archive:
                for name, data in sorted(members.items()):
                    add(archive, name, data)
        os.replace(pending, output)
    return output
