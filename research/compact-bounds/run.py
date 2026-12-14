"""Run/review system progress obligations and three isolated negative controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
SAVED = ROOT / "evidence/compact/rtl-study/bounds.zip"
CASES = {"link-prove": "abc pdr", "link-cover": "smtbmc yices",
         "global-prove": "smtbmc bitwuzla", "global-cover": "smtbmc bitwuzla",
         "reach": "btor btormc"}
BAD = {
    "no-grant": ("link", "r4_fabric.sv", "d_ready = rst_n && dma_credit",
                 "d_ready = 1'b0 && dma_credit", "assert(fire && dut.dma_held);"),
    "stuck-credit": ("global", "r4_reader.sv", "state<=GATHER;\n                end\n                GATHER:",
                     "state<=CREDIT;\n                end\n                GATHER:", "assert(rank<$past(rank));"),
    "stuck-read": ("global", "r4_core.sv", "state<=ISSUE;", "state<=READ_WORDS;", "assert(s==ISSUE);")
}


def check(ok, msg):
    if not ok:
        raise ValueError("Bounds: " + msg)


def sha(data):
    return sha256(data).hexdigest()


def sources(top):
    cfg = (BASE / (top + ".sby")).read_text()
    return [(BASE / name).resolve() for name in cfg.split("[files]\n")[1].splitlines()]


def inputs():
    files = {Path(__file__).resolve(), ROOT/"tools/eda", ROOT/"front-end/rtl/compact.f"}
    for top in ("link", "global", "reach"):
        files.update(sources(top))
        files.add(BASE / (top+".sby"))
    return {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in sorted(files)}


def mutated(case):
    top, name, old, new, _ = BAD[case]
    data = {f.name: f.read_text() for f in sources(top)}
    check(data[name].count(old)==1, case+" edit")
    data[name] = data[name].replace(old, new)
    header = (BASE / (top+".sby")).read_text().split("[files]\n")[0]
    if top=="link":
        header = header.replace("prove: mode prove", "prove: mode bmc\nprove: depth 18")
        header = header.replace("abc pdr", "smtbmc yices")
    data["test.sby"] = header+"[files]\n"+"\n".join(data)+"\n"
    return data


def inspect(name, raw, code):
    log = raw.decode()
    if name in BAD:
        top, _, _, _, assertion = BAD[name]
        lines = (BASE / (top+".sv")).read_text().splitlines()
        targets = [i for i,line in enumerate(lines,1) if assertion in line]
        failures = re.findall(r"Assert failed in [^:]+: "+top+r"\.sv:(\d+)\.", log)
        check(code==2 and "BMC failed!" in log and log.count("DONE (FAIL, rc=2)")==1
              and len(targets)==1 and str(targets[0]) in failures, name+" intended assertion")
        return
    check(code==0 and log.count("DONE (PASS, rc=0)")==1 and
          "("+CASES[name]+") returned pass" in log.lower(), name+" result")
    if name=="reach":
        check("bad state property 0 reachable at bound k = 45 SATISFIABLE" in log, "reach")
    elif name.endswith("cover"):
        top = name.split("-")[0]
        hits = re.findall(r"Reached cover statement .*? at [^:]+: "+top+r"\.sv:(\d+)\.", log)
        lines = (BASE / (top+".sv")).read_text().splitlines()
        expected = [i for i,line in enumerate(lines,1) if "cover(" in line]
        check(sorted(map(int,hits))==expected and len(hits)==(8 if top=="link" else 14), name+" coverage")
    elif name=="global-prove":
        check("Checking assertions in step 2.." in log, "one-step obligation missing")


def structure(il):
    text=il.decode()
    check(text.count("attribute \\init ")==1 and re.search(
          r'attribute \\init 1.0\s+attribute \\hdlname "fresh"',text), "initial state")
    check(text.count("cell $anyseq ")==2 and "assume" not in text and
          all(re.search(r"cell \$anyseq [^\n]+cutpoint[^\n]+\n[^\n]+\n[^\n]+dut\.core\."+n+r"\b",text)
              for n in ("required","overflow_lane")), "cutpoints")


def verify(path):
    with ZipFile(path) as z:
        info=json.loads(z.read("manifest.json"))
        check(info["inputs"]==inputs(), "input drift")
        check(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()) and
              set(z.namelist())==set(info["files"])|{"manifest.json"}, "inventory")
        check(set(info["exit"])==set(CASES)|set(BAD), "tasks")
        for fn,h in info["files"].items():
            check(sha(z.read(fn))==h, fn)
        for name,code in info["exit"].items():
            inspect(name,z.read(name+".log"),code)
            if name in BAD:
                check(info["mutants"][name]=={k:sha(v.encode()) for k,v in mutated(name).items()},name+" design")
            if name.endswith("prove"):
                continue
            witnesses=[p for p in z.namelist() if p.startswith(name+"/") and p.endswith(".vcd")]
            check(witnesses and all(b"$enddefinitions" in z.read(p) for p in witnesses), name+" traces")
            if name.endswith("cover"):
                report=z.read(name+"/PASS").decode()
                check({Path(p).name for p in witnesses}==set(re.findall(r"engine_0/(trace\d*.vcd)", report)),
                      name+" cover files")
        structure(z.read("global-prove/design.il"))
    print("System progress: PDR, 1-step obligations, 8+14 covers, reset to SUCCESS, 3 mutations")


def execute(out, name):
    folder=out/name
    cwd=BASE
    if name in BAD:
        cwd=out/(name+"-src")
        cwd.mkdir()
        for k,v in mutated(name).items():
            (cwd/k).write_text(v)
        args=["test.sby","prove"]
        top=BAD[name][0]
    else:
        top,_,task=name.partition("-")
        args=[top+".sby"]+([task] if task else [])
    proc=subprocess.run([ROOT/"tools/eda","sby","-d",folder,*args],cwd=cwd,
                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/(name+".log")).write_bytes(proc.stdout)
    inspect(name,proc.stdout,proc.returncode)
    for path in sources(top):
        src=cwd/path.name if name in BAD else path
        check((folder/"src"/path.name).read_bytes()==src.read_bytes(), "SBY source "+str(path))
    print(name,proc.returncode,flush=True)
    return name,proc.returncode


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    data={"inputs":inputs(), "mutants":{k:{n:sha(v.encode()) for n,v in mutated(k).items()} for k in BAD}}
    with ThreadPoolExecutor(max_workers=2) as pool:
        data["exit"]=dict(pool.map(lambda k:execute(out,k), [*CASES,*BAD]))
    check(data["inputs"]==inputs(),"sources changed")
    files={}
    for name in data["exit"]:
        folder=out/name
        files[name+".log"]=out/(name+".log")
        for p in [folder/"config.sby",folder/"status",folder/("FAIL" if name in BAD else "PASS"),
                  *sorted((folder/"engine_0").glob("trace*.vcd"))]:
            files[name+"/"+p.name]=p
    files["global-prove/design.il"]=out/"global-prove/model/design.il"
    data["files"]={n:sha(p.read_bytes()) for n,p in files.items()}
    with ZipFile(out/"bounds.zip","x",ZIP_DEFLATED) as z:
        for n,p in files.items():
            z.write(p,n)
        z.writestr("manifest.json",json.dumps(data,indent=2))
    verify(out/"bounds.zip")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",type=Path)
    args=cli.parse_args()
    if args.run:
        run(args.run.resolve())
    else:
        verify(SAVED)
