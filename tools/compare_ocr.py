"""Compare each full run (stages, traffic and labels scored against truth) to r4.5."""
import argparse
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
STAGES=("preprocess","fc1","activation","fc2","label","total_cycles")
COUNTERS=("pre","fc1","act","fc2","post","total")

def compare(runs,batches):
    ref=ROOT/"evidence/reference"
    with (ref/"ocr-cycles.csv").open() as f:
        rows=list(csv.DictReader(f))
    checked=[]
    for m in batches:
        actual=json.loads((runs/f"m{m}/summary.json").read_text())
        expect=json.loads((ref/f"m{m}.json").read_text())
        if actual!=expect or actual["status"]!="PASS" or actual["suite"]!="full" or actual["images"]!=1797:
            raise ValueError(f"M={m}: simulation summary differs, compare {ref}/m{m}.json")
        selected=[r for r in rows if int(r["batch_max"])==m]
        if len(selected)!=6 or {r["mode"] for r in selected}!=set(actual["modes"]):
            raise ValueError(f"M={m}: incomplete execution matrix")
        for row in selected:
            name=row["mode"]
            data=actual["modes"][name]
            values=[int(row[k]) for k in STAGES]
            if (values!=[data["cycles"][k] for k in COUNTERS] or int(row["hits"])!=data["hits"]
                    or actual["ELF_sha256"]!=row["ELF_sha256"]):
                raise ValueError(f"M={m} {name}: CSV disagrees with simulator summary")
            checked.append((m,name,data["hits"],values[-1]))
    return checked

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--batches",type=int,nargs="+",choices=(1,2,3,32),default=(1,2,3,32))
    args=p.parse_args()
    for m,mode,hits,cycles in compare(args.runs,args.batches):
        print(f"M={m:2d} {mode:13s} hits={hits}/1797 cycles={cycles} MATCH")
