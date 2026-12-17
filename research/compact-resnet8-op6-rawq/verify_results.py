"""Aggregate self-check only. Does not invoke any simulator."""
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled.")
root = Path(__file__).resolve().parent
entries = (root / "SHA256SUMS").read_text().splitlines()
names = ["README.vi.md", "RECEIPTS.tsv", "results.json", "verify_results.py"]
for line, name in zip(entries, names, strict=True):
    assert line == hashlib.sha256((root / name).read_bytes()).hexdigest() + "  " + name
receipts = (root / "RECEIPTS.tsv").read_text().splitlines()[1:]
assert len(receipts) == 17 and len({line.split()[0] for line in receipts}) == 17
assert all(len(bytes.fromhex(line.split()[1])) == 32 for line in receipts)

data = json.loads((root / "results.json").read_text())
sizes = data["reserved_and_live_bytes"]
assert sizes["T"] - sizes["M"] == 2048 and sizes["T"] <= data["sram_bytes"]
assert len(data["rows"]) == data["boots"] == 12
for image, digest in (("chelsea", "110a64fe"), ("coffee", "084c0178")):
    rows = {(r["arm"], r["consumer"]): r for r in data["rows"] if r["image"] == image}
    assert len(rows) == 6
    for ep, base_cycles in (("T", 28190), ("M", 34337)):
        base, u0, u1 = (rows[a, ep] for a in ("O", "U0", "U1"))
        assert base["cycles"] == base_cycles
        threshold = base_cycles * 9 // 10
        for r in (base, u0, u1):
            assert r["checksum"] == digest
            assert r["exit_after"] == 5 and r["ram_words_checked"] == 4096
            assert r["gather"] == 314 and r["readback"] == 906
            assert r["add7"] == (12382 if ep == "T" else 18529)
            assert r["cycles"] == r["through_Q"] + r["add7"] + r["readback"]
            assert r["dma_p0"] == 2 * sum(data["dma_words_per_job"][r["arm"]])
            assert r["apb"] == sum(r["polls"]) + (46 if r is base else 68)
        for r, delta in ((u0, 2928), (u1, 3440)):
            assert r["through_Q"] == 314 + 454 + sum(r["job_active"])
            assert r["gate"] == threshold and r["margin"] == threshold - r["cycles"]
            assert base_cycles - r["cycles"] == r["saved"] == delta
            assert base["cpu_p0"] - r["cpu_p0"] == 736
            assert r["dma_p0"] - base["dma_p0"] == 320
            assert base["contested_p0"] == 22 and r["contested_p0"] == 0
        assert [v - w for v, w in zip(u0["job_active"], u1["job_active"], strict=True)] == [256, 256]
        assert u0["cycles"] - u1["cycles"] == 512
        assert (u0["margin"], u1["margin"]) == ((109, 621) if ep == "T" else (-506, 6))
    for a in ("O", "U0", "U1"):
        assert rows[a, "M"]["cycles"] - rows[a, "T"]["cycles"] == 6147
print("PASS: aggregate arithmetic and local file hashes only.")
