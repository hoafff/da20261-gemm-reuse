"""Run the modular RTL block regressions and retain a log for every configuration."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

FRONT_END = Path(__file__).resolve().parents[2]
CASES = [
    ("macro-ports", "tb_macro_ports", [], "MACRO_PORTS_PASS"),
    ("fabric", "tb_fabric", [], "FABRIC_PASS"),
    ("csr-base", "tb_registers", [], "REGS_PASS"),
    ("csr-research", "tb_registers", ["-GEXPERIMENT=1"], "REGS_PASS"),
    ("control", "tb_control_edges", [], "CONTROL_EDGES_PASS"),
    ("dma-e2", "tb_r45_dma", [], "R45_DMA_PASS"),
    ("dma-e1", "tb_r45_dma", ["-GE1=1","-GTK=64"], "R45_DMA_PASS"),
    ("core-base", "tb_native_r45", [], "NATIVE_R45_PASS"),
    ("core-reload", "tb_native_r45", ["-GA_ONLY=1"], "NATIVE_R45_PASS"),
    ("core-retain", "tb_native_r45", ["-GA_ONLY=1","-GRETAIN_A=1"], "NATIVE_R45_PASS"),
]
COMPACT_CASES = [
    ("physical-ports", "tb_compact_ports", [], "COMPACT_PORTS_PASS"),
    ("fast-e2", "tb_r45_dma", ["-GFAST=1"], "R45_DMA_PASS"),
    ("fast-e1", "tb_r45_dma", ["-GE1=1", "-GTK=64", "-GFAST=1"], "R45_DMA_PASS"),
    ("compact-native", "tb_native_r45", ["-GA_ONLY=1", "-GRETAIN_A=1", "-GCOMPACT=1"], "NATIVE_R45_PASS"),
    ("compact-soc", "tb_compact_soc", [], "COMPACT_SOC_PASS"),
    ("compact-ocr", "tb_compact_mlp", [], "COMPACT_OCR_PASS"),
]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--compact", action="store_true", help="TK64 Compact with the SKY130 SRAM models")
    p.add_argument("--case", action="append")
    args=p.parse_args()
    cases = COMPACT_CASES if args.compact else CASES
    if args.case and set(args.case) - {row[0] for row in cases}:
        p.error("choose a case in the selected suite: " + ", ".join(row[0] for row in cases))
    sources = ["-f", "rtl/soc.f"]
    if args.compact:
        sources = ["--timescale", "1ns/1ps", "-Idv/tb", "-DR4_MACRO_SIM", "-f", "rtl/compact.f",
                   "../vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
                   "../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v"]
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    results={}
    for name,top,params,marker in cases:
        if args.case and name not in args.case:
            continue
        case=out/name
        case.mkdir()
        opt = "" if name in ("compact-soc","compact-ocr") else " OPT_FAST=-O0 OPT_SLOW=-O0"
        cmd=[FRONT_END.parent/"tools/eda","verilator","--binary","--timing","--assert","-j","1","--top-module",top,
             "-Wno-fatal","-Wno-WIDTHEXPAND","-Wno-WIDTHTRUNC","-Wno-TIMESCALEMOD",
             "-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=" + opt,
             "--Mdir",case/"obj",*params,*sources,f"dv/tb/{top}.sv"]
        with (case/"build.log").open("w") as log:
            status=subprocess.run(cmd,cwd=FRONT_END,stdout=log,stderr=subprocess.STDOUT).returncode
        if status:
            raise SystemExit(f"{name}: build failed, see {case}/build.log")
        sim = [case/"obj"/("V"+top)]
        if name == "compact-ocr":
            from compact_ocr import run_ocr
            results[name] = run_ocr(sim[0], case)
            print(name, results[name], flush=True)
            continue
        if name == "compact-soc":
            subprocess.run([sys.executable, "-B", FRONT_END.parent/"software/sdk/da20261.py",
                            "build", "--research-abi", FRONT_END/"dv/sequences/compact_jobs.c",
                            "--out", case/"firmware"], check=True)
            image, = (case/"firmware").glob("da20261-build-*/ram.hex")
            sim.append("+IMAGE=" + str(image))
        proc=subprocess.run(sim,cwd=case,capture_output=True,text=True,timeout=300 if name=="compact-soc" else 120)
        (case/"sim.log").write_text(proc.stdout+proc.stderr)
        lines=[line for line in proc.stdout.splitlines() if line.startswith(marker+" ")]
        if proc.returncode or len(lines)!=1:
            raise SystemExit(f"{name}: missing successful terminal marker, see {case}/sim.log")
        if args.compact and top == "tb_r45_dma" and not lines[0].endswith("checks=441"):
            raise SystemExit(f"{name}: incomplete DMA checks, see {case}/sim.log")
        if name == "compact-soc":
            fault = subprocess.run([*sim, "+AGU_FAULT"], cwd=case, capture_output=True, text=True, timeout=120)
            (case/"agu.log").write_text(fault.stdout + fault.stderr)
            if fault.returncode or "COMPACT_AGU_PASS code=14 accepted=0 debt=0" not in fault.stdout.splitlines():
                raise SystemExit(f"{name}: AGU fault recovery failed, see {case}/agu.log")
        results[name]=lines[0]
        print(name,lines[0],flush=True)
    (out/"summary.json").write_text(json.dumps(results,indent=2)+"\n")

if __name__=="__main__":
    main()
