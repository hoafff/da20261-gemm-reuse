"""Compare two activation implementations on the same physical Compact SoC and Optdigits data."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
APP = ROOT / "software/apps/optdigits_mlp"
sys.path.insert(0, str(APP))
from build import firmware_command
sys.path.insert(0, str(ROOT / "front-end/dv/tests"))
from compact_ocr import run_ocr

STAGES = ("preprocess", "fc1", "activation", "fc2", "labels")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measurements(run, packed):
    meta = json.loads((run / "result.json").read_text())
    totals = dict.fromkeys(STAGES, 0)
    stages, stores = [], []
    images = batches = writes = 0
    for line in (run / "sim.log").read_text().splitlines():
        if line.startswith("COMPACT_OCR_STAGE "):
            match = re.fullmatch(r"COMPACT_OCR_STAGE marker=(\d+) tick=(\d+) cycles=(\d+)", line)
            stages.append(tuple(map(int, match.groups())))
        elif line.startswith("COMPACT_ACTIVATION "):
            match = re.fullmatch(r"COMPACT_ACTIVATION stores=(\d+) bytes=(\d+)", line)
            stores.append(tuple(map(int, match.groups())))
        elif line.startswith("COMPACT_OCR_BATCH "):
            m = re.fullmatch(r"COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)", line)
            rows, window = map(int, m.groups())
            if [s[0] for s in stages] != list(range(2, 7)) or sum(s[2] for s in stages) != window:
                raise ValueError(f"{run}: incomplete stage window")
            if any(t[1]-p[1] != t[2] for p, t in zip(stages, stages[1:])):
                raise ValueError(f"{run}: inconsistent absolute marker timestamps")
            if stores != [(rows * (8 if packed else 32), rows * 32)]:
                raise ValueError(f"{run}: unexpected stores {stores} for {rows} rows")
            for name, stage in zip(STAGES, stages):
                totals[name] += stage[2]
            writes += stores[0][0]
            images += rows
            batches += 1
            stages.clear()
            stores.clear()
    if (stages or stores or images != meta["images"] or batches != meta["batches"]
            or sum(totals.values()) != meta["marker_1_to_6_cycles"] or meta["labels_matching_oracle"] != images):
        raise ValueError(f"{run}: inconsistent run totals")
    return {**meta, "stage_cycles": totals, "accepted_activation_stores": writes}


def firmware(out, variant, opt):
    out.mkdir()
    integrated = variant in ("baseline", "byte-rows")
    source = APP / "mlp.c" if integrated else ROOT / "reference/ocr-baseline/mlp.c"
    text = source.read_text()
    if variant.startswith("packed"):
        before, start, rest = text.partition("    mark(3);\n")
        original, end, after = rest.partition("    mark(4);\n")
        if not start or not end or "hidden[i]" not in original or "mark(" in original:
            raise ValueError("activation loop no longer matches the experiment boundary")
        text = before + start + (HERE/"packed.inc").read_text() + end + after
    if variant.endswith("-noinline"):
        declaration = "static void preprocess(unsigned rows)"
        if text.count(declaration) != 1:
            raise ValueError("unexpected preprocess declaration")
        text = text.replace(declaration, "__attribute__((noinline)) " + declaration)
    if not integrated:
        source = out / "mlp.c"
        source.write_text(text)
    policy = "rowwise" if variant == "byte-rows" else "reference"
    cmd = list(map(str, firmware_command(opt, source, activation=policy)))
    with (out/"link.log").open("w") as log:
        subprocess.run(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True)
    subprocess.run(["llvm-objcopy", "-O", "binary", "firmware.elf", "firmware.bin"], cwd=out, check=True)
    symbols = subprocess.check_output(["llvm-nm", "-n", out/"firmware.elf"], text=True)
    bss = int(re.search(r"^([0-9a-f]+) \w __bss_end$", symbols, re.M)[1], 16)
    if bss > 0xb00:
        raise ValueError(f"{variant}: stack reserve lost")
    return {"link": cmd, "source_sha256": sha(source), "elf_sha256": sha(out/"firmware.elf"),
            "firmware_bytes": (out/"firmware.bin").stat().st_size, "bss_end": bss}


def checkpoint(out, report):
    temp = out / "comparison.tmp"
    temp.write_text(json.dumps(report, indent=2) + "\n")
    temp.replace(out / "comparison.json")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sim", required=True, type=Path, help="Vtb_compact_mlp built by the Compact block runner")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--batches", type=int, nargs="+", default=[32, 8])
    p.add_argument("--opt", choices=("-Os", "-Oz"), default="-Os", help="apply the same flag to every variant")
    p.add_argument("--variants", nargs="+", choices=("baseline", "packed", "baseline-noinline", "packed-noinline", "byte-rows"),
                   default=["baseline", "packed"], help="choose the matched controls to build and run")
    args = p.parse_args()
    if len(set(args.batches)) != len(args.batches) or any(not 1 <= n <= 32 for n in args.batches):
        p.error("choose distinct batch sizes in 1..32")
    exe = args.sim.resolve(strict=True)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = {"simulator_sha256": sha(exe), "opt": args.opt,
              "compiler": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
              "model_sha256": sha(APP/"model.json"), "dataset_sha256": sha(APP/"data/uci.zip"), "variants": {}}
    for variant in args.variants:
        fw = out / variant
        try:
            build = firmware(fw, variant, args.opt)
        except subprocess.CalledProcessError:
            if "insufficient user stack" not in (fw/"link.log").read_text():
                raise
            address = re.search(r"^\s*([0-9a-f]+)\s+[^\n]+ __bss_end = \.$",
                                (fw/"firmware.map").read_text(), re.M)
            if not address or int(address[1], 16) <= 0xb00:
                raise
            report["variants"][variant] = {"status": "infeasible_stack", "bss_end": int(address[1], 16),
                                           "maximum_bss_end": 0xb00}
            checkpoint(out, report)
            print(variant, "infeasible: BSS ends at", address[1], flush=True)
            continue
        build["batches"] = {}
        report["variants"][variant] = build
        for n in args.batches:
            run = fw / f"m{n}"
            run.mkdir()
            run_ocr(exe, run, firmware=fw/"firmware.bin", max_batch=n)
            result = measurements(run, variant.startswith("packed"))
            build["batches"][str(n)] = result
            checkpoint(out, report)
            print(variant, n, result["stage_cycles"], result["marker_1_to_6_cycles"], flush=True)


if __name__ == "__main__":
    main()
