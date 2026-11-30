"""Map one r4_dot4 with the pinned Sky130 TT library and run its existing functional test."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
EDA = ROOT / "tools/eda"
RTL = ROOT / "front-end/rtl"
BENCH = ROOT / "front-end/dv/tb/tb_macro_ports.sv"
LIBRARY = "sky130_tt_1.8_25_nldm.lib"

FLOW = """read_verilog -sv r4_dot4.sv
synth -top r4_dot4 -noabc
abc -liberty tt.lib
clean
read_liberty -lib -ignore_miss_func tt.lib
hierarchy -check -top r4_dot4
check -assert
tee -o cells.json stat -json -liberty tt.lib
write_verilog -noattr mapped.v
design -reset
read_liberty -ignore_miss_func tt.lib
read_verilog mapped.v
hierarchy -check -top r4_dot4
write_verilog -noattr functional.v
"""


def map_and_test(out, tech):
    liberty = tech / "lib" / LIBRARY
    cell_lef = tech / "lef/sky130_scl_9T.lef"
    dot4 = RTL / "gemm/compute/r4_dot4.sv"
    for source in (liberty, cell_lef, dot4, BENCH):
        if not source.is_file():
            raise FileNotFoundError(source)
    out.mkdir(parents=True, exist_ok=False)
    (out / "tt.lib").symlink_to(liberty)
    (out / "r4_dot4.sv").symlink_to(dot4)
    (out / "mapping.ys").write_text(FLOW)
    subprocess.run([EDA, "yosys", "-Q", "-T", "-q", "-l", "yosys.log", "mapping.ys"],
                   cwd=out, check=True)
    stats = json.loads((out / "cells.json").read_text())["modules"]["\\r4_dot4"]
    cells = Counter(stats["num_cells_by_type"])
    physical_cells = set(re.findall(r"^MACRO\s+(\S+)", cell_lef.read_text(), re.M))
    if not cells or set(cells) - physical_cells or sum(cells.values()) != stats["num_cells"]:
        raise ValueError("Mapped cell inventory differs from the supplied cell LEF")

    # The synthesis netlist supplies r4_dot4. Only the two memory wrappers are behavioral.
    subprocess.run([EDA, "iverilog", "-g2012", "-s", "tb_macro_ports", "-o", "sim",
                    "functional.v", RTL / "macros/r4_operand_sram.sv",
                    RTL / "macros/r4_system_sram.sv", BENCH], cwd=out, check=True)
    with (out / "simulation.log").open("w") as log:
        subprocess.run([EDA, "vvp", "sim"], cwd=out, stdout=log, stderr=subprocess.STDOUT,
                       check=True)
    markers = [line for line in (out / "simulation.log").read_text().splitlines()
               if line.startswith("MACRO_PORTS_PASS ")]
    if len(markers) != 1 or "dot_vectors=260" not in markers[0].split():
        raise ValueError("The mapped Dot4 did not complete the 260 signed test vectors")
    inputs = (dot4, BENCH, liberty, cell_lef)
    revision = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                              capture_output=True, text=True) if (ROOT / ".git").exists() else None
    summary = {
        "top": "r4_dot4", "stage": "combinational standard-cell mapping; zero-delay functional simulation",
        "corner": "TT 1.8 V 25 C", "library": LIBRARY,
        "revision": revision.stdout.strip() if revision and revision.returncode == 0 else None,
        "yosys": subprocess.check_output([EDA, "yosys", "-V"], text=True).strip(),
        "iverilog": subprocess.run([EDA, "iverilog", "-V"], capture_output=True,
                                   text=True, check=True).stdout.splitlines()[0],
        "mapped_cells": stats["num_cells"], "cell_types": dict(sorted(cells.items())),
        "liberty_area_sum": stats["area"], "testbench_marker": markers[0],
        "input_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"r4_dot4: {sum(cells.values())} mapped cells; {len(cells)} LEF masters; 260 test vectors passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tech", type=Path, default=ROOT / "back-end/tech/sky130")
    args = parser.parse_args()
    map_and_test(args.out.resolve(), args.tech.resolve())
