"""Read the entire C matrix and the polling SDK's error diagnosis across a real panel boundary."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from boot import CASES, HERE, ROOT, archive, save_json, sha, verify_files

E = ROOT / "evidence/compact/preflight/writer-drain/panels"
TOP = "tb_writer_panels"
SDK = ROOT / "software/sdk/da20261.py"


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with (out / "sdk.log").open("w") as f:
        subprocess.run(
            [
                sys.executable,
                "-B",
                SDK,
                "build",
                "--research-abi",
                HERE / "panels.c",
                "--out",
                out / "sdk",
            ],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.STDOUT,
            check=True,
        )
    (sdk,) = (out / "sdk").glob("da20261-build-*")
    for n in ("manifest.json", "firmware.elf", "firmware.bin", "ram.hex"):
        shutil.copyfile(sdk / n, out / n)
    # Bind the active Compact hierarchy directly. Legacy captured commands
    # contain a different decoder and must not establish current provenance.
    models = ["vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
              "vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v"]
    files = ROOT / "front-end/rtl/compact.f"
    hdl = [*models, "front-end/rtl/compact.f", "front-end/dv/tb/compact_boot.svh",
           "front-end/rtl/compact/r4_a_pack.svh", "front-end/rtl/mcu/defines/riscv_core_defines.vh"]
    hdl.extend("front-end/" + line for line in files.read_text().splitlines() if line.startswith("rtl/"))
    cmd = [str(ROOT/"tools/eda"), "verilator", "--binary", "--timing", "--assert",
           "-j", "2", "--top-module", TOP, "-Wno-fatal", "-Wno-WIDTHEXPAND", "-Wno-WIDTHTRUNC",
           "-Wno-TIMESCALEMOD", "--timescale", "1ns/1ps", "-Idv/tb", "-DR4_MACRO_SIM",
           "-f", "rtl/compact.f", *["../"+n for n in models], str(HERE/"tb_panels.sv"),
           "--Mdir", str(out/"obj")]
    dependencies = {p: sha(ROOT / p) for p in hdl}
    with (out / "build.log").open("w") as f:
        subprocess.run(
            cmd, cwd=ROOT / "front-end", stdout=f, stderr=subprocess.STDOUT, check=True
        )
    paths = (
        HERE / "panels.c",
        HERE / "tb_panels.sv",
        HERE / "panels.py",
        HERE / "boot.py",
        ROOT / "research/experiment_capture.py",
        E / "decision.json",
        E / "recovery-decision.json",
        SDK,
    )
    save_json(
        out / "inputs.json",
        {
            "sources": {str(p.relative_to(ROOT)): sha(p) for p in paths},
            "hdl": dependencies,
            "command": cmd,
            "version": subprocess.check_output(
                [ROOT / "tools/eda", "verilator", "--version"], text=True
            ).strip(),
        },
    )
    for mode in range(5):
        with (out / f"case{mode}.log").open("w") as f:
            proc = subprocess.run(
                [
                    out / "obj" / ("V" + TOP),
                    f"+IMAGE={out / 'ram.hex'}",
                    f"+CASE={mode}",
                ],
                cwd=out,
                stdout=f,
                stderr=subprocess.STDOUT,
                timeout=45,
            )
        if proc.returncode:
            raise RuntimeError((out / f"case{mode}.log").read_text()[-1200:])
        print(CASES[mode], flush=True)


def result(out):
    info = json.loads((out / "inputs.json").read_bytes())
    verify_files(ROOT, info["sources"])
    verify_files(ROOT, info["hdl"])
    sdk = json.loads((out / "manifest.json").read_bytes())
    with tempfile.TemporaryDirectory() as t:
        binary = Path(t) / "fw.bin"
        subprocess.run(
            ["llvm-objcopy", "-O", "binary", out / "firmware.elf", binary], check=True
        )
        code = binary.read_bytes()
    ram = b"".join(
        int(w, 16).to_bytes(4, "little")
        for w in (out / "ram.hex").read_text().splitlines()
    )
    if (
        code != (out / "firmware.bin").read_bytes()
        or ram != code.ljust(4096, b"\0") + b"\xa5" * 12288
        or sha(out / "firmware.elf") != sdk["firmware"]["elf_sha256"]
        or sha(out / "ram.hex") != sdk["firmware"]["ram_hex_sha256"]
        or list(sdk["application_sources"].values()) != [sha(HERE / "panels.c")]
    ):
        raise ValueError("SDK or boot memory mismatch")
    main_dis = subprocess.check_output(
        ["llvm-objdump", "-d", "--disassemble-symbols=main", out / "firmware.elf"],
        text=True,
    )
    records = {}
    for case, label in enumerate(CASES):
        log = (out / f"case{case}.log").read_text()
        (end,) = re.findall(r"^PANEL_END (.+)$", log, re.M)
        bad = case >= 2
        code = 0x11 if case == 3 else 0x13 if bad else 0
        writes = 81 if not bad else 64 if case == 4 else 65
        r = dict(field.split("=", 1) for field in end.split())
        mask = int(r.pop("mask").replace("_", ""), 16)
        metrics = {
            k: int(
                v, 16 if k in ("code", "addr", "info", "csr_panels", "target") else 10
            )
            for k, v in r.items()
        }
        first_panel = {row * 9 + col for row in range(8) for col in range(8)}
        expected = (
            set(range(81))
            if not bad
            else first_panel | ({8} if writes == 65 else set())
        )
        target = re.findall(
            r"^PANEL_TARGET cycle=(\d+) addr=00003220 value=36 halt=(\d+)$", log, re.M
        )
        errors = re.findall(
            r"^PANEL_ERROR cycle=(\d+) code=(\w+) committed=(\d+) written=(\d+)$",
            log,
            re.M,
        )
        guard = re.findall(
            r"^PROTECTED_C cycle=(\d+) held=0 debt=0 panels=1$", log, re.M
        )
        trap = re.findall(r"^HALT_TRAP cycle=(\d+) cause=5 pc=([0-9a-f]+)$", log, re.M)
        recovery = re.findall(r"^C_RECOVERY cycle=(\d+) lock=0 dma_debt=0$", log, re.M)
        if not len(guard) == len(trap) == len(recovery) == int(bad):
            raise ValueError(
                "Missing independent observations of the protected load or reboot"
            )
        load_pc = None
        if bad:
            load_pc = int(trap[0][1], 16)
            if not (
                int(errors[0][0])
                < int(guard[0])
                < int(trap[0][0])
                < int(recovery[0])
                < metrics["cycles"]
            ) or not re.search(
                rf"^\s*{load_pc:x}:\s+[0-9a-f]+\s+lw\s+zero,", main_dis, re.M
            ):
                raise ValueError(
                    "Protected load order, exception PC or instruction mismatch"
                )
        observed = {i for i in range(96) if mask & (1 << i)}
        predicted = {
            "case": case,
            "sdk": 8 if bad else 0,
            "code": code,
            "pending": 2 if bad else 1,
            "after": 0,
            "writes": writes,
            "panel": 1 if bad else 4,
            "late": int(case == 2),
            "target": 0x12345678 if case == 4 else 36,
        }
        if not (
            observed == expected
            and len(target) == int(case != 4)
            and len(errors) == int(bad)
            and all(metrics[k] == v for k, v in predicted.items())
            and metrics["csr_panels"] & 31 == metrics["panel"]
            and (metrics["csr_panels"] >> 8) & 31 == 4
            and "%Fatal" not in log
        ):
            raise ValueError(
                f"Wrong software or bus observation for {label}: {metrics}"
            )
        if bad:
            cyc, err, committed, count = errors[0]
            if (int(err, 16), int(committed), int(count)) != (
                code,
                1,
                65 if case == 3 else 64,
            ):
                raise ValueError("Error timing or count")
            if case == 2 and (int(cyc) >= int(target[0][0]) or target[0][1] != "1"):
                raise ValueError("Missed late write")
            if case == 3 and (
                int(cyc) != int(target[0][0]) + 1
                or metrics["addr"] != 0x3220
                or (metrics["info"] >> 8) & 7 != 7
                or (metrics["info"] >> 16) & 255 != 1
            ):
                raise ValueError("Wrong accepted-write diagnostic")
        records[label] = {
            **metrics,
            "changed_indices": sorted(observed),
            "target_cycle": int(target[0][0]) if target else None,
            "error_cycle": int(errors[0][0]) if errors else None,
            "blocked_load_cycle": int(guard[0]) if guard else None,
            "trap_load_pc": load_pc,
            "recovery_readback_cycle": int(recovery[0]) if recovery else None,
        }
    return {
        "cases": records,
        "firmware_elf_sha256": sha(out / "firmware.elf"),
        "compiler": sdk["toolchain"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--run", type=Path)
    group.add_argument("--capture", type=Path)
    args = parser.parse_args()
    if args.run:
        run(args.run.resolve())
        result(args.run)
    elif args.capture:
        p = args.capture
        found = result(p)
        if (E / "boots.tar.gz").exists() or (E / "result.json").exists():
            raise ValueError("Select fresh capture")
        names = [
            "inputs.json",
            "build.log",
            "sdk.log",
            "manifest.json",
            "firmware.bin",
            "firmware.elf",
            "ram.hex",
            *[f"case{i}.log" for i in range(5)],
        ]
        archive(p, names, E / "boots.tar.gz")
        save_json(E / "result.json", found)
    else:
        with tempfile.TemporaryDirectory() as t, tarfile.open(E / "boots.tar.gz") as a:
            a.extractall(t, filter="data")
            if result(Path(t)) != json.loads((E / "result.json").read_bytes()):
                raise ValueError("Panel replay differs")
    print("PANEL_CHECK")
