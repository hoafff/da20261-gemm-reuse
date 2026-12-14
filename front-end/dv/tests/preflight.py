"""Run the complete shape sweep and a 32-bit address-wrap mutation against the production APB controller."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
DUT = ROOT / "front-end/rtl/gemm/control/r4_control.sv"
BENCH = Path(__file__).with_suffix(".cpp")
DECISION = ROOT / "evidence/compact/preflight/decision.json"
TOOL = ROOT / "tools/eda"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = DUT.read_text()
    declaration = "wire [32:0] hi_a ="
    if source.count(declaration) != 1:
        raise ValueError("Review the address-width mutation against the current RTL")
    mutation = out / DUT.name
    mutation.write_text(source.replace(declaration, "wire [31:0] hi_a ="))
    version = subprocess.check_output([TOOL, "verilator", "--version"], text=True).strip()
    sources = [DUT, BENCH, Path(__file__).resolve(), DECISION]
    summary = {"verilator": version, "parameter": "EXPERIMENT=1",
               "sources": {str(p.relative_to(ROOT)): digest(p) for p in sources},
               "mutant_sha256": digest(mutation), "runs": {}}
    for variant, dut in (("native", DUT), ("wrap32", mutation)):
        build = out / variant
        command = [TOOL, "verilator", "--cc", "--exe", "--build", "-j", "1", "-Wno-fatal",
                   "--assert", "--x-initial", "0", "--top-module", "r4_control", "-GEXPERIMENT=1",
                   "--Mdir", build, dut, BENCH]
        with (out / (variant + ".build.log")).open("xb") as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
        result = subprocess.run([build / "Vr4_control"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                cwd=out, text=True)
        (out / (variant + ".log")).write_text(result.stdout)
        msg = result.stdout.strip()
        if variant == "native":
            match = re.fullmatch(
                r"PREFLIGHT_PASS shapes=(\d+) boundary=(\d+)((?: code[0-5]=\d+){6})", msg
            )
            if result.returncode or not match:
                raise RuntimeError(msg)
            shapes, boundaries = map(int, match.group(1, 2))
            counts = {int(i): int(n) for i, n in re.findall(r"code(\d)=(\d+)", match.group(3))}
            if shapes != 32 * 32 * 128 or set(counts) != set(range(6)) or min(counts.values()) < 1 or (
                sum(counts.values()) != shapes + boundaries or counts[0] <= shapes
            ):
                raise ValueError("Shape sweep, error class or valid boundary coverage is incomplete")
        elif result.returncode != 1 or msg != (
            "PREFLIGHT_MISMATCH m=2 n=1 k=4 a=0xfffffff8 b=0x2000 c=0x3000 wd=0 code=3 ACCESS err "
            "expected=1 observed=0"
        ):
            raise ValueError("The isolated arithmetic mutation did not fail on the predicted observation: " + msg)
        summary["runs"][variant] = {"exit": result.returncode, "observation": msg}
    (out / "result.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--compare", type=Path)
    args = cli.parse_args()
    measured = run(args.out)
    if args.compare and measured != json.loads(args.compare.read_bytes()):
        raise SystemExit("Run differs from the archived result")
    for variant, info in measured["runs"].items():
        print(variant, info["exit"], info["observation"])
