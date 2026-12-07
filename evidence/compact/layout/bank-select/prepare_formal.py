"""Prepare an induction miter comparing the two actual SRAM adapters."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("reference", type=Path)
parser.add_argument("candidate", type=Path)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
args.out.mkdir(parents=True, exist_ok=False)

# Both adapters receive the same arbitrary 256-bit SRAM outputs on each port.
ports = """input wire [255:0] raw0,raw1, output wire observe0,observe1,
    output wire [2:0] select0,select1, output wire [31:0] save0,save1,"""
observations = """    for (genvar i=0; i<8; i++) begin
        assign q0[i] = raw0[32*i +: 32];
        assign q1[i] = raw1[32*i +: 32];
    end
    assign observe0 = read0; assign observe1 = read1;
    assign select0 = bank0; assign select1 = bank1;
    assign save0 = held0; assign save1 = held1;
"""
original_macro = None
for name, path in (("reference", args.reference), ("candidate", args.candidate)):
    text = path.read_text()
    begin = text.index("    for (genvar i = 0; i < 8; i++) begin : banks")
    end = text.index("    // Q becomes valid", begin)
    macro = text[begin:end]
    if original_macro is not None and macro != original_macro:
        raise ValueError("Physical macro pin connections differ between adapters")
    original_macro = macro
    adapter = (text[:begin] + observations + text[end:]).replace(
        "module r4_system_sram (", f"module {name}_ram (\n    {ports}"
    )
    (args.out / f"{name}.sv").write_text(adapter)
for name in ("compare.sv", "compare.sby"):
    shutil.copyfile(Path(__file__).with_name(name), args.out / name)
