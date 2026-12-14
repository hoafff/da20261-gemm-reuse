"""Rebuild paired SoC runs, or re-score recorded traces from the UCI fixture offline."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import fsum, sqrt
from pathlib import Path
import re
import struct
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FE = ROOT / "front-end"
EV = ROOT / "evidence/compact/rtl-study/digits"
PROTO = json.loads((HERE / "protocol.json").read_text())
MODELS = ["vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
          "vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v"]


def check(ok, message):
    if not ok:
        raise ValueError("Digits: " + str(message))


def digest(blob):
    return sha256(blob).hexdigest()


def inputs():
    names = [*MODELS, "front-end/rtl/compact.f", "front-end/rtl/compact/r4_a_pack.svh",
             "front-end/rtl/mcu/defines/riscv_core_defines.vh", "front-end/dv/tb/compact_boot.svh",
             "tools/eda", "research/compact-digits/classify.c", "research/compact-digits/run.py",
             "research/compact-digits/tb_digits.sv", "research/compact-digits/protocol.json"]
    names.extend("front-end/"+p for p in (FE/"rtl/compact.f").read_text().splitlines() if p.startswith("rtl/"))
    names.extend(str(p.relative_to(ROOT)) for p in (ROOT/"software/sdk").rglob("*")
                 if p.is_file() and p.suffix in (".c",".h",".S",".ld",".py"))
    return {p:digest((ROOT/p).read_bytes()) for p in sorted(names)}


def dataset():
    data = gzip.decompress((EV/"mfeat-fou.gz").read_bytes())
    check(digest(data) == PROTO["mfeat-fou_sha256"], "UCI source")
    rows = [list(map(float,line.split())) for line in data.splitlines()]
    check(len(rows)==2000 and all(len(r)==76 for r in rows), "Fourier dimensions")
    train = [x for i,x in enumerate(rows) if i%200 < 150]
    mu = [fsum(c)/1500 for c in zip(*train)]
    sd = [sqrt(fsum((x-u)**2 for x in c)/1500) for c,u in zip(zip(*train),mu)]
    def quant(r):
        return [max(-127,min(127,round(24*(x-u)/s))) for x,u,s in zip(r,mu,sd,strict=True)]
    q = list(map(quant,train))
    weights = [[round(sum(c)/150) for c in zip(*q[i:i+150])] for i in range(0,1500,150)]
    test = []
    for position in range(150,200):
        for y in range(10):
            x = quant(rows[200*y+position])
            # Distance oracle uses neither the firmware formula nor its norm table.
            distance = [sum((v-w)**2 for v,w in zip(x,c)) for c in weights]
            label = min(range(10),key=distance.__getitem__)
            dot = [sum(v*w for v,w in zip(x,c)) for c in weights]
            test.append((x,dot,label,y))
    return weights,test


def hexdata(raw):
    return "".join(f"{word:08x}\n" for word, in struct.iter_unpack("<I",raw)).encode()


def fixture(fw,weights,test,irq):
    image = bytearray(16384)
    check(0<len(fw)<=0xb00,"code")
    image[:len(fw)] = fw
    struct.pack_into("<4I",image,0xf80,len(test),10,76,irq)
    image[0x1000:0x1000+76*len(test)] = bytes(v&255 for x,_,_,_ in test for v in x)
    image[0x2000:0x2000+760] = bytes(v&255 for col in zip(*weights) for v in col)
    struct.pack_into("<10I",image,0x2400,*(sum(w*w for w in c) for c in weights))
    expected = [v for _,d,_,_ in test for v in d]+[y for _,_,y,_ in test]
    return hexdata(image),hexdata(struct.pack(f"<{len(expected)}i",*expected))


def split_policy():
    text = (FE/"rtl/compact/r4_a_pack.svh").read_text()
    check(text.count("{rows,4'b0000}")==1,"packing control")
    text = text[:text.index("    case (rows)")] + "    a_strip_fits = depth <= 16'd64 || rows <= 4'd4;\n" + text[text.index("endfunction"):]
    return text.replace("{rows,4'b0000}", "8'd64")


def build(out,mode,record):
    folder = out/mode
    folder.mkdir()
    args = ["-f","rtl/compact.f"]
    if mode == "split":
        (folder/"r4_a_pack.svh").write_text(split_policy())
        args = (FE/"rtl/compact.f").read_text().splitlines()
        args[0] = "+incdir+"+str(folder)
        for name in ("r4_core.sv","r4_reader.sv"):
            line = "rtl/compact/"+name
            source = (FE/line).read_text()
            check(source.count('include "r4_a_pack.svh"')==1, "include path")
            path = folder/name
            path.write_text(source.replace('include "r4_a_pack.svh"',f'include "{folder}/r4_a_pack.svh"'))
            args[args.index(line)] = str(path)
    cmd = [str(ROOT/"tools/eda"),"verilator","--binary","--timing","--assert","-j","2",
           "--top-module","tb_digits","-Wno-fatal","-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=",
           "--Mdir",str(folder/"obj"),"--timescale","1ns/1ps","-Idv/tb","-DR4_MACRO_SIM",*args,
           *["../"+p for p in MODELS],str(HERE/"tb_digits.sv")]
    record[mode] = cmd
    with (folder/"build.log").open("wb") as log:
        subprocess.run(cmd,cwd=FE,stdout=log,stderr=subprocess.STDOUT,check=True)
    return folder/"obj/Vtb_digits"


def traffic(m,compact):
    # K=76, starts and both K segments word-aligned. Each B frame
    # has width 8 or 2 and stride 10. Count distinct words per frame.
    a = sum(19*r*(1 if r<=(6 if compact else 4) else 2)
            for r in (min(8,m-u) for u in range(0,m,8)))
    b = sum(len({(10*i+j)//4 for i in range(t,min(t+64,76)) for j in range(v,min(v+8,10))})
            for t in (0,64) for v in (0,8))*((m+7)//8)
    return a,b,10*m


def assess(records,fw):
    weights, test = dataset()
    summary = {"correct":sum(pred==y for _,_,pred,y in test),"samples":len(test),
               "predictions_sha256":digest(bytes(x[2] for x in test)),"runs":[]}
    rows = iter(records)
    for batch in PROTO["batches"]:
        for irq,policy in enumerate(PROTO["modes"]):
            totals = [Counter(),Counter()]
            extra = count = 0
            for start in range(0,len(test),batch):
                count += 1
                subset=test[start:start+batch]
                image,gold = fixture(fw,weights,subset,irq)
                m=len(subset)
                extra += int((m-1)%8+1 in (5,6))
                for i,mode in enumerate(("split","compact")):
                    row=next(rows,None)
                    check(row and [row[k] for k in ("batch","policy","first","mode","ram","oracle")]
                          ==[batch,policy,start,mode,digest(image),digest(gold)], "pair/fixture")
                    pattern = (r"DIGITS rows=(\d+) irq=(\d+) A=(\d+) B=(\d+) C=(\d+) "
                               r"job=(\d+) app=(\d+) boot=(\d+) gap=(\d+)")
                    match = re.fullmatch(pattern,row["log"])
                    check(match, "completion record")
                    values = list(map(int,match.groups()))
                    check(values[:5]==[m,irq,*traffic(m,i==1)],"DMA "+str(values))
                    job,app,boot,gap=values[5:]
                    check(0<gap<=48 and gap<job<app<boot,"timing")
                    totals[i].update(dict(zip(("A","B","C","job","app","boot"),values[2:8])))
                    if not i:
                        before=values
                    elif before[2]==values[2]:
                        check(values==before,"negative control changed")
            split,compact=totals
            check(split["C"]==compact["C"]==5000 and split["B"]==compact["B"],"oracle word count")
            summary["runs"].append(dict(batch=batch,policy=policy,jobs=count,eligible=extra,
                                        split=dict(split),compact=dict(compact)))
    check(next(rows,None) is None,"extra record")
    return summary


def review(folder):
    with ZipFile(folder/"runs.zip") as z:
        check(z.testzip() is None,"archive")
        meta=json.loads(z.read("meta.json"))
        check(meta["inputs"]==inputs() and z.read("split/r4_a_pack.svh").decode()==split_policy(), "design drift")
        fw=z.read("firmware.bin")
        info=json.loads(z.read("manifest.json"))["firmware"]
        check(digest(fw)==meta["firmware"] and len(fw)==info["image_bytes"]
              and digest(z.read("firmware.elf"))==info["elf_sha256"]
              and digest(hexdata(fw.ljust(4096,bytes(1))+bytes([165])*12288))==info["ram_hex_sha256"], "firmware")
        check(digest(z.read("jobs.jsonl")) == meta["records"], "job history")
        for name in ("split","compact"):
            for kind in ("DOT","LABEL"):
                check(f"DIGIT_{kind} index=0" in z.read(f"{name}/{kind}.log").decode(),"negative "+kind)
        records=[json.loads(line) for line in z.read("jobs.jsonl").splitlines()]
        result=assess(records,fw)
        check(result==json.loads((folder/"result.json").read_text()),"summary")
        print("UCI Fourier",len(records),"SoC boots",result["correct"],"correct out of 500 per schedule")
        return result


def run(out,smoke):
    out.mkdir(parents=True,exist_ok=False)
    weights,test=dataset()
    meta={"inputs":inputs(),"verilator":subprocess.check_output([ROOT/"tools/eda","verilator","--version"],text=True).strip(),
          "git":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"python":sys.version}
    subprocess.run([sys.executable,"-B",ROOT/"software/sdk/da20261.py","build","--research-abi",HERE/"classify.c","--out",out/"fw"],cwd=ROOT,check=True)
    directory,=(out/"fw").glob("da20261-build-*")
    fw=(directory/"firmware.bin").read_bytes()
    meta["firmware"]=digest(fw)
    exes = {name:build(out,name,meta) for name in ("split","compact")}
    def sim(variant,ram,expected,negative=None):
        (out/"ram.hex").write_bytes(ram)
        (out/"gold.hex").write_bytes(expected)
        proc=subprocess.run([exes[variant],"+IMAGE=ram.hex","+GOLD=gold.hex"],cwd=out,
                            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
        if negative:
            (out/variant/(negative+".log")).write_text(proc.stdout)
            errors=[s for s in proc.stdout.splitlines() if "%Fatal" in s or "%Error" in s]
            check(proc.returncode==1 and errors and errors[0].endswith("DIGIT_"+negative+" index=0")
                  and "DIGITS " not in proc.stdout,proc.stdout[:550])
            return
        lines=[s for s in proc.stdout.splitlines() if s.startswith("DIGITS ")]
        check(proc.returncode==0 and len(lines)==1,proc.stdout[:550])
        return lines[0]
    ram,gold=fixture(fw,weights,test[:6],0)
    for name in exes:
        for kind,index in (("DOT",0),("LABEL",60)):
            wrong=gold.splitlines(keepends=True)
            wrong[index]=b"7fffffff\n"
            sim(name,ram,b"".join(wrong),kind)
    with (out/"jobs.jsonl").open("w") as log:
        for batch in ([6,8] if smoke else PROTO["batches"]):
            for irq,policy in enumerate(PROTO["modes"]):
                for start in range(0,12 if smoke else len(test),batch):
                    subset=test[start:start+batch]
                    ram,gold=fixture(fw,weights,subset,irq)
                    for variant in exes:
                        line=sim(variant,ram,gold)
                        if smoke:
                            print(variant,line,flush=True)
                        log.write(json.dumps(dict(batch=batch,policy=policy,first=start,mode=variant,ram=digest(ram),
                                                  oracle=digest(gold),log=line))+"\n")
                log.flush()
                print(batch,policy,flush=True)
    if smoke:
        return
    check(meta["inputs"]==inputs(),"inputs changed")
    result=assess([json.loads(line) for line in (out/"jobs.jsonl").read_text().splitlines()],fw)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    meta["records"] = digest((out/"jobs.jsonl").read_bytes())
    with ZipFile(out/"runs.zip","x",ZIP_DEFLATED) as z:
        z.writestr("meta.json",json.dumps(meta,indent=2))
        for f in ("firmware.elf","firmware.bin","manifest.json"):
            z.write(directory/f,f)
        for f in ("jobs.jsonl","split/r4_a_pack.svh",*(m+"/"+k+".log" for m in exes for k in ("DOT","LABEL","build"))):
            z.write(out/f,f)
    review(out)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",type=Path)
    cli.add_argument("--smoke",action="store_true")
    args=cli.parse_args()
    if args.run:
        run(args.run.resolve(),args.smoke)
    else:
        review(EV)
