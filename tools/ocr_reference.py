"""Exact OCR gate shared by the full runner, archive writer and offline audit."""
import csv
import json
from pathlib import Path


REFERENCE = Path(__file__).resolve().parents[1] / "evidence/reference"
REFERENCE_BATCHES = (1, 2, 3, 32)
STAGES = ("preprocess", "fc1", "activation", "fc2", "label", "total_cycles")
COUNTERS = ("pre", "fc1", "act", "fc2", "post", "total")


def compare_summary(actual, m):
    """Require the complete reference summary and the six matching cycle CSV rows."""
    if m not in REFERENCE_BATCHES:
        raise ValueError(f"M={m}: no exact reference (available sizes: 1, 2, 3, 32)")
    reference_file = REFERENCE / f"m{m}.json"
    expect = json.loads(reference_file.read_text())
    if actual != expect or actual["status"] != "PASS" or actual["suite"] != "full" or actual["images"] != 1797:
        raise ValueError(f"M={m}: simulation summary differs, compare {reference_file}")
    with (REFERENCE / "ocr-cycles.csv").open() as source:
        rows = [row for row in csv.DictReader(source) if int(row["batch_max"]) == m]
    if len(rows) != 6 or {row["mode"] for row in rows} != set(actual["modes"]):
        raise ValueError(f"M={m}: incomplete execution matrix")
    checked = []
    for row in rows:
        mode = row["mode"]
        data = actual["modes"][mode]
        values = [int(row[k]) for k in STAGES]
        if (values != [data["cycles"][k] for k in COUNTERS] or int(row["hits"]) != data["hits"]
                or actual["ELF_sha256"] != row["ELF_sha256"]):
            raise ValueError(f"M={m} {mode}: CSV disagrees with simulator summary")
        checked.append((m, mode, data["hits"], values[-1]))
    return checked


def compare(runs, batches):
    """Preserve the exact-only two-argument comparison used by archive and audit."""
    checked = []
    for m in batches:
        summary = json.loads((runs / f"m{m}/summary.json").read_text())
        checked.extend(compare_summary(summary, m))
    return checked
