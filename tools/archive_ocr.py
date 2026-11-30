"""Archive raw OCR evidence and verify the complete package before publishing the directory."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from audit_evidence import BATCHES, MODES, PROFILES, ROOT, audit, require
from check_sources import sha
from ocr_reference import compare, COUNTERS, STAGES


def write_row(stream, row):
    stream.write(json.dumps(row, separators=(",", ":")) + "\n")


def archive_build(source, out):
    build = json.loads((source / "build.json").read_text())
    for profile in PROFILES:
        name = "sim-" + profile
        require(sha(source / name) == build["products"][name], f"build product hash: {name}")
    for name in ("build.json", "symbols.txt", "firmware.elf", "firmware.bin"):
        shutil.copyfile(source / name, out / name)
    shutil.copyfile(ROOT / "UPSTREAM.lock", out / "UPSTREAM.lock")
    return build["products"]["firmware.elf"]


def archive_batch(source, target):
    target.mkdir()
    shutil.copyfile(source / "summary.json", target / "summary.json")
    negative = source / "negative-retain"
    shutil.copyfile(negative / "stages.bin.gz", target / "negative-stages.bin.gz")
    records = json.loads((source / "runs.json").read_text())
    with (gzip.open(target / "runs.jsonl.gz", "wt", encoding="utf-8", compresslevel=6) as runs,
          gzip.open(target / "logs.jsonl.gz", "wt", encoding="utf-8", compresslevel=6) as logs,
          gzip.open(target / "stages.bin.gz", "wb", compresslevel=6) as stages):
        for row in records:
            tag, mode = row["case"], row["mode"]
            require((tag == "singleton" or re.fullmatch(r"batch[0-9]{4}", tag)) and mode in MODES,
                    f"{source.name}: unexpected case {tag}-{mode}")
            key = f"{tag}-{mode}"
            case = source / key
            # Validate each observed digest against its own dump before keeping a single
            # stage stream for the six modes. The singleton is outside the measured stream.
            digest = hashlib.sha256()
            with gzip.open(case / "stages.bin.gz", "rb") as capture:
                for chunk in iter(lambda: capture.read(65536), b""):
                    digest.update(chunk)
                    if mode == "retain" and tag != "singleton":
                        stages.write(chunk)
            require(digest.hexdigest() == row["observed_sha256"], f"{source.name} {key}: capture hash")
            write_row(runs, row)
            write_row(logs, [key, (case / "simulation.log").read_text()])
        write_row(logs, ["negative-retain", (negative / "simulation.log").read_text()])


def collect(runs, out):
    compare(runs, BATCHES)
    elf = archive_build(runs / "ocr-build", out)
    with (out / "cycles.csv").open("w", newline="") as sink:
        writer = csv.writer(sink)
        writer.writerow(("batch_max", "batches", "last_batch", "images", "mode", "hits", *STAGES,
                         "cycles_per_image", "warm_Dot4_over_mode", "ELF_sha256"))
        for m in BATCHES:
            target = out / f"m{m}"
            archive_batch(runs / f"m{m}", target)
            summary = json.loads((target / "summary.json").read_text())
            data = summary["modes"]
            for mode in MODES:
                d = data[mode]
                n = d["cycles"]["total"]
                writer.writerow((m, len(summary["batch_sizes"]), summary["batch_sizes"][-1], summary["images"],
                                 mode, d["hits"], *(d["cycles"][k] for k in COUNTERS),
                                 f"{n/summary['images']:.6f}", f"{data['cpu_dot4']['cycles']['total']/n:.6f}", elf))
    audit(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    dest = args.out.resolve()
    if dest.exists():
        parser.error("select a new archive directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staging = Path(tmp) / "ocr"
        staging.mkdir()
        collect(args.runs, staging)
        staging.rename(dest)
