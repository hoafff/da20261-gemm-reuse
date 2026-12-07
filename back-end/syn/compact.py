"""Map the Compact SoC logic at SS and check the serialized netlist and all SRAM masters."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FE = ROOT / "front-end"
EDA = ROOT / "tools/eda"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    manifest = ROOT / "back-end/macros/manifest.json"
    design = json.loads(manifest.read_text())
    target = design["physical_target"]
    top = design["top"]
    masters = [entry["physical_target"] for entry in design["candidates"] if "physical_target" in entry]
    liberty = ROOT / target["standard_cell_liberty"]
    filelist = ROOT / target["filelist"]
    lef = ROOT / "back-end/tech/sky130/lef/sky130_scl_9T.lef"
    inputs = {manifest, liberty, lef, filelist}
    for line in filelist.read_text().splitlines():
        if line.startswith("+incdir+"):
            headers = (FE / line.removeprefix("+incdir+")).iterdir()
            inputs.update(p for p in headers if p.suffix in (".vh", ".svh"))
        else:
            inputs.add(FE / line)
    (out / "rtl").symlink_to(FE / "rtl", target_is_directory=True)
    (out / "ss.lib").symlink_to(liberty)
    for master in masters:
        model = ROOT / master["verilog_model"]
        (out / model.name).symlink_to(model)
        inputs.add(model)
    models = " ".join(Path(m["verilog_model"]).name for m in masters)
    parameters = " ".join(f"-G {key}={v}" for key, v in target["parameters"].items())
    delay_ps = round(target["clock_period_ns"] * 1000)
    script = f"""read_verilog -lib {models}
read_slang --keep-hierarchy --top {top} {parameters} -f {filelist.relative_to(FE)}
hierarchy -check -top {top}
synth -top {top} -flatten -noabc -noshare
scc -expect 0
dfflibmap -liberty ss.lib
abc -D {delay_ps} -liberty ss.lib
clean
write_verilog -noattr -noexpr {top}.v
design -reset
read_liberty -lib ss.lib
read_verilog -lib {models}
read_verilog {top}.v
hierarchy -check -top {top}
check -assert
tee -o cells.json stat -json -liberty ss.lib
"""
    (out / "mapping.ys").write_text(script)
    subprocess.run([EDA, "yosys", "-Q", "-T", "-q", "-l", "yosys.log", "mapping.ys"], cwd=out, check=True)
    stats = json.loads((out / "cells.json").read_text())["modules"]["\\" + top]
    counts = dict(stats["num_cells_by_type"])
    macro_counts = {m["master"]: counts.pop(m["master"], 0) for m in masters}
    if macro_counts != {m["master"]: m["instances"] for m in masters}:
        raise ValueError(f"Unexpected SRAM inventory: {macro_counts}")
    physical = set(re.findall(r"^MACRO\s+(\S+)", lef.read_text(), re.M))
    if not counts or set(counts) - physical or sum(counts.values()) + sum(macro_counts.values()) != stats["num_cells"]:
        raise ValueError("Mapped netlist contains cells outside the two SRAM masters and the 9T LEF")
    summary = {"stage": "standard-cell mapping before layout", "profile": target["profile"], "top": top,
               "parameters": target["parameters"], "standard_cell_pvt": target["pvt"],
               "abc_target_ps": delay_ps, "macro_timing": "uncharacterized at target PVT",
               "sram_instances": macro_counts, "stdcell_instances": sum(counts.values()),
               "stdcell_area_um2": stats["area"], "yosys_scc_before_mapping": 0,
               "yosys": subprocess.check_output([EDA, "yosys", "-V"], text=True).strip(),
               "inputs_sha256": {str(p.relative_to(ROOT)): sha(p) for p in sorted(inputs)},
               "script_sha256": sha(out / "mapping.ys"), "netlist_sha256": sha(out / (top+".v"))}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{top}: {sum(counts.values())} SS standard cells, {macro_counts}, netlist readback PASS")


if __name__ == "__main__":
    main()
