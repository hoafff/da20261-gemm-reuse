"""Two consecutive successful jobs: compare rewriting A unchanged vs inverted."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evidence import hits
from oracle import expected
from run import EDA, ROOT, digest, require
from verify import verify

M, N = 7, 32
A, B, C = 0x1000, 0x2000, 0x3400
# Per job: aligned A words, aligned B words, native input beats.
TRAFFIC = {73: (138, 584, 712), 74: (544, 592, 1112)}


def plan(mem, k):
    """Interval union per frame and signed matrix multiplication by columns."""
    rows = [struct.unpack_from(f"<{k}b", mem, A + r*k) for r in range(M)]
    cols = list(zip(*struct.iter_unpack("<32b", mem[B:B+k*N])))
    c = [sum(a*b for a, b in zip(row, col)) for row in rows for col in cols]
    require(len(c) == len(set(c)) == M*N, "weak or incomplete numeric fixture")
    reads, beats, outputs, groups = [], [], [], []

    def frame(spans, grant=0):
        words = set()
        payload = bytearray()
        for lo, count in spans:
            words.update(range(lo // 4, (lo + count + 3) // 4))
            payload.extend(mem[lo:lo+count])
        groups.append(len(words))
        for w in sorted(words):
            reads.append((4*w, struct.unpack_from("<I", mem, 4*w)[0]))
        for pos in range(0, len(payload), 4):
            b = payload[pos:pos+4]
            beats.append((int.from_bytes(b, "little"), (1 << len(b)) - 1,
                          grant if pos + 4 >= len(payload) else 0))

    for col in range(0, N, 8):
        for z, depth in ((0, 64), (64, k-64)):
            # Independent boundary anchors: 511 B fits, 518 B does not.
            if col == 0 or k == 74:
                frame((A + i*k + z, depth) for i in range(M))
            frame(((B + t*N + col, 8) for t in range(z, z+depth)), M*8 if z else 0)
        for i in range(M):
            for j in range(col, col+8):
                ix = i*N + j
                outputs.append((ix, c[ix] & 0xffffffff, int(i == M-1 and j == col+7)))

    a = sum(addr < B for addr, _ in reads)
    require((a, len(reads)-a, len(beats)) == TRAFFIC[k], "aligned traffic anchor")
    require((reads, beats, outputs) == expected(mem, M, N, k), "two reference paths disagree")
    body = "".join(" ".join(f"{v:x}" for v in rec) + "\n"
                   for seq in (reads, beats, outputs) for rec in seq)
    return body, c, groups, [sum(col) for col in cols]


def fixture(raw, k, mask, out):
    mem = bytearray(raw)
    mem[A:A+M*k] = bytes((37*i + 11*(i >> 4) + 17) & 255 for i in range(M*k))
    mem[B:B+N*k] = bytes((53*i + 19*(i >> 3) + 13*((i*i) >> 10) + 29) & 255 for i in range(N*k))
    struct.pack_into("<II", mem, 0x3ff0, k, mask)
    # Only this initial image is loaded. The second snapshot is an oracle,
    # never a replay of writes to the simulated system.
    (out / "image.hex").write_text("".join(f"{v:08x}\n" for v, in struct.iter_unpack("<I", mem)))
    bodies, results = [], []
    for mode in (0, 1):
        if mode:
            mem[A:A+M*k] = bytes(x ^ mask for x in mem[A:A+M*k])
        body, values, groups, colsum = plan(mem, k)
        a, b, n = TRAFFIC[k]
        bodies.append(f"{M} {N} {k} {mode} {a+b} {n}\n" + body)
        results.append(values)
    same = results[0] == results[1]
    require(same == (mask == 0), "unexpected control pair")
    delta = sum(x != y for x, y in zip(*results))
    if mask:
        require(delta == M*N and all(y == -x-colsum[i % N] for i, (x,y) in enumerate(zip(*results))),
                "signed complement relation or stale-result discrimination")
    (out / "oracle.txt").write_text("2\n" + "".join(bodies))
    return {"k": k, "xor_mask": mask, "a_bytes": M*k, "expected_changed_c": delta,
            "aligned_reads_per_frame": groups, "first_c": [v[0] for v in results],
            "sum_c": [sum(v) for v in results], "reads_a": a, "reads_b": b, "input_beats": n}


def invoke(exe, folder, stem, image, oracle):
    target = folder / (stem + ".log")
    before = digest(image), digest(oracle)
    with target.open("x") as log:
        subprocess.run([EDA, exe, "+verilator+seed+17",
                        "+verilator+coverage+file+" + str(folder / (stem + ".dat")),
                        "+IMAGE=" + str(image), "+ORACLE=" + str(oracle)],
                       cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
    require(before == (digest(image), digest(oracle)), "fixtures changed during simulation")
    text = target.read_text()
    require(text.count("--- UVM Report Summary ---") == 1 and text.count("Verilog $finish") == 1
            and not re.search(r"^(?:%Error|%Fatal|UVM_ERROR\s+(?![\s:]))", text, re.M),
            "abnormal simulator termination")
    for severity, count in (("WARNING", 2), ("ERROR", 0), ("FATAL", int(stem == "stale"))):
        summaries = re.findall(rf"^UVM_{severity}\s*:\s*(\d+)\s*$", text, re.M)
        require(summaries == [str(count)], "unexpected " + severity + " count")
    warning_ids = re.findall(r"^UVM_WARNING .*?\[([^]]+)\]", text, re.M)
    require(sorted(warning_ids) == ["NO_DPI_USED", "NO_VISIT_CHECK"], "unexpected UVM warnings")
    return text


def stale_control(exe, out, k):
    # Keep the actual second operand image. Change only the reference file.
    changed, control = out / f"k{k}-xor255", out / f"k{k}-xor0"
    left, right = ((p / "image.hex").read_text().splitlines() for p in (changed, control))
    require(len(left) == len(right) == 4096 and
            [i for i in range(4096) if left[i] != right[i]] == [0x3ff4 // 4],
            "control images differ outside the XOR mask")
    log = invoke(exe, changed, "stale", changed / "image.hex", control / "oracle.txt")
    fatal = re.findall(r"^UVM_FATAL\s+(?![\s:]).*$", log, re.M)
    require(len(fatal) == 1 and re.fullmatch(
        r"UVM_FATAL (?:.*/)?uvm/mdv/dma\.svh\(17\) @ \d+: uvm_test_top\.sb \[DMA_READ_DATA\] job=2 read=1",
        fatal[0]) and "INTEGRATED_PASS" not in log and
        re.findall(r"^JOB .*$", log, re.M) == re.findall(r"^JOB .*$", (changed / "matrix.log").read_text(), re.M)[:1],
        "wrong first mismatch for stale A")
    print("STALE_ORACLE_REJECT", k, "DMA_READ_DATA job=2 read=1", flush=True)
    return {"k": k, "stage": "DMA_READ_DATA job=2 read=1", "log_sha256": digest(changed / "stale.log")}


def check(out, case, log):
    require(not re.search(r"^UVM_FATAL\s+(?![\s:])", log, re.M), "unexpected fatal")
    require(log.count("INTEGRATED_PASS jobs=2 irqs=1") == 1, "incomplete job pair")
    rows = [list(map(int, line.split()[1:])) for line in log.splitlines() if line.startswith("JOB ")]
    a, b, beats = TRAFFIC[case["k"]]
    require(len(rows) == 2 and all(len(r) == 10 and
            r[:8] == [M, N, case["k"], mode, a+b, beats, M*N, 4] for mode, r in enumerate(rows)),
            "wrong traffic, job, mode or ACK count")
    points = hits((out / "matrix.dat").read_text())
    for name, target in [("complete", 2), ("int_taken", 1), ("response_error", 0)]:
        require(points.get(("user","mdv_tb.cp_"+name)) == target, "unexpected " + name)
    case["observed"] = rows
    case["sha256"] = {p: digest(out / p) for p in ("matrix.log", "matrix.dat", "image.hex", "oracle.txt")}
    print("BANK_PAIR_PASS", case["k"], case["xor_mask"], case["first_c"], case["sum_c"], flush=True)


def run(out, campaign):
    sources = {p.name: digest(p) for p in (HERE / "pair.c", Path(__file__))}
    verify(campaign)
    manifest = digest(campaign / "result.json")
    reference = json.loads((campaign / "result.json").read_text())
    require(reference["layer"] == "soc", "expected verified 3-seed SoC campaign")
    exe = campaign / "obj/Vmdv_tb"
    out.mkdir(parents=True)
    src = HERE / "pair.c"
    with (out / "build.log").open("w") as log:
        subprocess.run([sys.executable, "-B", ROOT / "software/sdk/da20261.py", "build",
                        "--research-abi", src, "--out", out / "fw"], cwd=ROOT,
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=90)
    image, = (out / "fw").glob("da20261-build-*/ram.hex")
    firmware = image.with_name("firmware.elf")
    elf_hash = digest(firmware)
    fw_info = json.loads(image.with_name("manifest.json").read_text())
    require(fw_info["target"] == "DA20261 TK64 research" and
            fw_info["firmware"]["elf_sha256"] == elf_hash and
            fw_info["firmware"]["ram_hex_sha256"] == digest(image), "wrong firmware target or binary")
    raw = b"".join(struct.pack("<I", int(w, 16)) for w in image.read_text().splitlines())
    require(len(raw) == 16384, "wrong image length")
    records, controls = [], []
    for k in (73, 74):
        for mask in (0, 255):
            folder = out / f"k{k}-xor{mask}"
            folder.mkdir()
            case = fixture(raw, k, mask, folder)
            log = invoke(exe, folder, "matrix", folder / "image.hex", folder / "oracle.txt")
            check(folder, case, log)
            records.append(case)
        require(records[-2]["observed"] == records[-1]["observed"], "matched transfer counts differ")
        controls.append(stale_control(exe, out, k))
    verify(campaign)
    require(digest(campaign / "result.json") == manifest and digest(firmware) == elf_hash and
            sources == {p.name: digest(p) for p in (src, Path(__file__))}, "inputs changed during run")
    data = {
        "profile": "A1-Compact V4 TK64 1/1/1; one boot per pair; polling then IRQ",
        "seed": 17,
        "simulator_sha256": digest(exe),
        "verilator": (campaign / "version.log").read_text().strip(),
        "campaign_sha256": manifest,
        "firmware_sha256": elf_hash,
        "commands": {
            "build": "python3 -B software/sdk/da20261.py build --research-abi front-end/uvm/mdv/bank_epoch/pair.c --out OUT/fw",
            "positive": "tools/eda SOC/obj/Vmdv_tb +verilator+seed+17 +verilator+coverage+file+CASE/matrix.dat +IMAGE=CASE/image.hex +ORACLE=CASE/oracle.txt",
            "control": "tools/eda SOC/obj/Vmdv_tb +verilator+seed+17 +verilator+coverage+file+CHANGED/stale.dat +IMAGE=CHANGED/image.hex +ORACLE=UNCHANGED/oracle.txt"
        },
        "columns": "M N K irq reads beats writes panel_acks read_stalls write_stalls".split(),
        "sources": sources, "pairs": records, "stale_controls": controls
    }
    (out / "pairs.json").write_text(json.dumps(data, indent=2) + "\n")
    print("BANK_EPOCH_PASS boots=4 jobs=8 changed_pairs=2 control_pairs=2 stale_rejections=2")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--soc", type=Path, required=True, help="existing verified SoC campaign")
    parser.add_argument("--out", type=Path, required=True, help="new results directory")
    args = parser.parse_args()
    run(args.out.resolve(), args.soc.resolve())
