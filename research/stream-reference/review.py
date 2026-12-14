"""Cross-check two SoC reference runs at one revision against per-batch OCR observations."""

import argparse
import csv
import hashlib
import json
import tarfile
from pathlib import Path

DESIGNS = ("stream0", "a1", "packed")
FIRMWARE = ("poll", "b2", "b1")
FIELDS = (
    "images",
    "correct",
    "cycles",
    "jobs",
    "a_rd",
    "b_rd",
    "c_wr",
    "conflicts",
    "dma_waits",
)


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review(first, second):
    a, b = [load(path / "manifest.json") for path in (first, second)]
    fields = ("commit", "git_status", "tools", "source_sha256", "dependency_sha256")
    if (
        any(a[k] != b[k] for k in fields)
        or a["git_status"]
        or a["commit"] != "4408242ccb5097183a72b85ab71d47549d88b1df"
    ):
        raise ValueError("source or tool revisions do not match the historical run")
    for name in ("workload-hashes.json", "soc.json", "tile-sweep.csv"):
        if (first / name).read_bytes() != (second / name).read_bytes():
            raise ValueError(f"rebuild differs for {name}")
    summaries = load(second / "soc.json")
    model_outputs = {}
    projections = {}
    for design in DESIGNS:
        for name in ("source-hashes.json", "soc.json", "ocr-batches.csv"):
            if digest(first / design / name) != digest(second / design / name):
                raise ValueError(f"{design} differs in {name}")
        if summaries[design] != load(second / design / "soc.json"):
            raise ValueError("per-design and aggregate counters differ")
        with (second / design / "ocr-batches.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        seen = set()
        for fw in FIRMWARE:
            subset = [r for r in rows if r["firmware"] == fw]
            if [int(r["first_image"]) for r in subset] != list(range(0, 1797, 32)):
                raise ValueError("batch sequence changed")
            for r in subset:
                start = int(r["first_image"])
                if int(r["images"]) != min(32, 1797 - start):
                    raise ValueError("partial final batch differs")
                seen.add((fw, start))
                key = r["five_stages_sha256"]
                if len(key) != 64 or model_outputs.setdefault(start, key) != key:
                    raise ValueError("five intermediate tensors differ")
            totals = {name: sum(int(r[name]) for r in subset) for name in FIELDS}
            if any(summaries[design]["ocr"][fw][k] != v for k, v in totals.items()):
                raise ValueError(f"{fw} batch sums differ")
        if len(rows) != len(seen) or len(rows) != len(FIRMWARE) * 57:
            raise ValueError("unexpected batch observations")
        for task in ("projection", "pipeline"):
            for key, obs in summaries[design][task].items():
                pair = obs["input_sha256"], obs["output_sha256"]
                if projections.setdefault((task, key), pair) != pair:
                    raise ValueError(f"different tensor for {task}/{key}")
        if set(projections) != {
            (task, k)
            for task in ("projection", "pipeline")
            for k in summaries[design][task]
        }:
            raise ValueError("different projection set")
    fw_hashes = {}
    for fw in (*FIRMWARE, "pipeline", "projection"):
        old, new = [run / "firmware" / fw for run in (first, second)]
        old_log, new_log = [load(folder / "build.json") for folder in (old, new)]
        if (
            digest(old / "firmware.bin") != digest(new / "firmware.bin")
            or any(old_log[key] != new_log[key] for key in ("bin_sha256", "elf_sha256"))
            or digest(new / "firmware.bin") != new_log["bin_sha256"]
        ):
            raise ValueError(f"{fw} firmware differs")
        fw_hashes[fw] = new_log["bin_sha256"]
    return {
        "commit": b["commit"],
        "tools": b["tools"],
        "firmware_sha256": fw_hashes,
        "identical_batches_per_design": 171,
        "identical_soc_sha256": digest(second / "soc.json"),
        "projection_cases": len(summaries["packed"]["projection"]),
        "pipeline_cases": len(summaries["packed"]["pipeline"]),
        "ocr": {design: summaries[design]["ocr"] for design in DESIGNS},
        "projection_examples": {
            name: {d: summaries[d]["projection"][name] for d in DESIGNS}
            for name in ("6x32x80/tile0", "7x24x72/tile0", "6x8x80/tile0")
        },
    }


def collect(first, second, evidence):
    result = review(first, second)
    evidence.mkdir(parents=True, exist_ok=False)
    (evidence / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    files = ["manifest.json", "workload-hashes.json", "soc.json", "tile-sweep.csv"]
    for name in DESIGNS:
        files.extend(
            f"{name}/{item}"
            for item in (
                "source-hashes.json",
                "soc.json",
                "ocr-batches.csv",
                "tb_measure_soc-build.log",
            )
        )
    for fw in (*FIRMWARE, "pipeline", "projection"):
        files.extend(f"firmware/{fw}/{item}" for item in ("build.json", "firmware.bin"))
    with tarfile.open(evidence / "rebuilds.tar.gz", "w:gz") as archive:
        for run, label in ((first, "historical"), (second, "rebuild")):
            for item in files:
                archive.add(run / item, arcname=f"{label}/{item}")
    print(
        "Matched all 513 batch records, 38 projection and pipeline cases per design, and five firmware images."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("historical", "rebuild", "evidence"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    collect(args.historical, args.rebuild, args.evidence)
