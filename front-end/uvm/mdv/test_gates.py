"""Offline gate regressions: synthetic metadata and logs, no simulator or UVM."""
import sys

from evidence import NEGATIVE_SITES
from verify import (EDA, FE, HERE, ROOT, MODELS, NEGATIVE, check_setup,
                    require, strict_negative)


def reject(callback, *args):
    try:
        callback(*args)
    except (RuntimeError, ValueError):
        return
    raise RuntimeError("unexpected evidence acceptance")


def commands():
    out = ROOT / "build/fixture"
    uv = out / "1800.2-2020.3.2/src"
    version = [EDA, "verilator", "--version"]
    firmware = [sys.executable, "-B", "software/sdk/da20261.py", "build",
                "--research-abi", HERE/"jobs.c", "--out", out/"fw"]
    build = [EDA, "verilator", "--binary", "--timing", "--assert", "--coverage-user",
             "--timescale", "1ns/1ps", "--top-module", "mdv_tb", "-j", "1",
             "--output-groups", "18", "-DUVM_NO_DPI", "-I"+str(uv), "-I"+str(out),
             "-Iuvm/ctrl", "-Iuvm/mdv", "-Idv/tb", uv/"uvm_pkg.sv",
             "-DR4_MACRO_SIM", "-Wno-fatal", "-f", "rtl/compact.f",
             ROOT/MODELS[0], ROOT/MODELS[1],
             "uvm/mdv/mdv_bus.sv", "uvm/mdv/mdv_pkg.sv", "uvm/mdv/mdv_tb.sv",
             "--Mdir", out/"obj", "-MAKEFLAGS", "OPT_FAST=-O0 OPT_SLOW=-O0 OBJCACHE="]
    rejected = 0
    for name, cwd, command in (("version", ROOT, version), ("firmware", ROOT, firmware),
                               ("build", FE, build)):
        rec = dict(name=name, cwd=str(cwd), argv=list(map(str, command)), expected_fatal=None)
        args = out, {"jobs": 1}
        check_setup(*args, rec, "soc")
        reject(check_setup, *args, {**rec, "cwd": str(cwd/"wrong")}, "soc")
        rejected += 1
        for pos in range(len(command)):
            bad = rec["argv"].copy()
            bad[pos] += "-wrong"
            reject(check_setup, *args, {**rec, "argv": bad}, "soc")
            rejected += 1
    print(f"SETUP_GATE_OK good=3 rejected={rejected}")


def locations():
    require(set(NEGATIVE_SITES) == {v for cases in NEGATIVE.values() for v in cases.values()},
            "unmapped negative control")
    # Catch source moves at review time, before scheduling a long simulation.
    for marker, (_, path, line, _) in NEGATIVE_SITES.items():
        source = HERE.parent/path
        if not source.is_file() and path.startswith("ctrl/"):
            continue  # The standalone trace/oracle checks don't require the controller.
        lines = source.read_text().splitlines()
        require(len(lines) >= line and ('uvm_fatal("'+marker+'"') in
                "\n".join(lines[line-2:line]), f"{marker} source location changed")
    log = """INJECT corrupt_data64
UVM_FATAL uvm/mdv/dma.svh(26) @ 1000: uvm_test_top.sb [DMA_WRITE_DATA] job=1 write=64
--- UVM Report Summary ---
UVM_ERROR : 0
UVM_FATAL : 1
Verilog $finish
"""
    marker = "[DMA_WRITE_DATA]"
    strict_negative(log, 0, marker)
    changes = [("corrupt_data64", "swapped_region"), ("write=64", "write=65"),
               ("job=1", "job=2"), ("dma.svh(26)", "dma.svh(25)"),
               ("dma.svh", "core.svh"), (marker, "[DMA_ACK]")]
    for old, new in changes:
        require(log.count(old) == 1, f"invalid fixture for {old}")
        reject(strict_negative, log.replace(old, new), 0, marker)
    ack = (log.replace("corrupt_data64", "premature_ack64")
           .replace("dma.svh(26)", "dma.svh(9)").replace(marker, "[DMA_ACK]")
           .replace("write=64", "write=64 incorrect panel boundary"))
    strict_negative(ack, 0, "[DMA_ACK]")
    reject(strict_negative, ack.replace("job=1 write=64 ", ""), 0, "[DMA_ACK]")
    print(f"LOCATION_GATE_OK good=2 rejected={len(changes)+1}")


if __name__ == "__main__":
    commands()
    locations()
