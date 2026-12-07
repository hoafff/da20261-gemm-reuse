"""Replay the archived Optdigits firmware against all five tensors in physical banks."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

DV = Path(__file__).resolve().parents[1]
ROOT = DV.parents[1]
sys.path.insert(0, str(DV))
from env.scoreboard import golden
from sequences.optdigits import bytes_i8, ram_image, read_test


def write_hex(path, data):
    path.write_text("".join(f"{word:08x}\n" for word, in struct.iter_unpack("<I", data)))


def run_ocr(exe, out):
    app = ROOT / "software/apps/optdigits_mlp"
    archive = ROOT / "evidence/standalone/ocr"
    fw = (archive / "firmware.bin").read_bytes()
    expected_hash = json.loads((archive / "build.json").read_text())["products"]["firmware.bin"]
    if hashlib.sha256(fw).hexdigest() != expected_hash:
        raise ValueError("Optdigits firmware differs from the archived build")
    model = json.loads((app / "model.json").read_text())
    raw, truth = read_test(app / "data/uci.zip")
    refs = [golden(row[:64], model) for row in truth]
    weights = [bytes_i8(model[n]) for n in ("w1","w2")]
    cycles = correct = batches = 0
    with tempfile.TemporaryDirectory(dir=out) as temp, (out/"sim.log").open("w") as log:
        work = Path(temp)
        cases = [(0, 1, True)]
        cases.extend((start, min(32, len(raw)-start), False) for start in range(0, len(raw), 32))
        for start, n, negative in cases:
            group = refs[start:start+n]
            image = ram_image(fw, weights, [], model, raw, truth, start, n, 0, negative)
            write_hex(work/"ram.hex", image)
            write_hex(work/"gold.hex", b"".join(tensors[i] for i in range(5) for tensors, _ in group))
            sim = subprocess.run([exe, "+IMAGE=ram.hex", "+GOLD=gold.hex"], cwd=work,
                                 capture_output=True, text=True, timeout=120)
            if negative:
                (out/"negative.log").write_text(sim.stdout + sim.stderr)
                if not sim.returncode or "tensor mismatch marker=3" not in sim.stdout + sim.stderr:
                    raise ValueError("FC1 weight mutation escaped the tensor scoreboard")
                continue
            log.write(sim.stdout + sim.stderr)
            marker = re.search(r"^COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)$", sim.stdout, re.M)
            if sim.returncode or not marker or int(marker[1]) != n:
                raise ValueError(f"Compact OCR batch starting at {start} failed; see {log.name}")
            cycles += int(marker[2])
            correct += sum(label == truth[start+i][-1] for i, (_, label) in enumerate(group))
            batches += 1
    result = {"images": len(raw), "batches": batches, "max_batch": 32, "tensors_per_batch": 5,
              "labels_matching_oracle": len(raw), "correct_classifications": correct,
              "marker_1_to_6_cycles": cycles, "firmware_bin_sha256": expected_hash,
              "mutated_weight_detected_at": "FC1"}
    (out/"result.json").write_text(json.dumps(result, indent=2) + "\n")
    return f"COMPACT_OCR_PASS images={len(raw)} batches={batches} correct={correct} cycles={cycles}"
