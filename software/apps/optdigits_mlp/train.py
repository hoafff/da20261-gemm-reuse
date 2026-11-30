"""Train only on UCI optdigits.tra. Fixed architecture, seed and epoch count."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np


def train_with_fp32(archive):
    """Return the fitted (W1, b1, W2, b2) arrays and their deployment model."""
    if hashlib.sha256(archive.read_bytes()).hexdigest() != "0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0":
        raise ValueError("UCI archive SHA-256 differs from the training dataset")
    with ZipFile(archive) as z:
        source = z.read("optdigits.tra")
    rows = np.loadtxt(io.BytesIO(source), dtype=np.int32, delimiter=",")
    assert rows.shape == (3823, 65)
    raw = rows[:, :64]
    x = raw.astype(np.float32) / 16
    target = rows[:, 64]
    rng = np.random.default_rng(20261)
    w1 = (rng.standard_normal((64, 32)) * (2/64)**0.5).astype(np.float32)
    w2 = (rng.standard_normal((32, 10)) * (2/32)**0.5).astype(np.float32)
    b1, b2 = np.zeros(32, np.float32), np.zeros(10, np.float32)
    params = [w1, b1, w2, b2]
    mom = [np.zeros_like(v) for v in params]
    var = [np.zeros_like(v) for v in params]
    step = 0
    for _ in range(100):
        indices = rng.permutation(len(x))
        for start in range(0,len(indices),64):
            ix = indices[start:start+64]
            batch = x[ix]
            hidden = np.maximum(batch @ w1 + b1, 0)
            logits = hidden @ w2 + b2
            prob = np.exp(logits - logits.max(1, keepdims=True))
            prob /= prob.sum(1, keepdims=True)
            prob[np.arange(len(ix)),target[ix]] -= 1
            prob /= len(ix)
            dh = (prob @ w2.T) * (hidden > 0)
            gradients = [batch.T @ dh, dh.sum(0), hidden.T @ prob, prob.sum(0)]
            step += 1
            for i,(param,g) in enumerate(zip(params,gradients)):
                mom[i] *= 0.9
                mom[i] += 0.1 * g
                var[i] *= 0.999
                var[i] += 0.001 * g*g
                param -= 0.002 * (mom[i]/(1-0.9**step)) / (np.sqrt(var[i]/(1-0.999**step))+1e-8)
    scale1 = 127/float(np.abs(w1).max())
    scale2 = 127/float(np.abs(w2).max())
    iw1 = np.rint(w1*scale1).astype(np.int32)
    ib1 = np.rint(b1*16*scale1).astype(np.int32)
    act_max = int(np.maximum(raw @ iw1 + ib1, 0).max())
    shift = max(1,int(np.ceil(np.log2(act_max/127))))
    iw2 = np.rint(w2*scale2).astype(np.int32)
    ib2 = np.rint(b2*(16*scale1/(2**shift))*scale2).astype(np.int32)
    model = {"architecture":[64,32,10], "train_source":"optdigits.tra",
            "train_sha256":hashlib.sha256(source).hexdigest(), "train_rows":len(x),
            "seed":20261, "epochs":100, "batch":64, "optimizer":"Adam",
            "learning_rate":0.002, "numpy":np.__version__, "shift":shift,
            "train_hidden_peak_before_shift":act_max, "w1":iw1.tolist(),
            "b1":ib1.tolist(), "w2":iw2.tolist(), "b2":ib2.tolist()}
    return (w1, b1, w2, b2), model


def train(archive):
    _, model = train_with_fp32(archive)
    return model


def model_bytes(model):
    return (json.dumps(model, separators=(",", ":")) + "\n").encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    args=parser.parse_args()
    model=train(args.archive)
    args.out.write_bytes(model_bytes(model))
    print("train",model["train_rows"],"hidden shift", model["shift"])
