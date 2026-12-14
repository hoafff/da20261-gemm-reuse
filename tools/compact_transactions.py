"""Build and check A1-Compact transaction-level tests using the shared runner."""
from itertools import product
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FE = ROOT / "front-end"
DEPTHS = (63, 64, 65, 73, 74, 85, 86, 102, 103, 127, 128)
SHAPES = tuple(product(range(9, 17), (8, 9, 16, 32), DEPTHS))
NEGATIVE = {"write-address": "WRITE_ADDR_MISMATCH at=64", "write-data": "WRITE_DATA_MISMATCH at=64",
            "write-ack": "WRITE_ACK_MISMATCH at=64", "irq-drop": "IRQ_LEVEL_MISMATCH"}


def require(ok, reason):
    if not ok:
        raise ValueError("Compact transactions: " + reason)


def stimulus(raw, kind, size):
    words = raw.splitlines()
    require(len(words) == 4096, "RAM size")
    if kind == "write":
        words[0xf80//4] = f"{size:08x}"
        for x in range(1024, 3072):
            words[x] = "".join(f"{(29*y + 13*(y>>3) + 7*(y>>1) + 53) & 255:02x}"
                               for y in range(4*x+3, 4*x-1, -1))
    elif kind == "faultirq":
        words[0xf8c//4] = f"{size:08x}"
    else:
        raise ValueError(kind)
    return ("\n".join(words) + "\n").encode()


def execute(out, step, eda, models):
    images = {}
    for kind in ("write", "faultirq", "control"):
        top = "tb_control_edges" if kind == "control" else "tb_compact_" + kind
        directory = out / (kind + "-obj")
        src = ["-GEXPERIMENT=1", "rtl/gemm/control/r4_control.sv"] if kind == "control" else [
            "-DR4_MACRO_SIM", "-f", "rtl/compact.f", *["../" + m for m in models]]
        if kind != "control":
            fw = out / (kind + "-fw")
            step(kind + "-fw", [sys.executable, "-B", "software/sdk/da20261.py", "build", "--research-abi",
                               f"front-end/dv/sequences/compact_{kind}.c", "--out", fw])
            raw, = fw.glob("da20261-build-*/ram.hex")
        step(kind + "-build", [eda, "verilator", "--binary", "--timing", "--assert", "-j", "1",
                              "--top-module", top, "-Wno-fatal", "-MAKEFLAGS",
                              "VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=",
                              "--Mdir", directory, "--timescale", "1ns/1ps", "-Idv/tb", *src, f"dv/tb/{top}.sv"], FE)
        exe = directory / ("V" + top)
        if kind == "control":
            step("control-edges", [exe])
            step("control-base", [sys.executable, "-B", "front-end/dv/tests/blocks.py", "--case", "control",
                                  "--out", out / "base-test"])
            continue

        def build_image(size):
            file = out / f"{kind}-{size}.hex"
            data = stimulus(raw.read_text(), kind, size)
            file.write_bytes(data)
            images[file.name] = sha256(data).hexdigest()
            return "+IMAGE=" + str(file)

        if kind == "write":
            smoke = build_image(2)
            step("write-smoke", [exe, smoke])
            for number, tag in enumerate(("write-address", "write-data", "write-ack"), 1):
                step(tag, [exe, smoke, f"+FAULT={number}"], expected_failure=NEGATIVE[tag])
            step("write-sweep", [exe, build_image(len(SHAPES))])
        else:
            for i in range(8):
                image = build_image(i)
                step(f"irq-{i}", [exe, image, f"+CASE={i}"])
                if i == 4:
                    step("irq-drop", [exe, image, "+CASE=4", "+BAD_IRQ"], expected_failure=NEGATIVE["irq-drop"])
    return images


def check_images(archive, expected):
    actual = {}
    for kind, sizes in (("write", (2, len(SHAPES))), ("faultirq", range(8))):
        raw, = [f for f in archive.namelist() if f.startswith(kind + "-fw/") and f.endswith("/ram.hex")]
        for i in sizes:
            name = f"{kind}-{i}.hex"
            data = archive.read(name)
            require(stimulus(archive.read(raw).decode(), kind, i) == data, "fixture " + name)
            actual[name] = sha256(data).hexdigest()
    require(actual == expected, "fixture hashes")


def check_writes(raw, count):
    rows = [dict((k, int(v)) for k, v in re.findall(r"(\w+)=(\d+)", line))
            for line in raw.splitlines() if line.startswith("WRITE_JOB ")]
    require(len(rows) == count*2 and raw.count(f"WRITE_PASS jobs={2*count} irqs={count}") == 1, "job count")
    for i, (m, n, k) in enumerate(SHAPES[:count]):
        panels = ((m+7)//8)*((n+7)//8)
        for stress in range(2):
            row = rows[2*i+stress]
            expected = dict(id=2*i+stress+1, m=m, n=n, k=k, irq=i % 2, words=m*n, ack=panels, forced=stress*panels*3)
            require(all(row.get(key) == value for key, value in expected.items()), f"shape {i} stress {stress}")
            require(row["stalls"] >= row["forced"] and 0 < row["gap"] < 4096 and row["cycles"] > row["gap"]
                    and row["dma_r"] > 0 and row["dma_r"] == rows[2*i]["dma_r"], f"traffic {i}")
    return {"jobs": len(rows), "max_idle": max(r["gap"] for r in rows),
            **{k: sum(r[k] for r in rows) for k in ("irq", "words", "ack", "forced", "stalls")}}


def check_irq(raw, i):
    mem = i in (1, 2, 5)
    drain = i in (3, 6)
    collision = int(i in (4, 5, 6))
    late = int(i in (0, 4, 7))
    code, addr, info = (0x11, 0x3220, 0xff017702) if mem else (
        (0x15, 0x3220, 0xff017305) if i == 7 else (0x13, 0, 0xff017004))
    pattern = (rf"IRQ_FAULT case={i} cycle=\d+ held={int(not mem)} accepted={int(mem)} "
               rf"collision={collision} both={int(i == 2)} wd_pre=(\d+)")
    hit = re.findall("^" + pattern + "$", raw, re.M)
    require(len(hit) == 1 and (int(hit[0]) == 4095 if i == 7 else int(hit[0]) < 4095), f"IRQ fault {i}")
    bus = [(0x40, 2), (0x1c, 0x515 if drain else 0x635), (0x3c, 0x01000401), (0x48, code), (0x4c, addr),
           (0x50, info), (0x40, 2), (0x40, 0)]
    events = [s for s in raw.splitlines() if s.startswith("IRQ_")]
    order = [f"IRQ_APB step={j} wr={int(j==6)} off={offset:03x} value={value:08x}"
             for j, (offset, value) in enumerate(bus)]
    require(len(events) == 11 and events[0].startswith("IRQ_FAULT ") and events[1:9] == order,
            f"IRQ service {i}")
    require(events[9] == f"IRQ_RESET state={5 if drain else 6} partial={64 if drain else 65} late={late} cause=5 error_isr=1"
            and events[10] == (f"IRQ_PASS case={i} code={code:02x} addr={addr:08x} info={info:08x} "
                               f"old={64 if drain else 65} late={late} collisions={collision} fresh=81 readbacks=81 done_isr=1"),
            f"IRQ reset {i}")
    return {"case": i, "code": code, "held": not mem, "collision": collision, "late": late, "reset": "DRAIN" if drain else "HALT"}


def check_negative(raw, marker):
    failures = [line for line in raw.splitlines() if "%Fatal:" in line or "%Error:" in line]
    require(failures and "%Fatal:" in failures[0] and failures[0].endswith(marker)
            and "WRITE_PASS" not in raw and "IRQ_PASS" not in raw, marker)


def review(log):
    for name, marker in NEGATIVE.items():
        check_negative(log(name), marker)
    check_writes(log("write-smoke"), 2)
    writes = check_writes(log("write-sweep"), len(SHAPES))
    cases = [check_irq(log(f"irq-{i}"), i) for i in range(8)]
    require("DEFAULT_LIMIT experiment=1 chunk=1 wait=8192 progress=1 error=1 drain=1" in log("control-edges")
            and "CONTROL_EDGES_PASS jobs=70 first_fault_checks=40 completions=5 phases=ff counters=8" in log("control-edges")
            and "CONTROL_EDGES_PASS jobs=66 first_fault_checks=37 completions=5 phases=ff counters=8" in log("control-base"),
            "controller edges")
    return {"write": writes, "fault_irq": cases, "negative_checks": list(NEGATIVE)}
