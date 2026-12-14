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


def run_ocr(exe, out, *, firmware=None, max_batch=32, mode=0, matching_layout=False, host_singleton=False):
    if not 1 <= max_batch <= 32:
        raise ValueError("batch size must be in 1..32")
    if mode not in (0, 1, 4):
        raise ValueError("supported Compact modes are IP, warm CPU Dot4 and singleton-FC2 dispatch")
    if host_singleton and mode!=0:
        raise ValueError("host-directed singleton FC2 uses accelerator mode for larger batches")
    app = ROOT / "software/apps/optdigits_mlp"
    archive = ROOT / "evidence/standalone/ocr"
    fw = (firmware or archive / "firmware.bin").read_bytes()
    if not 0 < len(fw) <= 4096:
        raise ValueError("firmware must fit the 4 KiB boot region")
    firmware_hash = hashlib.sha256(fw).hexdigest()
    if firmware is None and firmware_hash != json.loads((archive / "build.json").read_text())["products"]["firmware.bin"]:
        raise ValueError("Optdigits firmware differs from the archived build")
    model = json.loads((app / "model.json").read_text())
    raw, truth = read_test(app / "data/uci.zip")
    refs = [golden(row[:64], model) for row in truth]
    weights = [bytes_i8(model[n]) for n in ("w1","w2")]
    need_prepacked = mode in (1,4) or matching_layout or host_singleton
    transposed = [bytes_i8(zip(*model[n])) for n in ("w1","w2")] if need_prepacked else []
    input_hash = hashlib.sha256()
    cycles = correct = batches = 0
    with tempfile.TemporaryDirectory(dir=out) as temp, (out/"sim.log").open("w") as log:
        work = Path(temp)
        cases = [(0, 1, True)]
        cases.extend((start, min(max_batch, len(raw)-start), False) for start in range(0, len(raw), max_batch))
        for start, n, negative in cases:
            group = refs[start:start+n]
            boot_mode = 4 if host_singleton and n==1 else mode
            image = ram_image(fw, weights, transposed, model, raw, truth, start, n, boot_mode, negative,
                              preload_transposed=matching_layout)
            if matching_layout:
                # Hash the exact boot bytes, normalizing only the execution-mode mailbox word.
                input_hash.update(image[:0xf8c])
                input_hash.update(bytes(4))
                input_hash.update(image[0xf90:])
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
    result = {"images": len(raw), "batches": batches, "max_batch": max_batch, "tensors_per_batch": 5,
              "labels_matching_oracle": len(raw), "correct_classifications": correct,
              "marker_1_to_6_cycles": cycles, "firmware_bin_sha256": firmware_hash,
              "mutated_weight_detected_at": "FC1"}
    if matching_layout:
        result.update({"execution_mode": "host_singleton" if host_singleton else mode,
                       "normalized_boot_set_sha256": input_hash.hexdigest()})
    (out/"result.json").write_text(json.dumps(result, indent=2) + "\n")
    return f"COMPACT_OCR_PASS images={len(raw)} batches={batches} correct={correct} cycles={cycles}"
