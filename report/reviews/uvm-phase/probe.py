"""Replay first diagnostics of two pinned observer versions, without DUT or UVM phases."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import re
import subprocess as sp


HERE = Path(__file__).resolve().parent
SOURCE_DIGESTS = {
    "baseline": "40180374a76d4d5b0f3a1fc7fd22b63daa4e54161cacafbd96f1341c9957e392",
    "revised": "ecfac18e71616702a8b1d9aa2997c9cab3aab2e0aa65f0d56e7761b93449d6f0",
}
HEADER = """`define uvm_fatal(TAG,WHY) begin if (!failed) $display("SAMPLE_REJECT %s %s",TAG,WHY); failed=1; return; end
module protocol_tb;
  import mdv_types::*;
  bit failed;
  typedef struct packed {sample_t s;} observation;
"""


def render(pkg):
    # Members and sampled functions only. Make class-method lifetime explicit
    # in a module. Keep the actual begin_job, write and included checkers.
    def section(start, end):
        a = pkg.index(start)
        return pkg[a:pkg.index(end, a)]

    fields = section("    int fd, inject,", "    function new(")
    methods = section("    function void begin_job", "    function void check_phase")
    return HEADER + fields + methods.replace("function void", "function automatic void") + (HERE / "trace.sv").read_text()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=SOURCE_DIGESTS)
    parser.add_argument("tree", type=Path, help="trusted project root at the selected revision")
    parser.add_argument("out", type=Path, help="fresh build directory")
    args = parser.parse_args()
    src = args.tree.resolve() / "front-end/uvm/mdv"
    eda = args.tree.resolve() / "tools/eda"
    inputs = [src / f for f in ("mdv_bus.sv", "mdv_pkg.sv", "core.svh", "dma.svh", "soc.svh")] + [eda]
    if sha256(b"".join(f.read_bytes() for f in inputs)).hexdigest() != SOURCE_DIGESTS[args.version]:
        raise ValueError("selected source version does not match the six pinned files")
    with (HERE / "cases.csv").open(newline="") as stream:
        cases = list(csv.DictReader(stream))
    if len(cases) != 19 or len({r["sample"] for r in cases}) != 19:
        raise ValueError("unexpected case inventory")

    out = args.out.resolve()
    out.mkdir()
    tb = out / "protocol_tb.sv"
    tb.write_text(render((src / "mdv_pkg.sv").read_text()))
    plan = out / "plan.txt"
    # Two 1x1x1 jobs: signed (-2) * 7 = -14, polling followed by IRQ.
    plan.write_text("2\n" + "".join(
        f"1 1 1 {mode} 2 2\n1000 fe\n2000 7\nfe 1 0\n7 1 1\n0 fffffff2 1\n" for mode in (0, 1)
    ))
    with (out / "build.log").open("w") as log:
        sp.run([eda, "verilator", "--binary", "--output-split", "0", "--top-module", "protocol_tb",
                "-j", "1", "--Mdir", out / "obj", "--timing", "-I" + str(src), src / "mdv_bus.sv", tb,
                "-MAKEFLAGS", "OPT_FAST=-O0 OPT_SLOW=-O0 OBJCACHE= VM_PARALLEL_BUILDS=0"],
               cwd=out, stdout=log, stderr=sp.STDOUT, check=True)

    for i, row in enumerate(cases):
        log = sp.check_output([out / "obj/Vprotocol_tb", "+PLAN=" + str(plan), f"+CASE={i}"], cwd=out, text=True)
        (out / f"case-{i:02d}.log").write_text(log)
        results = re.findall(r"^SAMPLE_REJECT (\w+) ", log, re.M)
        results += ["ACCEPT"] * len(re.findall(r"^SAMPLE_ACCEPT checked=2 irqs=1$", log, re.M))
        if results != [row[args.version]]:
            raise RuntimeError(f"{row['sample']}: expected {row[args.version]}, observed {results}")
        print(f"{i:2} {row['sample']:<25s} {results[0]}")
    print(f"PHASE_COMPARISON_OK version={args.version} cases={len(cases)}")


if __name__ == "__main__":
    main()
