"""Write and read one actual bitcell from each SRAM SPICE netlist at the target PVT."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

CASES = (
    ("sram22_128x32m4w8", "sram_sp_cell", "bl br vp 0 wl 0 vp"),
    ("sky130_sram_2kbyte_1rw1r_32x512_8", "sky130_fd_bd_sram__openram_dp_cell", "bl br rbl rbr wl rd vp 0"),
)
WRITES = ((0.5, 2), (8, 10))
READS = ((5, 6), (13, 14))


def wordline(windows):
    points = ["0 0"]
    for start, end in sorted(windows):
        points += [f"{start:g}n 0", f"{start + 0.05:g}n 1.62",
                   f"{end:g}n 1.62", f"{end + 0.05:g}n 0"]
    return " ".join(points)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sram-views", type=Path, required=True)
    parser.add_argument("--device-lib", type=Path, required=True, help="complete sky130.lib.spice tree with ss section")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ngspice", default="ngspice")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("use an empty output directory")
    tool = shutil.which(args.ngspice)
    if not tool:
        parser.error("ngspice executable not found")
    version = subprocess.check_output([tool, "--version"], text=True)
    result = {"ngspice": re.search(r"ngspice-[0-9.]+", version).group(), "corner": "ss",
              "voltage_v": 1.62, "temperature_c": 125, "bitline_fixture_fF": 5, "cases": {}}
    dev = args.device_lib.resolve(strict=True)
    result["device_lib_sha256"] = hashlib.sha256(dev.read_bytes()).hexdigest()
    wrapper = dev.parents[2]/"libs.ref/sky130_fd_pr/spice/sky130_fd_pr__special_pfet_latch.pm3.spice"
    wrapper_hash = hashlib.sha256(wrapper.read_bytes()).hexdigest() if wrapper.is_file() else None
    result["legacy_wrapper_sha256"] = wrapper_hash
    for master, cell, terminals in CASES:
        src = (args.sram_views / master / f"{master}.spice").read_bytes()
        match = re.search(rf"(?ims)^\.subckt\s+{cell}\s+.*?^\.ends[^\n]*", src.decode())
        if not match:
            raise ValueError(f"missing bitcell {cell}")
        # open_pdks documents special_pfet_pass as the legacy name for
        # special_pfet_latch. The 2024 alias wrapper puts its callee after
        # its parameters, which ngspice 47 cannot parse. Use the canonical
        # model directly on the same terminals in this simulation fixture.
        bitcell = match[0]
        if wrapper_hash == "a71d8e707ff90f4ee23cfe84c1c660f6c50609ce320c3602573bb646ac510978":
            bitcell = re.sub(r"\bsky130_fd_pr__special_pfet_pass\b", "sky130_fd_pr__special_pfet_latch", bitcell)
        dual = master.startswith("sky130_")
        read_bl, read_br = ("rbl", "rbr") if dual else ("bl", "br")
        # The single-port cell shares its WL between write and read windows.
        wl = wordline(WRITES if dual else WRITES + READS)
        deck = out/f"{master}.sp"
        deck.write_text(f"""DA20261 one-bit SS write, hold and read
.lib "{dev}" ss
.temp 125
{bitcell}
Vpower vp 0 1.62
Xbit {terminals} {cell}
Vword wl 0 PWL({wl})
Vread rd 0 PWL({wordline(READS)})
Vwe we 0 PWL(0 1.62 2.4n 1.62 2.45n 0 7n 0 7.05n 1.62 10.4n 1.62 10.45n 0)
Vdata d 0 PWL(0 0 7n 0 7.05n 1.62)
Vdatab db 0 PWL(0 1.62 7n 1.62 7.05n 0)
Vpre pre 0 PWL(0 0 3n 0 3.05n 1.62 4n 1.62 4.05n 0 11n 0 11.05n 1.62 12n 1.62 12.05n 0)
.model access_switch sw(ron=2 roff=1e12 vt=0.81 vh=0.1)
Sw0 bl d we 0 access_switch
Sw1 br db we 0 access_switch
Sp0 {read_bl} vp pre 0 access_switch
Sp1 {read_br} vp pre 0 access_switch
Cbl {read_bl} 0 5f
Cbr {read_br} 0 5f
.tran 5p 15n
.measure tran stored0 find v(xbit.q) at=2.8n
.measure tran stored1 find v(xbit.q) at=10.8n
.measure tran differential0 find par('v({read_br})-v({read_bl})') at=5.8n
.measure tran differential1 find par('v({read_bl})-v({read_br})') at=13.8n
.end
""")
        log = out/f"{master}.log"
        with log.open("w") as f:
            subprocess.run([tool, "-b", deck], cwd=out, stdout=f, stderr=subprocess.STDOUT, check=True)
        output = log.read_text(errors="replace")
        measures = {name: float(val) for name, val in re.findall(
            r"(?mi)^(stored[01]|differential[01])\s*=\s*([-+0-9.eE]+)", output)}
        if len(measures) != 4 or not (measures["stored0"] < 0.324 and measures["stored1"] > 1.296
                                      and min(measures["differential0"], measures["differential1"]) > 0.1):
            raise SystemExit(f"write/hold/read failed for {cell}: {measures}; see {log}")
        result["cases"][master] = {"bitcell": cell, "netlist_sha256": hashlib.sha256(src).hexdigest(),
                                    "legacy_pfet_alias_normalized": bitcell != match[0], "measurements_v": measures}
        print(cell, measures)
    (out/"summary.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
