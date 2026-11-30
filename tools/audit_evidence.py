"""Recompute golden stage bytes for every image and audit the compact simulator evidence offline."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"dv"))
from env.scoreboard import golden, stage_fields
from sequences.optdigits import read_test
from compare_ocr import compare

def require(test,detail):
    if not test:
        raise ValueError(detail)

def rows(path):
    with gzip.open(path,"rt") as stream:
        for line in stream:
            yield json.loads(line)

def audit(folder):
    batches=(1,2,3,32)
    compare(folder,batches)
    ref=ROOT/"evidence/reference/ocr-cycles.csv"
    with ref.open() as a,(folder/"cycles.csv").open() as b:
        require(list(csv.DictReader(a))==list(csv.DictReader(b)), "cycle matrix")
    q=json.loads((ROOT/"apps/optdigits_mlp/model.json").read_text())
    _,truth=read_test(ROOT/"apps/optdigits_mlp/data/uci.zip")
    golden_set=[golden(row[:64],q) for row in truth]
    for m in batches:
        dest=folder/f"m{m}"
        summary=json.loads((dest/"summary.json").read_text())
        logs=dict(rows(dest/"logs.jsonl.gz"))
        records=list(rows(dest/"runs.jsonl.gz"))
        by_case={(r["case"],r["mode"]):r for r in records}
        modes=set(summary["modes"])
        sizes=summary["batch_sizes"]
        total={mode:0 for mode in modes}
        cases=[(f"batch{i:04d}",i,min(m,len(truth)-i)) for i in range(0,len(truth),m)]
        cases.append(("singleton",0,1))
        require(len(by_case)==len(records)==len(cases)*6,"case count")
        require(len(logs)==len(records)+1 and "negative-retain" in logs,"log count")
        with gzip.open(dest/"stages.bin.gz","rb") as stream:
            for tag,start,n in cases:
                expected=b"".join(golden_set[i][0][stage] for stage in range(5) for i in range(start,start+n))
                labels=[golden_set[i][1] for i in range(start,start+n)]
                hits=sum(y==truth[start+j][-1] for j,y in enumerate(labels))
                if tag!="singleton":
                    require(stream.read(len(expected))==expected,(m,tag,"stage stream"))
                digest=hashlib.sha256(expected).hexdigest()
                for mode in modes:
                    r=by_case[tag,mode]
                    log=logs[tag+"-"+mode]
                    require((r["start"],r["m"],r["labels"],r["hits"],r["observed_sha256"])==
                            (start,n,labels,hits,digest),(m,tag,mode,"oracle"))
                    require(re.findall(r"^LABEL (\d+)$",log,re.M)==list(map(str,labels)),(tag,mode,"labels"))
                    require(r["stages"]==stage_fields(log,"STAGES") and r["traffic"]==stage_fields(log,"TRAFFIC"),
                            (tag,mode,"counters"))
                    require(stage_fields(log,"PASS")["m"]==n,(tag,mode,"pass"))
                    if tag!="singleton":
                        total[mode]+=r["stages"]["total"]
            require(stream.read(1)==b"", "stage stream trailing bytes")
        require(all(total[n]==v["cycles"]["total"] for n,v in summary["modes"].items()),"cycle sum")
        print(f"M={m}: {len(sizes)} measured batches, {len(records)} case logs + negative control, all 1797 golden outputs matched")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=ROOT/"evidence/standalone/ocr")
    audit(p.parse_args().folder)
