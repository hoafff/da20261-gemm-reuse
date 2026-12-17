"""Offline integrity and aggregate arithmetic only. Does not simulate a device."""
import hashlib
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent


def require(ok, context):
    if not ok:
        raise ValueError(context)


def read(name):
    return (root / name).read_text(encoding="utf-8")


files = ["README.vi.md", "RECEIPTS.tsv", "results.json", "verify_results.py"]
sums = read("SHA256SUMS").splitlines()
require(len(sums) == len(files), "manifest length")
for name, line in zip(files, sums):
    digest = hashlib.sha256((root / name).read_bytes()).hexdigest()
    require(line == digest + "  " + name, name)

receipts = read("RECEIPTS.tsv").splitlines()
require(receipts[0] == "# role\tsha256", "receipt header")
roles = {}
for line in receipts[1:]:
    role, value = line.split("\t")
    require(role not in roles and re.fullmatch("[0-9a-f]{64}", value), role)
    roles[role] = value

data = json.loads(read("results.json"))
images = data["images"]
arms = data["measurements_per_image"]
schedules = data["schedule_per_image"]
require(set(images) == {"chelsea", "coffee"}, "inputs")
require(set(arms) == {"DM", "DT", "SM", "ST", "OM", "OT"}, "cases")
require(set(schedules) == {"D", "S", "O"}, "schedules")
require(sum(v["boots"] for v in images.values()) == 12, "boot count")
anchors = {"evidence", "frozen_inputs", "preregistered_design", "prebuild_control",
           "validated_measurements", "host_reference_capture", "independent_arithmetic",
           "add7_reference_pairs"}
require(set(roles) == anchors | {n+"_"+k for n in images for k in arms}, "receipts")
for name, counts in (("chelsea", ("110a64fe", 98, 430)), ("coffee", ("084c0178", 87, 404))):
    im = images[name]
    require((im["T29_checksum32"], im["early_relu_mismatches"],
             im["omit_residual_mismatches"]) == counts, name)
    require(im["outputs_per_boot"] == 512 and im["boots"] == 6, name)

cost = data["cost_bytes"]
base = sum(v for k, v in cost.items() if k not in {"available_SRAM", "optional_tables"})
require(base == 9856 and base + cost["optional_tables"] == 11904 <= cost["available_SRAM"], "SRAM")
for name, row in arms.items():
    schedule, method = name
    workload = schedules[schedule]
    phases = workload["phases"]
    require(row["pre_add"] == sum(phases.values()) and phases["gather"] == 314, name)
    require(row["cycles"] == row["pre_add"] + row["add"] + row["readback"], name)
    require((row["add"], row["readback"]) == (18529 if method == "M" else 12382, 906), name)
    require(row["ram_words"] == 4096 and row["math"]["mulh"] == 512, name)
    require(row["math"].get("mul", 0) == (1024 if method == "M" else 0), name)
    require(row["math"].get("dot4", 0) == (2048 if schedule == "D" else 0), name)
    require(workload["contests"] == workload["cpu_wins"] + workload["dma_wins"], name)
    jobs = workload["jobs"]
    require(len(jobs) == (0 if schedule == "D" else 2), name)
    require(row["dma"] == sum(sum(j["per_job_dma"].values()) for j in jobs), name)
    require(row["apb"] == sum(23 + j["polls"] for j in jobs), name)
    for j in jobs:
        require(j["per_job_dma"] == {"A": 64, "B": 128, "C": 256}, name)

for schedule in schedules:
    m, t = [arms[schedule + method] for method in "MT"]
    require(m["cycles"] - t["cycles"] == 6147 and t["cpu_r"] - m["cpu_r"] == 1024, schedule)
    require(m["cpu_w"] == t["cpu_w"], schedule)

s, o = schedules["S"], schedules["O"]
require((s["contests"], o["contests"], o["cpu_wins"], o["dma_wins"]) == (0,22,3,19), "P0")
require(o["jobs"][1]["cpu_during"] == {"C0_R": 56, "P0_R": 12, "Q0_W": 13}, "overlap")
require([a["jobs"][1]["polls"] for a in (s, o)] == [176, 1], "polls")
require([a["jobs"][1]["active"] for a in (s, o)] == [1408, 1411], "engine")
delta = s["phases"]["waitB"] - o["phases"]["waitB"] + s["phases"]["qA"] - o["phases"]["qA"]
for method in "MT":
    cpu, seq, opt = [arms[k + method]["cycles"] for k in "DSO"]
    require(cpu - opt == 5094 and seq - opt == delta == 1381, method)
best = min(v["cycles"] for v in arms.values())
gate = 9 * best // 10
require(best == arms["OT"]["cycles"] == 28190 and gate == data["future_gate_cycles"] == 25371, "goal")
require(gate - 314 - 12382 - 906 == 11769, "remaining budget")
print("PASS: aggregate arithmetic and file hashes only; no RTL replay.")
