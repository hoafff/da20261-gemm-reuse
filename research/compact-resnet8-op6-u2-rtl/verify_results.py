"""Checks summary arithmetic and file hashes; never invokes a simulator."""
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled.")
root = Path(__file__).resolve().parent
files = ["README.vi.md", "RECEIPTS.tsv", "results.json", "verify_results.py"]
for line, name in zip((root / "SHA256SUMS").read_text().splitlines(), files, strict=True):
    assert line == hashlib.sha256((root / name).read_bytes()).hexdigest() + "  " + name
p = json.loads((root / "results.json").read_text())
assert p["boot_count"] == 8 and p["matched_pairs"] == 4
assert len(p["rows"]) == p["matched_pairs"] and 2 * len(p["rows"]) == p["boot_count"]
assert p["seed"] == 73 and p["FOLD"] == 1 and p["functional_event_period_ns"] == 12
assert p["firmware_bytes"] == 2944 and p["sram_bytes"] == 16384
assert p["output_count_each_boot"] == {"raw_C_i32": 512, "Q_i8": 512, "T29_i8": 512}
rows = {(r["image"], r["consumer"]): r for r in p["rows"]}
expected_roles = {"cosim_evidence", "measurement_conditions", "locked_inputs",
                  "verified_measurements", "prior_split_evidence", "U1_RTL", "U2_RTL"}
for image, checksum in (("chelsea", "110a64fe"), ("coffee", "084c0178")):
    for ep, sched, base, total in (("T", "X", 28184, 19455), ("M", "A", 34330, 25580)):
        r = rows[image, ep]
        assert all(r[k] is True for k in ("both_arms", "same_observed_stream", "same_expected_sram"))
        assert r["checksum"] == checksum and r["schedule"] == sched
        assert r["marker_cycles"] == total and r["prior_D1_A_cycles"] == base
        assert r["sram_words"] == 4096 and r["exit_code"] == 0 and r["exit_after"] == 5
        assert r["apb"] == 738 and r["dma_p0"] == 1216
        assert r["p0_contests"] == r["cpu_denied"] + r["dma_denied"]
        assert (r["job_active"], r["cpu_p0"], r["p0_contests"], r["cpu_T29_before_job2_done"],
                r["retired"], r["observed_events"]) == (
            ([5347, 5361], 1666, 67, 55, 14976, 40807) if ep == "T"
            else ([5347, 5355], 642, 17, 36, 13446, 37173)
        )
        expected_roles.update(f"{image}_{ep}_{arm}" for arm in ("U1", "U2"))
    assert rows[image, "T"]["marker_cycles"] < rows[image, "M"]["marker_cycles"]
receipts = [line.split() for line in (root / "RECEIPTS.tsv").read_text().splitlines()[1:]]
assert len(receipts) == len(expected_roles) == 15 and {k for k, d in receipts} == expected_roles
assert all(len(bytes.fromhex(d)) == 32 for k, d in receipts)
print("PASS: aggregate consistency and local file hashes only.")
