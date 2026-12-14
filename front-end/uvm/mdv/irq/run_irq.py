#!/usr/bin/env python3
"""Controlled real-MCU APB W1C vs final ACK. IRQ pin and ISR counted separately."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run import Campaign, ROOT, FE, MODELS, require, digest, EDA
from evidence import hits


def sources():
    return {str(p.relative_to(ROOT)):digest(p) for p in
            (HERE/"run_irq.py",HERE/"timing.sv",HERE/"timing.c")}


def profile(out):
    # Negative control: the run-local RTL variant lets W1C win over DONE.
    # With BAD_PRIORITY absent this is the original assignment.
    name="rtl/gemm/control/r4_control.sv"
    rtl=(FE/name).read_text()
    old="pending <= (pending & ~irq_ack) | {fatal_edge || config_reject, complete};"
    f=(FE/"rtl/compact.f").read_text()
    require(rtl.count(old)==1 and f.count(name)==1,"controller or filelist changed")
    alt="""if ($test$plusargs("BAD_PRIORITY") && complete && irq_ack[0]) begin
                    $display("INJECT ack_wins");
                    pending <= (pending | {fatal_edge || config_reject, complete}) & ~irq_ack;
                end else begin
                    pending <= (pending & ~irq_ack) | {fatal_edge || config_reject, complete};
                end"""
    (out/"r4_control.sv").write_text(rtl.replace(old,alt))
    (out/"compact.f").write_text(f.replace(name,str(out/"r4_control.sv")))
    return {name:digest(out/name) for name in ("r4_control.sv","compact.f")}


def check_edge(log,dat,mode):
    match=re.findall(r"^IRQ_EDGE_PASS enabled=(\d) delta=(-?\d) pin_cycles=(\d+) isr=(\d+) consumed=(\d+)$",log,re.M)
    require(len(match)==1 and log.count("--- UVM Report Summary ---")==1 and "Verilog $finish" in log and
            all(re.findall(rf"^UVM_{sev}\s*:\s*(\d+)\s*$",log,re.M)==["0"] for sev in ("ERROR","FATAL")),
            "bad edge test outcome")
    require(all("[NO_DPI_USED]" in line or "[NO_VISIT_CHECK]" in line or
            re.match(r"^UVM_WARNING\s*:",line) for line in log.splitlines() if line.startswith("UVM_WARNING ")),
            "new UVM warning")
    enabled,delta,pin,isr,consumed=map(int,match[0])
    require(enabled==int(mode>=3) and delta==mode%3-1 and consumed==1 and
            ((not enabled and pin==isr==0) or
             (enabled and delta==1 and pin==1 and isr==0) or
             (enabled and delta!=1 and pin>0 and isr in (1,2))),"unexpected timing or interrupt")
    points=hits(dat.read_text())
    counts={key:points["user","irq_tb.cp_"+key] for key in ("before","same","after","terminal","pin","isr")}
    require([counts[k] for k in ("before","same","after")]==[int(t==delta) for t in (-1,0,1)] and
            counts["terminal"]==1 and counts["pin"]==pin and counts["isr"]==isr,"wrong edge coverage")
    return counts


class IRQ(Campaign):
    def irq(self):
        self.meta["irq_inputs"]=sources()
        self.step("firmware",[sys.executable,"-B","software/sdk/da20261.py","build",
                  "--research-abi",HERE/"timing.c","--out",self.out/"fw"])
        raw,=(self.out/"fw").glob("da20261-build-*/ram.hex")
        words=raw.read_text().splitlines()
        require(len(words)==4096,"image size")
        self.meta["fixtures"]={"firmware.elf":digest(raw.with_name("firmware.elf"))}
        for mode in range(6):
            words[0x3ff0//4]=f"{mode:08x}"
            img=self.out/f"mode-{mode}.hex"
            img.write_text("\n".join(words)+"\n")
            self.meta["fixtures"][img.name]=digest(img)
        self.meta["overlay"]=profile(self.out)
        self.compile("irq_tb",["-DR4_MACRO_SIM","-Wno-fatal","-f",self.out/"compact.f",
            *(ROOT/p for p in MODELS),"uvm/mdv/irq/timing.sv"])
        self.meta["checks"]={}
        for mode in range(6):
            name=f"edge-{mode}"
            dat=self.out/(name+".dat")
            log=self.simulate(name,mode,dat)
            counts=check_edge(log,dat,mode)
            self.meta["commands"][-1].update(hits=counts,coverage_sha256=digest(dat))
            self.meta["checks"][name]=counts
        bad=self.simulate("bad_priority",4,self.out/"bad_priority.dat","[IRQ_PENDING]","+BAD_PRIORITY")
        require("IRQ_EDGE_PASS " not in bad and "INJECT ack_wins" in bad,"wrong injected event")
        require(sources()==self.meta["irq_inputs"],"edge source changed")

    def simulate(self,name,mode,dat,negative=None,*injection):
        return self.step(name,[EDA,self.exe,f"+verilator+seed+{self.args.seed}",
            f"+verilator+coverage+file+{dat}","+IMAGE="+str(self.out/f"mode-{mode}.hex"),
            f"+MODE={mode}",*injection],negative=negative)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=17)
    p.add_argument("--jobs",type=int,choices=[1,2],default=1)
    args=p.parse_args()
    args.layer="irq"
    args.extra_seed=[]
    require(0<args.seed<2**31,"use a fixed nonzero seed")
    IRQ(args).run()
