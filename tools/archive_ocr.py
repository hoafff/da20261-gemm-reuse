"""Archive complete case records, simulator logs, stage bytes and a fresh measured CSV."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import shutil
import tempfile

from compare_ocr import compare, COUNTERS, STAGES

MODES=("cpu_scalar","cpu_dot4","cpu_dot4_pack","base","reload","retain")

def compressed_jsonl(path, rows):
    with gzip.open(path,"wt",encoding="utf-8",compresslevel=6) as dest:
        for row in rows:
            dest.write(json.dumps(row,separators=(",",":"))+"\n")

def collect(runs, out):
    batches=(1,2,3,32)
    compare(runs,batches)
    build=json.loads((runs/"ocr-build/build.json").read_text())
    shutil.copyfile(runs/"ocr-build/build.json",out/"build.json")
    shutil.copyfile(runs/"ocr-build/symbols.txt",out/"symbols.txt")
    with (out/"cycles.csv").open("w", newline="") as sink:
        writer=csv.writer(sink)
        writer.writerow(("batch_max","batches","last_batch","images","mode","hits",*STAGES,
                         "cycles_per_image","warm_Dot4_over_mode","ELF_sha256"))
        for m in batches:
            source=runs/f"m{m}"
            target=out/f"m{m}"
            target.mkdir()
            summary=json.loads((source/"summary.json").read_text())
            shutil.copyfile(source/"summary.json",target/"summary.json")
            records=json.loads((source/"runs.json").read_text())
            compressed_jsonl(target/"runs.jsonl.gz",records)
            def logs():
                for row in records:
                    key=row["case"]+"-"+row["mode"]
                    yield [key,(source/key/"simulation.log").read_text()]
                yield ["negative-retain",(source/"negative-retain/simulation.log").read_text()]
            compressed_jsonl(target/"logs.jsonl.gz",logs())
            with gzip.open(target/"stages.bin.gz","wb",compresslevel=6) as stages:
                for row in records:
                    if row["mode"]=="retain" and row["case"]!="singleton":
                        path=source/(row["case"]+"-retain")/"stages.bin.gz"
                        stages.write(gzip.decompress(path.read_bytes()))
            data=summary["modes"]
            for mode in MODES:
                d=data[mode]
                n=d["cycles"]["total"]
                writer.writerow((m,len(summary["batch_sizes"]),summary["batch_sizes"][-1],summary["images"],
                    mode,d["hits"],*(d["cycles"][k] for k in COUNTERS),f"{n/summary['images']:.6f}",
                    f"{data['cpu_dot4']['cycles']['total']/n:.6f}",build["products"]["firmware.elf"]))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    dest=args.out.resolve()
    if dest.exists():
        p.error("select a new archive directory")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staging=Path(tmp)/"ocr"
        staging.mkdir()
        collect(args.runs,staging)
        staging.rename(dest)
