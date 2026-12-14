#!/usr/bin/env python3
"""1,408 real-firmware UVM jobs. One binary and ELF; eight independent M shards."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
from pathlib import Path
import random
import re
import struct
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run import Campaign, ROOT, MODELS, require, digest
from evidence import hits
from oracle import expected

NS=(8,9,16,32)
KS=(63,64,65,73,74,85,86,102,103,127,128)
MS=range(9,17)


def sources():
    return {str(p.relative_to(ROOT)):digest(p) for p in
            (HERE/"run_full.py",HERE/"matrix.c",HERE/"panel_seq.svh",HERE/"inject.svh")}


def profile(out):
    # Reuse the monitor, reference checker and DUT. Generate the two testbench
    # variants locally, with hashable copies. No change to any RTL/firmware file.
    pkg=(HERE.parent/"dot_pkg.sv").read_text()
    start=pkg.index("  // Firmware owns")
    end=pkg.index("  class tile_scoreboard",start)
    pkg=pkg[:start]+(HERE/"panel_seq.svh").read_text()+"\n"+pkg[end:]
    old="stalls_r<2 || stalls_w<2"
    require(pkg.count(old)==1,"incompatible smoke policy")
    pkg=pkg.replace(old,"stalls_w<3*panels")
    tb=(HERE.parent/"dot_tb.sv").read_text()
    old="!dut.rst_n || dut.halt || dut.fatal_edge"
    require(tb.count(old)==1 and tb.count("endmodule")==1,"incompatible integrated fixture")
    tb=tb.replace(old,"!dut.rst_n || dut.native_cancel")
    tb=tb.replace("endmodule",(HERE/"inject.svh").read_text()+"\nendmodule")
    for name,contents in (("dot_pkg.sv",pkg),("dot_tb.sv",tb)):
        (out/name).write_text(contents)
    return {name:digest(out/name) for name in ("dot_pkg.sv","dot_tb.sv")}


def fixture(out,raw,m,seed):
    image=bytearray(b"".join(struct.pack("<I",int(s,16)) for s in raw.read_text().splitlines()))
    require(len(image)==16384,"bad firmware image")
    image[0x1000:0x3000]=random.Random(seed).randbytes(8192)
    image[0x3ff0:0x3ff4]=struct.pack("<I",m)
    (out/"image.hex").write_text("".join(f"{w:08x}\n" for w, in struct.iter_unpack("<I",image)))
    rows=[]
    a_count=b_count=0
    with (out/"oracle.txt").open("x") as f:
        print(176,file=f)
        for n in NS:
            for k in KS:
                reads,inputs,writes=expected(image,m,n,k)
                require(max(len(reads),len(inputs))<=8192 and len(writes)==m*n,"fixture capacity")
                a_count+=4*sum(a<0x2000 for a,_ in reads)
                b_count+=4*sum(a>=0x2000 for a,_ in reads)
                body="".join(" ".join(f"{v:x}" for v in rec)+"\n"
                             for group in (reads,inputs,writes) for rec in group)
                for irq in (0,1,0,1):
                    print(m,n,k,irq,len(reads),len(inputs),file=f)
                    f.write(body)
                    rows.append((m,n,k,irq,len(reads),len(inputs),len(writes),sum(w[2] for w in writes)))
    require(len(rows)==176,"shard coverage plan")
    return rows,(a_count,b_count)


def check(log,dat,planned,ab):
    jobs=[tuple(map(int,line.split()[1:])) for line in log.splitlines() if line.startswith("JOB ")]
    require([j[:8] for j in jobs]==planned and len(jobs)==176 and
            all(len(j)==10 and (i%4<2 or j[9]>=3*j[7]) for i,j in enumerate(jobs)),
            "descriptor, mode, traffic, C count, ACK or wait mismatch")
    delays=[tuple(map(int,rec)) for rec in re.findall(
        r"^DELAYED job=(\d+) panels=(\d+) cycles=(\d+)$",log,re.M)]
    require(delays==[(i+1,j[7],3*j[7]) for i,j in enumerate(jobs) if i%4>=2],
            "missing panel-specific grant delay")
    points=hits(dat.read_text())
    require(points.get(("user","dot_tb.cp_panel_delay"))==1188 and
            points.get(("user","dot_tb.cp_complete"))==176 and
            points.get(("user","dot_tb.cp_int_taken"))==88 and
            log.count("INTEGRATED_PASS jobs=176 irqs=88")==1,
            "actual delay, completion or IRQ coverage mismatch")
    counts={name:sum(j[i] for j in jobs) for i,name in
            enumerate(("reads","inputs","writes","panels","stall_read","stall_write"),4)}
    require(counts["reads"]==sum(ab),"A/B totals")
    return dict(jobs=176,shapes=44,irqs=88,delayed_panels=396,forced_cycles=1188,
                a_words=ab[0],b_words=ab[1],**counts)


class Full(Campaign):
    def shard(self,m):
        # One writer per shard; the parent manifest is updated only by the main thread.
        child=copy.copy(self)
        child.out=self.out/f"m{m}"
        child.out.mkdir()
        child.meta={"status":"OPEN","commands":[],"m":m,"seed":self.args.seed}
        child.save()
        try:
            rows,ab=fixture(child.out,self.raw,m,self.args.seed)
            args=["+IMAGE="+str(child.out/"image.hex"),"+ORACLE="+str(child.out/"oracle.txt")]
            child.meta["fixtures"]={p.name:digest(p) for p in (child.out/"image.hex",child.out/"oracle.txt")}
            if m==9:
                for flag,marker in [("BAD_REGION","DMA_READ_ORDER"),("BAD_ACK64","DMA_ACK"),
                                    ("BAD_DATA64","DMA_WRITE_DATA")]:
                    child.sim(flag.lower(),[*args,"+"+flag],f"[{marker}]")
            log=child.sim(f"matrix-{m}",args)
            child.meta["checks"]=check(log,child.out/f"matrix-{m}.dat",rows,ab)
            child.meta["status"]="PASS"
        except BaseException as ex:
            child.meta.update(status="FAILED",reason=str(ex))
            raise
        finally:
            child.save()
        print(f"SHARD_PASS M={m} jobs=176",flush=True)
        return child.meta["checks"],digest(child.out/"result.json")

    def full(self):
        self.meta["full_inputs"]=sources()
        self.step("firmware",[sys.executable,"-B","software/sdk/da20261.py","build",
                  "--research-abi",HERE/"matrix.c","--out",self.out/"fw"])
        self.raw,=(self.out/"fw").glob("da20261-build-*/ram.hex")
        self.meta["elf_sha256"]=digest(self.raw.with_name("firmware.elf"))
        self.meta["testbench_variant"]=profile(self.out)
        self.compile("dot_tb",["-DR4_MACRO_SIM","-Wno-fatal","-f","rtl/compact.f",
                *(ROOT/p for p in MODELS),"uvm/dot/dot_bus.sv",self.out/"dot_pkg.sv",self.out/"dot_tb.sv"])
        self.meta["shards"]={}
        totals={}
        # Run M9 and all three checker mutations first. Fail fast before launching others.
        self.record(9,self.shard(9),totals)
        with ThreadPoolExecutor(max_workers=self.args.parallel) as pool:
            for m,res in zip(range(10,17),pool.map(self.shard,range(10,17))):
                self.record(m,res,totals)
        require(all(totals[key]==value for key,value in {
            "shapes":352,"jobs":1408,"irqs":704,"panels":6336,"writes":286000,
            "delayed_panels":3168,"forced_cycles":9504}.items()),"full matrix totals")
        require(sources()==self.meta["full_inputs"],"full sources changed")
        self.meta["checks"]=totals

    def record(self,m,result,totals):
        counts,sha=result
        for key,n in counts.items():
            totals[key]=totals.get(key,0)+n
        self.meta["shards"][m]=sha
        self.save()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=17)
    p.add_argument("--jobs",type=int,choices=(1,2),default=1)
    p.add_argument("--parallel",type=int,choices=(1,2),default=1)
    args=p.parse_args()
    args.layer="full"
    args.extra_seed=[]
    require(0<args.seed<2**31,"use a fixed nonzero seed")
    Full(args).run()
