"""Run the modular RTL block regressions and retain a log for every configuration."""
import argparse
import json
from pathlib import Path
import subprocess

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

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--case", choices=[row[0] for row in CASES],action="append")
    args=p.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    results={}
    for name,top,params,marker in CASES:
        if args.case and name not in args.case:
            continue
        case=out/name
        case.mkdir()
        cmd=[FRONT_END.parent/"tools/eda","verilator","--binary","--timing","--assert","-j","1","--top-module",top,
             "-Wno-fatal","-Wno-WIDTHEXPAND","-Wno-WIDTHTRUNC","-Wno-TIMESCALEMOD",
             "-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE= OPT_FAST=-O0 OPT_SLOW=-O0",
             "--Mdir",case/"obj",*params,"-f","rtl/soc.f",f"dv/tb/{top}.sv"]
        with (case/"build.log").open("w") as log:
            status=subprocess.run(cmd,cwd=FRONT_END,stdout=log,stderr=subprocess.STDOUT).returncode
        if status:
            raise SystemExit(f"{name}: build failed, see {case}/build.log")
        proc=subprocess.run([case/"obj"/("V"+top)],cwd=case,capture_output=True,text=True,timeout=120)
        (case/"sim.log").write_text(proc.stdout+proc.stderr)
        lines=[line for line in proc.stdout.splitlines() if line.startswith(marker+" ")]
        if proc.returncode or len(lines)!=1:
            raise SystemExit(f"{name}: missing successful terminal marker, see {case}/sim.log")
        results[name]=lines[0]
        print(name,lines[0],flush=True)
    (out/"summary.json").write_text(json.dumps(results,indent=2)+"\n")

if __name__=="__main__":
    main()
