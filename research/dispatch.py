"""Compare accelerator and prepacked CPU Dot4 using one Compact binary, ELF and boot layout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"front-end/dv/tests"))
from compact_ocr import run_ocr
sys.path.insert(0, str(ROOT/"research/activation"))
from run import measurements


def path_counts(run, mode, batches):
    rows = []
    for line in (run/"sim.log").read_text().splitlines():
        if line.startswith("COMPACT_PATH "):
            m = re.fullmatch(r"COMPACT_PATH mode=(\d+) starts=(\d+) dones=(\d+) dma=(\d+)", line)
            rows.append(tuple(map(int, m.groups())))
    jobs = 0 if mode else 2
    if len(rows) != batches or any(r[:3] != (mode, jobs, jobs) or (r[3] > 0) != (mode == 0) for r in rows):
        raise ValueError(f"{run}: mode, accelerator completions or DMA do not match")
    return sum(row[3] for row in rows)


def checked_result(run, mode):
    result = measurements(run, packed=False)
    result["accepted_dma_accesses"] = path_counts(run, mode, result["batches"])
    if result["execution_mode"] != mode or "tensor mismatch marker=3" not in (run/"negative.log").read_text():
        raise ValueError(f"{run}: execution mode or negative control mismatch")
    return result


def verify_matched_inputs(report, fw):
    from sequences.optdigits import bytes_i8, ram_image, read_test
    app = ROOT / "software/apps/optdigits_mlp"
    model = json.loads((app/"model.json").read_text())
    raw, truth = read_test(app/"data/uci.zip")
    weights = [bytes_i8(model[key]) for key in ("w1","w2")]
    transposed = [bytes_i8(zip(*model[key])) for key in ("w1","w2")]
    for n, pair in report["batches"].items():
        batch = int(n)
        inputs = [(0, 1, True)]
        inputs.extend((i, min(batch,len(raw)-i), False) for i in range(0,len(raw),batch))
        digest = hashlib.sha256()
        for i, rows, fault in inputs:
            images = [ram_image(fw, weights, transposed, model, raw, truth, i, rows, mode, fault,
                                preload_transposed=True) for mode in (0,1)]
            if images[0][0xf8c:0xf90] != bytes(4) or images[1][0xf8c:0xf90] != (1).to_bytes(4,"little"):
                raise ValueError("incorrect boot mode")
            images[1][0xf8c:0xf90] = bytes(4)
            if images[0] != images[1]:
                raise ValueError("boot RAM differs outside mode")
            digest.update(images[0])
        if any(row["normalized_boot_set_sha256"] != digest.hexdigest() for row in pair.values()):
            raise ValueError(f"M={n}: saved boot set differs from replay")


def review(directory):
    report = json.loads((directory/"result.json").read_text())
    with tempfile.TemporaryDirectory() as temp, tarfile.open(directory/"runs.tar.gz","r:gz") as archive:
        work = Path(temp)
        archive.extractall(work, filter="data")
        fw = (work/"firmware.bin").read_bytes()
        if hashlib.sha256(fw).hexdigest() != report["firmware_bin_sha256"]:
            raise ValueError("firmware hash mismatch")
        verify_matched_inputs(report, fw)
        for n, pair in report["batches"].items():
            for name, mode in (("compact",0),("dot4",1)):
                if checked_result(work/f"m{n}-{name}", mode) != pair[name]:
                    raise ValueError(f"M={n}: raw log differs for {name}")
    print("All paired RAM images, mode witnesses and stage counters reproduced.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sim", type=Path)
    p.add_argument("--firmware", type=Path, help="reference or rowwise firmware with byte activation stores")
    p.add_argument("--out", type=Path)
    p.add_argument("--review", type=Path, help="verify a published result and raw archive without rebuilding")
    p.add_argument("--batches", type=int, nargs="+", default=[1, 2, 32])
    a = p.parse_args()
    if a.review:
        review(a.review)
        return
    if not (a.sim and a.firmware and a.out):
        p.error("a live run requires --sim, --firmware and --out")
    if len(set(a.batches)) != len(a.batches) or any(not 1<=n<=32 for n in a.batches):
        p.error("choose distinct batch sizes in 1..32")
    exe, fw = a.sim.resolve(strict=True), a.firmware.resolve(strict=True)
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = {"simulator_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
              "firmware_bin_sha256": hashlib.sha256(fw.read_bytes()).hexdigest(), "batches": {}}
    for n in a.batches:
        pair = {}
        for name, mode in (("compact", 0), ("dot4", 1)):
            run = out/f"m{n}-{name}"
            run.mkdir()
            run_ocr(exe, run, firmware=fw, max_batch=n, mode=mode, matching_layout=True)
            r = checked_result(run, mode)
            pair[name] = r
            print(n, name, r["marker_1_to_6_cycles"], r["accepted_dma_accesses"], flush=True)
        left, right = pair.values()
        for key in ("normalized_boot_set_sha256", "firmware_bin_sha256", "images", "batches",
                    "correct_classifications", "labels_matching_oracle"):
            if left[key] != right[key]:
                raise ValueError(f"M={n}: unmatched {key}")
        report["batches"][str(n)] = pair
        temp = out/"result.tmp"
        temp.write_text(json.dumps(report, indent=2) + "\n")
        temp.replace(out/"result.json")


if __name__ == "__main__":
    main()
