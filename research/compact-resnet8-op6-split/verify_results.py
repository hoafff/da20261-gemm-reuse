"""Offline consistency of local summary only; does not execute or verify a simulator."""
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled.")
root = Path(__file__).resolve().parent
names = ["README.vi.md", "RECEIPTS.tsv", "results.json", "verify_results.py"]
entries = (root / "SHA256SUMS").read_text().splitlines()
for line, name in zip(entries, names, strict=True):
    assert line == hashlib.sha256((root / name).read_bytes()).hexdigest() + "  " + name

data = json.loads((root / "results.json").read_text())
cases = data["inputs_per_row"]
assert cases == {"chelsea": "110a64fe", "coffee": "084c0178"}
sizes = data["reserved_and_live_bytes"]
assert sizes == {"T": 11904, "M": 9856} and sizes["T"] <= data["sram_bytes"] == 16384
rows = {(r["arm"], r["consumer"], r["schedule"]): r for r in data["rows"]}
assert len(rows) == len(data["rows"]) == 20 and len(rows) * len(cases) == data["boots"] == 40
receipts = (root / "RECEIPTS.tsv").read_text().splitlines()[1:]
roles = {"prior_signed_evidence", "split_evidence", "measurement_conditions",
         "locked_boot_inputs", "verified_measurements"}
roles.update("_".join((im, *key)) for im in cases for key in rows)
assert len(receipts) == len(roles) == 45 and {t.split()[0] for t in receipts} == roles
assert all(len(bytes.fromhex(t.split()[1])) == 32 for t in receipts)


def phases(r):
    return dict(zip(data["schedules"][r["schedule"]], r["phases"], strict=True))


for (arm, ep, k), r in rows.items():
    f = arm == "U1"
    assert r["ram_words_checked"] == 4096 and r["exit_after"] == 5
    ps = phases(r)
    assert len(ps) == 9 and sum(ps.values()) == r["cycles"]
    assert ps["gather"] == 314 and ps["hash"] == 906
    assert r["job_active"][0] == (5347 if f else 1408)
    assert r["cpu_p0"] == 642 + 736 * (not f) + 1024 * (ep == "T")
    assert r["dma_p0"] == 2 * sum(data["dma_words_per_job"][arm])
    assert r["apb"] == sum(r["polls"]) + (68 if f else 46)
    assert r["p0_contests"] == r["cpu_denied"] + r["dma_denied"]
    if k == "R":
        assert r["cycles"] - r["prior_full_row_cycles"] == (5 if ep == "T" else 8)
    if k == "S" or (f and k in "RQ"):
        assert not r["job2_cpu_p0"] and not r["p0_contests"]
    elif k == "A" or (f and k == "X"):
        assert all(r["job2_cpu_p0"][t] > 0 for t in ("Q_R", "R_R", "Y_W"))
    else:
        assert r["job2_cpu_p0"] == {"C_R": 56, "P_R": 12, "Q_W": 13}
    if k in "AX":
        ref = "S" if k == "A" else "Q"
        before = rows[arm, ep, ref]
        old = phases(before)
        d = r["diagnostic_vs_" + ref]
        assert all(ps[p] == old[p] for p in ps if p not in ("poll", "add0"))
        assert d["poll_saved"] == old["poll"] - ps["poll"]
        assert d["add0_cost"] == ps["add0"] - old["add0"]
        assert d["add0_cost"] == d["add0_cpu_denied"] + d["extra_at_done"]
        assert d["active_delta"] == r["job_active"][1] - before["job_active"][1]
        assert before["cycles"] - r["cycles"] == d["poll_saved"] - d["add0_cost"]
        if k == "X":
            assert before["cycles"] - r["cycles"] == ((5300 if ep == "T" else 5322) if f else 0)
for ep, winner, saved, margin in (("T", "X", 8729, 5910), ("M", "A", 8750, 5317)):
    base, test = rows["D1", ep, "A"], rows["U1", ep, winner]
    for best in (base, test):
        assert best["cycles"] == min(rows[best["arm"], ep, k]["cycles"] for k in "RSQAX")
    assert base["cycles"] - test["cycles"] == saved
    assert base["cycles"] * 9 // 10 - test["cycles"] == margin
    assert test["dma_p0"] - base["dma_p0"] == 320 and test["apb"] - base["apb"] == 515
print("PASS: aggregate arithmetic and local file hashes only.")
