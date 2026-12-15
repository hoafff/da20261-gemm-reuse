#!/usr/bin/env python3
"""Replay or rerun a paired FC2 padding study. Python >=3.10. All writes stay in a fresh output tree."""
import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import operator
import re
import struct
import subprocess
import sys
import zipfile
import zlib
from collections import Counter
from functools import reduce
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb"
PHASE = "research/compact-phase-baseline"
MODEL = "9d7e0d98d7c0b78966ed1d29ba308fc9202bee2c62115b917b451a87248ca474"
ARCHIVE = "0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0"
STATES = ("IDLE CLEAR_C LOAD_A LOAD_B PLAN READ_WORDS ISSUE RETIRE PACK "
          "WAIT_LAST DONE_PULSE FAILED RESERVE").split()
A, B, C = 0x1000, 0x2000, 0x3000


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(file, digest):
    raw = file.read_bytes()
    check(sha(raw) == digest, str(file))
    return raw


def sources(repo):
    import json
    sd = repo / "front-end/standalone"
    manifest = (sd / "SHA256SUMS").read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(manifest)).encode() + b"\0" + manifest).hexdigest()
    check(blob == "4e333807f85bf6d9e743a9c22266663e06f55be1", "standalone version")
    for cwd, lines, count in ((sd, manifest.decode(), 35), (repo, (sd / "BASE.sha256").read_text(), 38)):
        check(len(lines.splitlines()) == count, "source count")
        for row in lines.splitlines():
            digest, path = row.split()
            checked(cwd / path, digest)
    spec = importlib.util.spec_from_file_location("boot_images", sd / "image.py")
    images = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(images)
    app = repo / "software/apps/optdigits_mlp"
    model = json.loads(checked(app / "model.json", MODEL))
    with zipfile.ZipFile(io.BytesIO(checked(app / "data/uci.zip", ARCHIVE))) as z:
        grid = [list(map(int, r.split(b","))) for r in z.read("optdigits.tes").splitlines()]
        raw = subprocess.check_output(["gzip", "-dc"], input=z.read("optdigits-orig.windep.Z"))
    lines = raw.decode("ascii").splitlines()
    start = next(i for i, s in enumerate(lines) if re.fullmatch("[01]{32}", s))
    body = [s.strip() for s in lines[start:] if s.strip()]
    check(len(grid) == 1797 and len(body) == 1797*33 and model["shift"] == 6, "input format")
    hidden = []
    for i in range(32):
        image = body[33*i:33*i+32]
        feat = [sum(row[x:x+4].count("1") for row in image[y:y+4])
                for y in range(0, 32, 4) for x in range(0, 32, 4)]
        check(feat + [int(body[33*i+32])] == grid[i], "bitmap/features disagree")
        scores = [bias + sum(a*w for a, w in zip(feat, col, strict=True))
                  for bias, col in zip(model["b1"], zip(*model["w1"]), strict=True)]
        hidden.append(bytes(min(127, max(0, (x+32)//64)) for x in scores))
    return images, model["w2"], hidden


def fixture(images, weights, hidden, group, m, n):
    fw = images.software(m, n, 32)[0]
    h = (bytes((29*i-1) % 256 for i in range(32)) if group == "signed"
         else b"".join(hidden[:m]))
    b = bytes(v % 256 for row in weights for v in row + [0]*(n-10))
    check(len(fw) <= 0xd00 and len(h) == m*32 and len(b) == n*32, "memory boundary")
    image = bytearray(16384)
    image[:len(fw)] = fw
    image[A:A+len(h)] = h
    image[B:B+len(b)] = b
    image[C:C+m*n*4] = b"\xcc"*(m*n*4)
    return bytes(image), len(fw)


def build(repo, out):
    runner = repo / PHASE / "run.py"
    checked(runner, "8815f980a8987bd8735f4323c453900061d581ad5930eca1c57ccd3e5fc2b0c5")
    checked(runner.with_name("phase.svh"), "b117c7a94a793dfb0bf31d9855c213cc8ac07298e3d5ff6b4034d871be078033")
    root = out / "baseline"
    subprocess.run([sys.executable, "-B", str(runner), str(repo), str(root)], check=True)
    checked(root / "tb_pins.sv", "994ec8d989d48f2ae2994e4937451dd4e8ef4ca18130e34aed54da12727ace70")
    (out / "tool.txt").write_bytes((root / "tool.txt").read_bytes())
    return root / "obj/Vtb_pins"


def simulate(exe, out, tag, image, seed):
    trial = out / tag
    trial.mkdir()
    payload = image + struct.pack("<I", zlib.crc32(image))
    frame = "".join(f"{v:08x}\n" for v, in struct.iter_unpack("<I", payload))
    mem = trial / "demo0.mem"
    mem.write_text(frame)
    result = subprocess.run([str(exe), "+CASE=0", "+BOUND=120000", "+verilator+rand+reset+2",
                             f"+verilator+seed+{seed}", f"+TX={mem}"],
                            cwd=trial, capture_output=True, check=True, timeout=60)
    log = result.stdout + result.stderr
    (trial / "run.log").write_bytes(log)
    check(mem.read_text() == frame, "changed wire image")
    pins = [s for s in log.decode().splitlines()
            if s.startswith(("RESULT_AT ", "PIN_BITS ", "BOOT_PASS "))]
    return "\n".join(pins) + "\n" + (trial / "phase.trace").read_text()


def score(tag, image, fw_len, m, n, trace):
    result, bits, success, start, *events, complete, finish = trace.splitlines()
    launch = int(re.fullmatch("START ([0-9]+)", start)[1])
    done, cycles = map(int, re.fullmatch("COMPLETE ([0-9]+) ([0-9]+)", complete).groups())
    exit_at = int(re.fullmatch("EXIT ([0-9]+)", finish)[1])
    check(done-launch == len(events) == cycles and done < exit_at and
          result == f"RESULT_AT active_edges={exit_at+1}" and success == "BOOT_PASS case=0",
          "job boundary")
    # Regenerate every expected word, never accept an XOR in lieu of element checks.
    signed = memoryview(image).cast("b")
    values = [sum(signed[A+i*32+k]*signed[B+k*n+j] for k in range(32))
              for i in range(m) for j in range(n)]
    check(all(values[i*n+j] == 0 for i in range(m) for j in range(10, n)), "padding")
    expected_r, expected_w = [], []
    for i0 in range(0, m, 8):
        end = min(i0+8, m)
        expected_r.extend(range(A+i0*32, A+end*32, 4))
        for j0 in (0, 8):
            lim = min(j0+8, n)
            for k in range(32):
                # One read per intersected physical word along this partial B row.
                expected_r.extend(range(B+((k*n+j0)//4)*4, B+k*n+lim, 4))
            for i in range(i0, end):
                for j in range(j0, lim):
                    idx = i*n+j
                    expected_w.append((C+4*idx, values[idx] & 0xffffffff))
    phases = Counter()
    reads, writes, issue, commit = [], [], [], []
    b_beats = 0
    for t, line in enumerate(events):
        p = line.split()
        check(len(p) == 22 and int(p[0]) == t, "sample order")
        st = STATES[int(p[1])]
        phases[st] += 1
        if st == "LOAD_B" and int(p[8]):
            check(p[21] == "f", "B byte mask")
            b_beats += 1
        if int(p[15]):
            issue.append(t)
        if int(p[16]):
            commit.append(t)
        if int(p[17]):
            addr = int(p[19], 16)
            if int(p[18]):
                writes.append((addr, int(p[20], 16)))
            else:
                reads.append(addr)
    check(reads == expected_r, "P0 read order")
    check(writes == expected_w, "C order, address, data or multiplicity")
    check(len(issue) == 4*n*((m+1)//2) and [i+2 for i in issue] == commit, "issue/commit")
    check(b_beats == (m+7)//8 * 8*n and not phases["FAILED"], "stream count")
    signature = reduce(operator.xor, values) & 0xffffffff
    check(bits == "PIN_BITS " + format(1 << 64 | signature << 32, "065b")[::-1], "raw packet")
    useful = [v for row in range(m) for v in values[row*n:row*n+10]]
    summary = dict(case=tag, M=m, N=n, K=32, fw_bytes=fw_len, start=launch, complete=done,
                   job=cycles, exit_index=exit_at, p0_a=8*m, p0_b=len(reads)-8*m,
                   p0_c=len(writes), native_b=b_beats, **{s: phases[s] for s in STATES},
                   xor32=f"{signature:08x}", useful_c_sha256=sha(struct.pack(f"<{10*m}i", *useful)),
                   image_sha256=sha(image), phase_sha256=sha(("\n".join(trace.splitlines()[3:])+"\n").encode()))
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="source tree compatible with " + BASE)
    ap.add_argument("--run", type=Path, help="build and rerun in this NEW output directory")
    args = ap.parse_args()
    repo = args.source.resolve()
    config = sources(repo)
    if args.run:
        out = args.run.resolve()
        out.mkdir()
        exe = build(repo, out)
        traces = {}
    else:
        raw = gzip.decompress((HERE / "traces.txt.gz").read_bytes()).decode("ascii")
        parts = raw.split("@@ ")
        check(not parts.pop(0), "unexpected prefix")
        traces = dict(s.split("\n", 1) for s in parts)
        check(len(traces) == len(parts) == 10, "trace inventory")
    summaries = []
    for kind, m, seed in [("signed", 1, 17), ("signed", 1, 73)] + [("uci", k, 73) for k in (1, 8, 32)]:
        for n in (10, 12):
            tag = f"{kind}-{m}-{n}-32-s{seed}"
            image, fw_len = fixture(*config, kind, m, n)
            if args.run:
                traces[tag] = simulate(exe, out, tag, image, seed)
            summary = score(tag, image, fw_len, m, n, traces[tag])
            if n == 12:
                check(summaries[-1]["useful_c_sha256"] == summary["useful_c_sha256"], "paired logits")
            summaries.append(summary)
            print(tag, "launch_to_complete", summary["job"], flush=True)
    output = io.StringIO()
    writer = csv.DictWriter(output, summaries[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(summaries)
    if args.run:
        (out / "summary.csv").write_text(output.getvalue())
        text = "".join(f"@@ {k}\n{v}" for k, v in traces.items())
        (out / "traces.txt.gz").write_bytes(gzip.compress(text.encode("ascii"), mtime=0))
    else:
        check((HERE / "summary.csv").read_text() == output.getvalue(), "archived summary differs")
    print("PASS: 10 traces; 5 paired comparisons; overlapping inputs, not independent samples.")


if __name__ == "__main__":
    main()
