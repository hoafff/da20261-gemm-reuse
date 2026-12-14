"""Measure a layer-level dispatch decision on the same simulated Compact SoC."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from dispatch import ROOT, measurements, run_ocr, verify_matched_inputs
from run import APP, firmware_command
from compact_ocr import write_hex
from env.scoreboard import golden
from sequences.optdigits import bytes_i8, ram_image, read_test

BATCHES = (1, 2, 32)
POLICIES = ("prior", "ip", "mixed", "host")
# (rows, mode, corrupted layout, should that layout be read by FC2?)
CONTROLS = ((1, 4, "transposed", True), (1, 0, "transposed", False),
            (2, 4, "transposed", False), (1, 4, "rowmajor", False), (2, 4, "rowmajor", True))


def control_name(rows, mode, layout):
    return f"rows{rows}-mode{mode}-{layout}"


def build_pair(out):
    out.mkdir(parents=True, exist_ok=False)
    for name in ("prior", "candidate"):
        product = out/name
        product.mkdir()
        source = APP/"mlp.c"
        if name == "candidate":
            source = product/"mlp.c"
            with (ROOT/"research/singleton-fc2.patch").open() as diff:
                subprocess.run(["patch", "--batch", "--fuzz=0", "--output", source, APP/"mlp.c"],
                               stdin=diff, cwd=product, check=True)
        cmd = list(map(str, firmware_command("-Os", source, activation="rowwise")))
        subprocess.run(cmd, cwd=product, check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "firmware.elf", "firmware.bin"], cwd=product, check=True)
        print(name, hashlib.sha256((product/"firmware.bin").read_bytes()).hexdigest(), flush=True)


def check_control(log, rows, mode, fail):
    if fail:
        if "tensor mismatch marker=5" not in log or "COMPACT_OCR_BATCH" in log:
            raise ValueError("expected corruption of FC2 alone")
    else:
        jobs = 1 if rows == 1 and mode == 4 else 2
        if f"COMPACT_PATH mode={mode} starts={jobs} dones={jobs} " not in log or f"COMPACT_OCR_BATCH rows={rows} " not in log:
            raise ValueError("control using the intact weight layout failed")


def layout_controls(sim, fw, where):
    where.mkdir()
    app = ROOT / "software/apps/optdigits_mlp"
    model = json.loads((app/"model.json").read_text())
    raw, truth = read_test(app/"data/uci.zip")
    weights = [bytes_i8(model[key]) for key in ("w1", "w2")]
    transposed = [bytes_i8(zip(*model[key])) for key in ("w1", "w2")]
    refs = [golden(sample[:64], model)[0] for sample in truth[:2]]
    k = next(i for i, x in enumerate(refs[0][2]) if x)
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        for rows, mode, layout, fail in CONTROLS:
            image = ram_image(fw, weights, transposed, model, raw, truth, 0, rows, mode, False,
                              preload_transposed=True)
            image[0x3280:0x3a80] = bytes([0xa5])*2048  # No usable transposed W1.
            image[0x3a80 + k if layout == "transposed" else 0x3000 + 10*k] ^= 1
            write_hex(work/"ram.hex", image)
            write_hex(work/"gold.hex", b"".join(r[i] for i in range(5) for r in refs[:rows]))
            proc = subprocess.run([sim, "+IMAGE=ram.hex", "+GOLD=gold.hex"], cwd=work,
                                  capture_output=True, text=True, timeout=120)
            log = proc.stdout + proc.stderr
            (where/(control_name(rows, mode, layout) + ".log")).write_text(log)
            if bool(proc.returncode) != fail:
                raise ValueError("unexpected simulation exit in FC2 control")
            check_control(log, rows, mode, fail)


def log_tuples(pattern, log):
    return [tuple(map(int, row)) for row in re.findall("^" + pattern + "$", log, re.M)]


def read_case(path, n, policy):
    row = measurements(path, packed=False)
    log = (path/"sim.log").read_text()
    batches = log_tuples(r"COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)", log)
    paths = log_tuples(r"COMPACT_PATH mode=(\d+) starts=(\d+) dones=(\d+) dma=(\d+)", log)
    boots = log_tuples(r"COMPACT_BOOT marker1=(\d+) exit=(\d+)", log)
    layers = log_tuples(r"COMPACT_FC layer=(\d+) starts=(\d+) dones=(\d+) dma=(\d+)", log)
    sizes = [min(n, 1797-i) for i in range(0, 1797, n)]
    if (row["max_batch"] != n or row["tensors_per_batch"] != 5 or row["correct_classifications"] != 1733
            or [b[0] for b in batches] != sizes or len(layers) != 2*len(sizes)
            or "tensor mismatch marker=3" not in (path/"negative.log").read_text()):
        raise ValueError(f"{path}: incomplete inputs or oracle controls")
    cpu_jobs = 0
    for i, ((size, window), (mode, starts, dones, dma), (mark, end)) in enumerate(zip(batches, paths, boots, strict=True)):
        expected_mode = 4 if policy == "mixed" or (policy == "host" and size == 1) else 0
        cpu_fc2 = expected_mode == 4 and size == 1
        fc1, fc2 = layers[2*i:2*i+2]
        if (mode != expected_mode or not 0 < mark < end - window or fc1[:3] != (1, 1, 1) or fc1[3] <= 0
                or fc2[:3] != (2, int(not cpu_fc2), int(not cpu_fc2)) or (fc2[3] == 0) != cpu_fc2
                or (starts, dones, dma) != (2-int(cpu_fc2), 2-int(cpu_fc2), fc1[3]+fc2[3])):
            raise ValueError(f"{path}: unexpected layer execution at batch {i}")
        cpu_jobs += cpu_fc2
    return {**row, "fc2_cpu_batches": cpu_jobs, "reset_to_exit_cycles": sum(end for _, end in boots)}


def summarize(where):
    by_batch = {str(n): {p: read_case(where/f"m{n}-{p}", n, p) for p in POLICIES} for n in BATCHES}
    for product, names in (("prior", ("prior",)), ("candidate", ("ip", "mixed", "host"))):
        fw = (where/(product + ".bin")).read_bytes()
        digest = hashlib.sha256(fw).hexdigest()
        if any(rows[p]["firmware_bin_sha256"] != digest for rows in by_batch.values() for p in names):
            raise ValueError("boot firmware identity mismatch")
        verify_matched_inputs({"batches": {n: {p: rows[p] for p in names} for n, rows in by_batch.items()}}, fw)
    for rows, mode, layout, fail in CONTROLS:
        name = control_name(rows, mode, layout)
        check_control((where/"controls"/(name + ".log")).read_text(), rows, mode, fail)
    return by_batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, help="build both rowwise firmware variants into a new directory")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--sim", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.build:
        build_pair(args.build.resolve())
        return
    if args.review:
        archive = args.review/"boots.tar.gz"
        build = json.loads((args.review/"build.json").read_text())
        if hashlib.sha256(archive.read_bytes()).hexdigest() != build["archive_sha256"]:
            raise ValueError("archived boot captures differ from the recorded build")
        with tempfile.TemporaryDirectory() as td, tarfile.open(archive) as tar:
            tar.extractall(td, filter="data")
            if summarize(Path(td)) != json.loads((args.review/"result.json").read_text()):
                raise ValueError("archived results differ from captures")
        print("12 full-dataset runs, per-layer traffic, matched inputs and 5 layout controls verified.")
        return
    if not all((args.sim, args.baseline, args.candidate, args.out)):
        parser.error("a live run requires --sim, --baseline, --candidate and --out")
    sim, out = args.sim.resolve(strict=True), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name, source in (("prior", args.baseline), ("candidate", args.candidate)):
        shutil.copyfile(source, out/(name + ".bin"))
    layout_controls(sim, (out/"candidate.bin").read_bytes(), out/"controls")
    for n in BATCHES:
        for policy in POLICIES:
            case = out/f"m{n}-{policy}"
            case.mkdir()
            fw = out/("prior.bin" if policy == "prior" else "candidate.bin")
            print(case.name, run_ocr(sim, case, firmware=fw, max_batch=n, matching_layout=True,
                                     mode=4 if policy == "mixed" else 0, host_singleton=policy == "host"), flush=True)
    (out/"result.json").write_text(json.dumps(summarize(out), indent=2) + "\n")


if __name__ == "__main__":
    main()
