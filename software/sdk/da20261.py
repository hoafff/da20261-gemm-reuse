#!/usr/bin/env python3
"""Build and run bare-metal C applications on the DA20261 r4.5 RTL."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import struct
import subprocess
import sys
import tempfile

# Keep a source checkout or extracted kit read-only during normal use.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack_sdk import pack
from rtl_sim import build_root, simulator
from sdk_layout import FRONTEND, SDK, SDK_TB

TARGET = "rv32ic_zicsr"
FW = SDK / "bsp"
EXIT_LINE = re.compile(r"SDK_EXIT code=(-?\d+) cycles=(\d+) starts=(\d+) completes=(\d+) irqs=(\d+) dma_writes=(\d+)")
EXIT_FIELDS = ("code", "cycles", "starts", "completes", "irqs", "dma_writes")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tool_version(command):
    return subprocess.check_output([command, "--version"], text=True).splitlines()[0]


def run_build_step(command, out, log, stdout):
    result = subprocess.run(command, cwd=out, stdout=stdout, stderr=subprocess.PIPE, text=True, errors="replace")
    log.write(result.stderr)
    log.flush()
    if result.returncode:
        detail = result.stderr[-2400:].strip()
        raise RuntimeError(f"{command[0]} exited with status {result.returncode}. See {log.name}\n{detail}")
    return result.stderr


def compiler_headers(trace, work):
    return {(work / path).resolve() for path in re.findall(r"^\.+ (.+)$", trace, re.MULTILINE)}


def build_firmware(sources, out, record, *, research_abi=False):
    inputs = [path.resolve(strict=True) for path in sources]
    for path in inputs:
        if not path.is_file() or path.suffix not in {".c", ".s", ".S"}:
            raise ValueError(f"Expected a C or assembly source file: {path}")
    elf = out / "firmware.elf"
    image = out / "ram.hex"
    record["toolchain"] = {name: tool_version(name) for name in ("clang", "ld.lld", "llvm-objcopy")}
    compiler = ["clang", "--target=riscv32-unknown-elf", f"-march={TARGET}", "-mabi=ilp32",
                "-Os", "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-ffunction-sections",
                "-fdata-sections", "-msmall-data-limit=0", "-DR4_DEMO45", "-I", SDK / "include", "-I", FW]
    if research_abi:
        compiler.append("-DDA20261_RESEARCH_ABI")
    units = [FW / "start.S", FW / "job.c", SDK / "runtime.c", SDK / "memory.c", *inputs]
    # Clang reports real header paths with -H, including transitive headers and paths containing spaces.
    scan = [*compiler, "-H", "-E", *(unit for unit in units if unit.suffix != ".s")]
    link = [*compiler, "-H", "-fuse-ld=lld", "-nostdlib", "-T", FW / "ram.ld", "-T", SDK / "host.ld",
            "-Wl,--gc-sections,--no-relax,--wrap=main,-Map,firmware.map", *units, "-o", elf]
    objcopy = ["llvm-objcopy", "-O", "binary", elf, "firmware.bin"]
    record["commands"] = [list(map(str, command)) for command in (scan, link, objcopy)]
    bsp = [FW / name for name in ("start.S", "job.c", "gemm.h", "ram.ld")]
    bsp.extend(SDK / name for name in ("runtime.c", "memory.c", "host.ld", "include/da20261.h", "include/string.h"))

    with (out / "build.log").open("w", encoding="utf-8") as log:
        headers = compiler_headers(run_build_step(scan, out, log, subprocess.DEVNULL), out)
        snapshot = {path: sha256(path) for path in set(inputs + bsp) | headers}
        record["application_sources"] = {str(path): snapshot[path] for path in inputs}
        record["bsp_sha256"] = {path.relative_to(SDK.parent).as_posix(): snapshot[path] for path in bsp}
        record["included_headers"] = {str(path): snapshot[path] for path in sorted(headers)}
        actual_headers = compiler_headers(run_build_step(link, out, log, log), out)
        if actual_headers != headers or any(sha256(path) != digest for path, digest in snapshot.items()):
            raise RuntimeError("Firmware source or header changed during compilation. Run the build again.")
        run_build_step(objcopy, out, log, log)

    code = (out / "firmware.bin").read_bytes()
    if not 0 < len(code) <= 4096:
        raise ValueError(f"Firmware image is {len(code)} bytes, expected 1..4096")
    # The BSP reserves the first 4 KiB. Poison A/B/C until the application writes them.
    ram = code.ljust(4096, b"\0") + b"\xa5" * (3 * 4096)
    image.write_text("".join(f"{word:08x}\n" for word, in struct.iter_unpack("<I", ram)), encoding="ascii")
    record["firmware"] = {"image_bytes": len(code), "elf_sha256": sha256(elf), "ram_hex_sha256": sha256(image)}


def simulate(out, cache, max_cycles, record):
    with tempfile.TemporaryDirectory(prefix="da20261-sdk-compile-", dir=build_root()) as scratch:
        exe, version, key, reference = simulator(
            Path(scratch), cache, True, testbench=FRONTEND / SDK_TB, prefix="sdk")
    cmd = [str(exe), "+IMAGE=ram.hex", f"+MAX_CYCLES={max_cycles}"]
    record["simulator"] = {"version": version, "build_key": key, "rtl_reference": reference}
    record["commands"].append(cmd)
    log = out / "rtl.log"
    with log.open("w", encoding="utf-8") as stream:
        proc = subprocess.run(cmd, cwd=out, stdout=stream, stderr=subprocess.STDOUT)
    exits = []
    diagnostic = None
    with log.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if line.startswith(("SDK_", "[", "%Error")):
                print(line, end="")
            if line.startswith(("SDK_ERROR ", "SDK_TIMEOUT ", "SDK_TRAP ")):
                diagnostic = line.strip()
            match = EXIT_LINE.fullmatch(line.rstrip())
            if match:
                exits.append(dict(zip(EXIT_FIELDS, map(int, match.groups()))))
    record["rtl_log_sha256"] = sha256(log)
    if proc.returncode or len(exits) != 1:
        reason = diagnostic or f"Missing or invalid MCU exit (simulator status {proc.returncode})"
        raise RuntimeError(f"{reason}. See {log}")
    record["exit"] = exits[0]
    return exits[0]["code"]


def positive_cycles(value):
    count = int(value)
    if not 1 <= count <= 2**31 - 1:
        raise argparse.ArgumentTypeError("expected 1..2147483647 cycles")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name, description in (("build", "compile firmware"), ("run", "build firmware and run the RTL")):
        action = actions.add_parser(name, help=description)
        if name == "build":
            action.add_argument("--research-abi", action="store_true",
                                help="accept the TK64 research ABI used by A1-Compact")
        action.add_argument("sources", nargs="+", type=Path, metavar="SOURCE", help="C or assembly source (one int main(void))")
        action.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()), metavar="DIR",
                            help="parent for a new, separate build/run directory (default: system temp)")
        if name == "run":
            action.add_argument("--cache", type=Path, default=Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "da20261" / "r4.5",
                                help="reusable Verilator/MCU cache")
            action.add_argument("--max-cycles", type=positive_cycles, default=1_000_000,
                                help="RTL clock limit after reset (default: 1000000)")
    package = actions.add_parser("pack", help="make a standalone source distribution")
    package.add_argument("-o", "--output", type=Path, default=Path("da20261-sdk-r4.5.tar.gz"))
    args = parser.parse_args()
    if args.action == "pack":
        print(pack(args.output))
        return 0

    parent = args.out.resolve()
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=f"da20261-{args.action}-", dir=parent))
    print(f"Output: {out}", flush=True)
    research_abi = getattr(args, "research_abi", False)
    record = {"target": "DA20261 TK64 research" if research_abi else "DA20261 r4.5 base",
              "isa": TARGET, "abi": "ilp32", "action": args.action}
    try:
        build_firmware(args.sources, out, record, research_abi=research_abi)
        code = simulate(out, args.cache, args.max_cycles, record) if args.action == "run" else 0
        record["status"] = "ok" if code == 0 else "application_failed"
        return int(code != 0)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        record.update(status="failed", error=str(error))
        raise
    finally:
        (out / "manifest.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    # Verilator can abort on a trap or timeout. Keep the diagnostic log as the run artifact.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Error: {exc}")
