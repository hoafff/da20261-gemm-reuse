"""Check the 18-row companion map against current DA20261 traceability."""
import csv
from pathlib import Path

HERE=Path(__file__).resolve().parent
TRACE=HERE.parents[2]/"report/vplan/compact-traceability.csv"

def read(path):
    with path.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))

rows=read(HERE/"coverage.csv")
trace=read(TRACE)
ids={r["id"] for r in trace}
points={p for row in trace for p in row["testpoints"].split()}
used={v for row in rows for v in row["requirement_ids"].split()}
if [row["metric"] for row in rows]!=[f"M{i:02d}" for i in range(1,19)]:
    raise ValueError("incomplete coverage map")
for row in rows:
    if not all(row.values()) or set(row["requirement_ids"].split())-ids or set(row["testpoints"].split())-points:
        raise ValueError("missing field, requirement or testpoint: "+str(row))
    if not set(row["campaigns"].split())<={"ctrl","units","soc","full","recovery","irq","-"}:
        raise ValueError("unknown campaign")
if len(used)!=37 or len([r for r in rows if r["priority"]=="P0"])!=11:
    raise ValueError(f"unexpected metric scope: {len(used)} requirements")
print(f"TRACE_MAP_OK metrics={len(rows)} requirement_ids={len(used)} baseline_rows={len(trace)} (mapping only)")
