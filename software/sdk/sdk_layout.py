"""Locate this SDK and read the frontend inputs under their portable kit names."""
from pathlib import Path
import re

SDK = Path(__file__).resolve().parent
# An extracted kit carries SHA256SUMS next to sdk/, even if renamed to "software".
if SDK.parent.name == "software" and not (SDK.parent / "SHA256SUMS").is_file():
    ROOT = SDK.parents[1]
    FRONTEND = ROOT / "front-end"
else:
    ROOT = FRONTEND = SDK.parent

FILELIST = "rtl/soc.f"
SDK_TB = "dv/tb/tb_sdk.sv"


def source_path(root, name):
    """Keep both the archive member and its on-disk target inside the source tree."""
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Expected a relative source path under {root}: {name!r}")
    path = root / relative
    if not path.resolve(strict=True).is_relative_to(root):
        raise ValueError(f"Source path leaves {root}: {name!r}")
    return path


def frontend_inputs(testbench=SDK_TB):
    """Snapshot the filelist, its RTL and include headers, and the selected testbench."""
    filelist = source_path(FRONTEND, FILELIST).read_bytes()
    files = {FILELIST: filelist}
    for line in filelist.decode("utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith(("#", "//")):
            continue
        name = entry.removeprefix("+incdir+")
        # soc.f uses one literal RTL path or +incdir+ directory per line.
        if not re.fullmatch(r"rtl/[A-Za-z0-9_./-]+", name) or name != Path(name).as_posix():
            raise ValueError(f"Invalid path in {FILELIST}: {entry!r}")
        path = source_path(FRONTEND, name)
        if entry.startswith("+incdir+"):
            if not path.is_dir():
                raise ValueError(f"Expected an include directory in {FILELIST}: {entry!r}")
            for header in sorted(path.rglob("*")):
                if header.suffix in (".vh", ".svh"):
                    member = header.relative_to(FRONTEND).as_posix()
                    files[member] = source_path(FRONTEND, member).read_bytes()
        else:
            files[name] = path.read_bytes()
    files[testbench] = source_path(FRONTEND, testbench).read_bytes()
    return files
