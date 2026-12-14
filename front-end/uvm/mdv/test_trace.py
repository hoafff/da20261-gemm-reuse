"""Cross-check the scope of MDV rows, not requirement closure or bin hits."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACE = HERE.parents[2] / "report/vplan/compact-traceability.csv"


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


rows = read(HERE/"coverage.csv")
trace = read(TRACE)
links = {r["id"]: set(r["testpoints"].split()) for r in trace}
points = set().union(*links.values())
if len(trace) != 95 or len(links) != 95 or len(points) != 43:
    raise ValueError("baseline requirement or testpoint scope changed")
if [r["metric"] for r in rows] != [f"M{i:02d}" for i in range(1, 19)]:
    raise ValueError("incomplete coverage map")

used, linked = set(), set()
campaign_count = 0
for row in rows:
    ids = set(row["requirement_ids"].split())
    tests = set(row["testpoints"].split())
    campaigns = set(row["campaigns"].split())
    if (not all(row.values()) or not ids or not tests or ids-links.keys() or
            any(not links[r] & tests for r in ids) or tests-set().union(*(links[r] for r in ids))):
        raise ValueError("missing or unrelated requirement/testpoint: "+row["metric"])
    if row["priority"] not in {"P0", "P1"}:
        raise ValueError("unknown priority")
    if campaigns == {"-"}:
        if row["priority"] == "P0":
            raise ValueError("P0 without a campaign")
    elif campaigns and campaigns <= {"ctrl", "units", "soc", "full", "recovery", "irq"}:
        linked.update(ids)
        campaign_count += 1
    else:
        raise ValueError("unknown or mixed campaign")
    used.update(ids)

if (len(used), len(linked), campaign_count, sum(r["priority"] == "P0" for r in rows)) != (37, 33, 15, 11):
    raise ValueError("unexpected metric scope")
print(f"TRACE_MAP_OK metrics={len(rows)} requirement_ids={len(used)} baseline_rows={len(trace)} "
      f"campaign_metrics={campaign_count} campaign_ids={len(linked)} (mapping only)")
