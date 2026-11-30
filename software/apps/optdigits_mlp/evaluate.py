"""Retrain from the UCI archive and score FP32 and deployed INT8 on the host."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

from train import model_bytes, train_with_fp32

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP.parents[2] / "front-end/dv"))
from env.scoreboard import golden
from sequences.optdigits import read_test


def fp32_labels(features, params):
    w1, b1, w2, b2 = params
    x = features.astype(np.float32) / np.float32(16)
    hidden = np.maximum(x @ w1 + b1, np.float32(0))
    logits = hidden @ w2 + b2
    if any(a.dtype != np.float32 for a in (*params, x, hidden, logits)):
        raise TypeError("Expected FP32 parameters, inputs, activations and logits")
    return logits.argmax(axis=1)


def int8_labels(features, model):
    w1, b1, w2, b2 = (np.asarray(model[k], dtype=np.int32) for k in ("w1", "b1", "w2", "b2"))
    shift = model["shift"]
    relu = np.maximum(features @ w1 + b1, 0)
    hidden = np.minimum(127, (relu + (1 << (shift - 1))) >> shift)
    return (hidden @ w2 + b2).argmax(axis=1)


def write_samples(destination, samples):
    np.savetxt(destination, samples, fmt="%d", delimiter="\t", comments="",
               header="index0\ttes_line1\ttruth\tfp32\tint8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=APP / "data/uci.zip")
    parser.add_argument("--model", type=Path, default=APP / "model.json")
    parser.add_argument("--errors", type=Path, help="write every test row missed by either model to TSV")
    args = parser.parse_args()

    saved_bytes = args.model.read_bytes()
    saved = json.loads(saved_bytes)
    if np.__version__ != saved["numpy"]:
        raise ValueError(f"Model requires NumPy {saved['numpy']}, running {np.__version__}")
    params, rebuilt = train_with_fp32(args.archive)
    if model_bytes(rebuilt) != saved_bytes:
        changed = [k for k in sorted(saved.keys() | rebuilt.keys()) if saved.get(k) != rebuilt.get(k)]
        raise ValueError(f"Retrained model differs in {', '.join(changed) or 'JSON encoding'}")

    bitmaps, rows = read_test(args.archive)
    table = np.asarray(rows, dtype=np.int32)
    features, truth = table[:, :-1], table[:, -1]
    bits = np.unpackbits(np.frombuffer(b"".join(bitmaps), dtype=np.uint8))
    cells = bits.reshape(len(rows), 8, 4, 8, 4)
    np.testing.assert_array_equal(cells.sum(axis=(2, 4)).reshape(-1, 64), features)
    fp32 = fp32_labels(features, params)
    int8 = int8_labels(features, saved)
    np.testing.assert_array_equal(int8, [golden(row[:-1], saved)[1] for row in rows])

    print(f"Python={sys.version.split()[0]} NumPy={np.__version__} seed={saved['seed']} "
          f"train_rows={saved['train_rows']} shift={saved['shift']}")
    print(f"model.json byte match sha256={sha256(saved_bytes).hexdigest()}")
    print(f"uci.zip sha256={sha256(args.archive.read_bytes()).hexdigest()}")
    with ZipFile(args.archive) as archive:
        for member in ("optdigits.tra", "optdigits.tes", "optdigits-orig.windep.Z"):
            print(f"{member} sha256={sha256(archive.read(member)).hexdigest()}")
    fp_bytes = b"".join(a.astype("<f4", copy=False).tobytes(order="C") for a in params)
    print(f"FP32 W1,b1,W2,b2 sha256={sha256(fp_bytes).hexdigest()}")
    for name, pred in (("FP32", fp32), ("INT8", int8)):
        hits = np.count_nonzero(pred == truth)
        label_sha = sha256(pred.astype(np.uint8).tobytes()).hexdigest()
        print(f"{name} correct={hits}/{len(rows)} wrong={len(rows) - hits} labels_sha256={label_sha}")

    disagree = fp32 != int8
    errors = (fp32 != truth) | (int8 != truth)
    both_wrong = (fp32 != truth) & (int8 != truth)
    print(f"both_correct={np.count_nonzero(~errors)} both_wrong={np.count_nonzero(both_wrong)} "
          f"disagree={np.count_nonzero(disagree)} either_wrong={np.count_nonzero(errors)}")
    index = np.arange(len(rows))
    samples = np.column_stack((index, index + 1, truth, fp32, int8))
    write_samples(sys.stdout, samples[disagree])
    if args.errors is not None:
        write_samples(args.errors, samples[errors])


if __name__ == "__main__":
    main()
