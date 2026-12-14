#!/usr/bin/env python3
"""E1 firmware recovery proof points; independent of the matrix campaign."""
import argparse
from pathlib import Path
import random
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run import Campaign, ROOT, MODELS, EDA, require, digest
from evidence import hits
from oracle import expected


def fixture(raw, out, seed):
    memory = bytearray(b"".join(struct.pack("<I", int(s,16)) for s in raw.read_text().splitlines()))
    require(len(memory)==16384, "bad firmware image")
    memory[0x1000:0x3ff0] = random.Random(seed).randbytes(0x2ff0)
    memory[0x3ff0:0x3ff4] = bytes(4)
    (out/"image.hex").write_text("".join(f"{word:08x}\n" for word, in struct.iter_unpack("<I",memory)))
    with (out/"warm.txt").open("x") as f:
        for m,n,k,offset in [(8,9,4,0),(7,9,73,0x800)]:
            # Supply the same oracle with logical A/B arrays from the
            # relocated descriptor. Compare physical addresses separately.
            logical=memory.copy()
            for base in (0x1000,0x2000):
                logical[base:base+0x800]=memory[base+offset:base+offset+0x800]
            reads,_,writes=expected(logical,m,n,k)
            print(len(reads),len(writes),file=f)
            for addr,word in reads:
                print(f"{addr+offset:x} {word:x}",file=f)
            for index,word,ack in writes:
                print(f"{0x3000+offset+4*index:x} {word:x} {ack}",file=f)


def directed_sources():
    return {str(p.relative_to(ROOT)):digest(p)
            for p in (HERE/"run_recovery.py",HERE/"reboot.c",HERE/"recovery.sv")}


# Old job = 8x9x4. Index 64 is the first word of panel 1, not address C+4*64.
# A held write can leave 64 or 65 changed words with just one panel committed.
CASES = [
    (1,"final_error",72,1,("final_fault","halt","isr")),
    (2,"held_drain",65,1,("held","drain","late_response","halt","isr","fatal_hold")),
    (3,"cut_debt",65,1,("held","drain","cut_debt")),
    (4,"cut_hold",64,1,("held","drain","cut_hold")),
    (5,"final_wait",72,2,("last_stall","isr")),
    (6,"read_a_restart",0,0,("read_fault","halt","isr")),
    (7,"read_b_restart",0,0,("read_fault","halt","isr")),
]


class Recovery(Campaign):
    def recovery(self):
        self.meta["directed_inputs"]=directed_sources()
        self.step("firmware",[sys.executable,"-B","software/sdk/da20261.py","build",
                  "--research-abi",HERE/"reboot.c","--out",self.out/"fw"])
        raw,=(self.out/"fw").glob("da20261-build-*/ram.hex")
        fixture(raw,self.out,self.args.seed)
        self.meta["fixtures"]={p.name:digest(p) for p in
                (raw.with_name("firmware.elf"),self.out/"image.hex",self.out/"warm.txt")}
        self.compile("warm_tb",["-DR4_MACRO_SIM","-Wno-fatal","-f","rtl/compact.f",
            *(ROOT/p for p in MODELS),"uvm/mdv/recovery/recovery.sv"])
        self.meta["checks"]={}
        for case,name,words,panels,required in CASES:
            dat=self.out/(name+".dat")
            log=self.simulate(name,case,dat)
            require(log.count("--- UVM Report Summary ---")==1 and "Verilog $finish" in log and
                    all(re.findall(rf"^UVM_{sev}\s*:\s*(\d+)\s*$",log,re.M)==["0"] for sev in ("ERROR","FATAL")),
                    f"bad UVM summary {name}")
            require(all("[NO_DPI_USED]" in line or "[NO_VISIT_CHECK]" in line or
                        re.match(r"^UVM_WARNING\s*:",line) for line in log.splitlines()
                        if line.startswith("UVM_WARNING ")),"new UVM warning")
            expected_line=f"WARM_PASS case={case} old_writes={words} old_panels={panels} new_writes=63 new_reads=63"
            require(log.count(expected_line)==1 and log.count("RAM_PRESERVED words=4096")==1,
                    f"incomplete case {name}")
            points=hits(dat.read_text())
            counts={cp:points.get(("user","warm_tb.cp_"+cp),0) for cp in
                    (*required,"recovery","new_done")}
            require(all(v>0 for v in counts.values()),f"warm coverage {name} {counts}")
            self.meta["commands"][-1].update(hits=counts,coverage_sha256=digest(dat))
            self.meta["checks"][name]=expected_line
        self.simulate("early_complete",5,self.out/"early_complete.dat","[EARLY_COMPLETE]","+BAD_COMPLETE")
        self.simulate("stale_replay",3,self.out/"stale_replay.dat","[WARM_STALE]","+BAD_REPLAY")
        self.simulate("stale_response",3,self.out/"stale_response.dat","[WARM_OWNER]","+BAD_RESPONSE")
        require(directed_sources()==self.meta["directed_inputs"],"directed sources changed during test")

    def simulate(self,name,case,dat,negative=None,*injection):
        log=self.step(name,[EDA,self.exe,f"+verilator+seed+{self.args.seed}",
            f"+verilator+coverage+file+{dat}","+IMAGE="+str(self.out/"image.hex"),
            "+PLAN="+str(self.out/"warm.txt"),f"+CASE={case}",*injection],negative=negative)
        if negative:
            require("WARM_PASS " not in log,"contradictory recovery success")
        return log


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=17)
    p.add_argument("--jobs",type=int,choices=[1,2],default=1)
    args=p.parse_args()
    args.layer="recovery"
    args.extra_seed=[]
    require(0<args.seed<2**31,"use a fixed nonzero seed")
    Recovery(args).run()
