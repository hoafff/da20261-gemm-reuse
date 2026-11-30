"""Boot the MCU, compare all five stage dumps and audit each DMA stream."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

DV = Path(__file__).resolve().parents[1]
APP = DV.parents[1] / "software/apps/optdigits_mlp"
sys.path.insert(0, str(DV))
from env.scoreboard import golden, stage_fields
from sequences.optdigits import bytes_i8, ram_image, read_test
sys.path.insert(0, str(DV.parents[1] / "tools"))
from ocr_reference import REFERENCE_BATCHES, compare_summary

MODES = {"base":("base",0), "reload":("reload",0), "retain":("retain",0), "cpu_dot4":("base",1),
         "cpu_scalar":("base",2), "cpu_dot4_pack":("base",3)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build",type=Path,required=True)
    p.add_argument("--archive",type=Path,default=APP/"data/uci.zip")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--suite",choices=("smoke","full"),default="smoke")
    p.add_argument("--batch-size",type=int,choices=range(1,33),default=32)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--exact-reference", action="store_true",
                   help="also require the locked r4.5 summary, ELF hash and CSV cycles (full suite, M=1,2,3,32)")
    args=p.parse_args()
    if args.exact_reference and (args.suite != "full" or args.batch_size not in REFERENCE_BATCHES):
        p.error("--exact-reference requires --suite full and --batch-size 1, 2, 3 or 32")
    build=args.build.resolve()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    qpath=APP/"model.json"
    q=json.loads(qpath.read_text())
    manifest=json.loads((build/"build.json").read_text())
    assert sha(qpath.read_bytes())==manifest["source_hashes"]["model.json"]
    for name,dig in manifest["products"].items():
        assert sha((build/name).read_bytes())==dig
    raw,truth=read_test(args.archive)
    ref=[golden(row[:64],q) for row in truth]
    firmware=(build/"firmware.bin").read_bytes()
    weights=[bytes_i8(q["w1"]),bytes_i8(q["w2"])]
    transposed=[bytes_i8(zip(*q["w1"])),bytes_i8(zip(*q["w2"]))]

    def once(tag,start,m,mode,negative=False):
        profile,cpu=MODES[mode]
        ram=ram_image(firmware, weights, transposed, q, raw, truth, start, m, cpu, negative)
        dest=out/f"{tag}-{mode}"
        dest.mkdir()
        with tempfile.TemporaryDirectory(dir=dest) as work:
            path=Path(work)
            hexfile=path/"ram.hex"; dump=path/"dump.hex"
            hexfile.write_text("".join(f"{w:08x}\n" for w, in struct.iter_unpack("<I",ram)))
            proc=subprocess.run([str(build/("sim-"+profile)),"+IMAGE="+str(hexfile),"+DUMP="+str(dump)],
                                cwd=path,capture_output=True,text=True,timeout=40)
            log=proc.stdout+proc.stderr
            (dest/"simulation.log").write_text(log)
            if proc.returncode!=0: raise RuntimeError(log[-1000:])
            words=b"".join(int(s,16).to_bytes(4,"little") for s in dump.read_text().splitlines())
        expected=b"".join(ref[i][0][stage] for stage in range(5) for i in range(start,start+m))
        if negative:
            assert words!=expected and words[:m*64]==expected[:m*64]
            assert words[m*64:m*(64+128)]!=expected[m*64:m*(64+128)]
            (dest/"stages.bin.gz").write_bytes(gzip.compress(words,mtime=0))
            return {"control":"changed one active FC1 weight; oracle rejected C1"}
        if words!=expected:
            ix=next((i for i,(v,w) in enumerate(zip(words,expected)) if v!=w),min(len(words),len(expected)))
            raise ValueError(f"{tag}/{mode}: stage stream differs at byte {ix}, sizes {len(words)}/{len(expected)}")
        (dest/"stages.bin.gz").write_bytes(gzip.compress(words,mtime=0))
        labels=list(map(int,re.findall(r"^LABEL (\d+)$",log,re.M)))
        assert labels==[ref[i][1] for i in range(start,start+m)]
        checks=stage_fields(log,"PASS")
        assert checks["m"]==m and checks["cpu"]==cpu and checks["hold"]==int(profile=="retain")
        st=stage_fields(log,"STAGES")
        assert sum(st[k] for k in ("pre","fc1","act","fc2","post"))==st["total"]
        traffic=stage_fields(log,"TRAFFIC")
        return {"case":tag,"start":start,"m":m,"mode":mode,"stages":st,"traffic":traffic,"labels":labels,
                "hits":sum(y==truth[start+j][-1] for j,y in enumerate(labels)),
                "init_sha256":sha(ram),"observed_sha256":sha(words)}

    neg=once("negative",0,1,"retain",True)
    n=len(raw) if args.suite=="full" else 32
    size=args.batch_size
    desc=[(f"batch{i:04d}",i,min(n-i,size)) for i in range(0,n,size)]+[("singleton",0,1)]
    jobs=[(*d,mode) for d in desc for mode in MODES]
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        runs=list(ex.map(lambda args:once(*args),jobs))
    summary={"suite":args.suite,"images":n,"batch_size":size,"batch_sizes":[d[2] for d in desc[:-1]],
             "ELF_sha256":manifest["products"]["firmware.elf"],"negative_control":neg,"modes":{}}
    for mode in MODES:
        data=[r for r in runs if r["mode"]==mode and r["case"]!="singleton"]
        def totals(key):
            return {x:sum(r[key][x] for r in data) for x in data[0][key]}
        summary["modes"][mode]={"hits":sum(r["hits"] for r in data),"cycles":totals("stages"),"traffic":totals("traffic"),
                        "first_batch":data[0]["stages"],"singleton":next(r["stages"] for r in runs if r["mode"]==mode and r["case"]=="singleton")}
    for tag,start,m in desc:
        group={r["mode"]:r for r in runs if r["case"]==tag}
        assert len({r["observed_sha256"] for r in group.values()})==1
        assert len({group[n]["init_sha256"] for n in ("base","reload","retain")})==1
        for k in ("pre","act","post"):
            assert group["reload"]["stages"][k]==group["retain"]["stages"][k]
        for layer,factor in ((1,4),(2,2)):
            n0=group["reload"]["traffic"]; n1=group["retain"]["traffic"]
            assert n0[f"a{layer}"]==factor*n1[f"a{layer}"]
            assert n0[f"b{layer}"]==n1[f"b{layer}"] and n0[f"c{layer}"]==n1[f"c{layer}"]
    summary["status"]="PASS"
    (out/"runs.json").write_text(json.dumps(runs,indent=2)+"\n")
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({k:(v["hits"],v["cycles"]["total"]) for k,v in summary["modes"].items()}))
    if args.exact_reference:
        compare_summary(summary, size)
        print(f"M={size} exact reference MATCH (six modes)")


if __name__=="__main__":
    main()
