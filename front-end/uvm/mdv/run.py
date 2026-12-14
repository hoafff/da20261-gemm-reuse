#!/usr/bin/env python3
"""Offline DA20261 UVM campaign. Always writes to a new run directory."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tarfile
import time

HERE = Path(__file__).resolve().parent
UV = HERE.parent
FE = UV.parent
ROOT = FE.parent
EDA = ROOT / "tools/eda"
MODELS = ["vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
          "vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v"]
sys.path.insert(0, str(UV))
UNIT_FILES=["rtl/common/rv_fifo.sv","rtl/compact/r4_core.sv","rtl/gemm/compute/r4_dot4.sv",
            "rtl/sky130/r4_operand_sram.sv","rtl/gemm/dma/issuer/r4_issuer.sv"]
from fetch_uvm import ARCHIVE, ACCELLERA
from evidence import ctrl_gate, soc_gate, expected_failure, hits
import oracle


def require(condition, why):
    if not condition:
        raise RuntimeError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(layer):
    sources = [ROOT / "tools/eda", ARCHIVE, HERE / "run.py", HERE / "fetch_uvm.py", HERE / "evidence.py"]
    if layer == "ctrl":
        sources += [*sorted((UV / "ctrl").glob("*.sv*")), UV / "gen_csr.py",
                    FE / "rtl/gemm/control/r4_control.sv", ROOT / "report/vplan/compact-csr.csv"]
    elif layer=="units":
        sources += [HERE / "units.sv", HERE / "units_model.py", HERE / "shapes.h", HERE / "oracle.py",
                    ROOT / MODELS[0], FE / "rtl/compact/r4_a_pack.svh",
                    *(FE / p for p in UNIT_FILES)]
    else:
        sources += [*(p for p in sorted(HERE.glob("*.sv*")) if p.name!="units.sv"), HERE / "jobs.c", HERE / "shapes.h", HERE / "oracle.py", FE / "rtl/compact.f",
                    FE / "dv/tb/compact_boot.svh", FE / "rtl/compact/r4_a_pack.svh",
                    *(ROOT / p for p in MODELS),
                    *(FE / line for line in (FE / "rtl/compact.f").read_text().splitlines()
                      if line and not line.startswith("+")),
                    *sorted((FE / "rtl/mcu/defines").glob("*.vh")),
                    *sorted(p for p in (ROOT / "software/sdk").rglob("*")
                            if p.suffix in {".c",".h",".S",".py",".ld"})]
    return {str(p.relative_to(ROOT)): digest(p) for p in sources}


class Campaign:
    def __init__(self, args):
        self.args = args
        self.out = args.out.resolve()
        require(ARCHIVE.is_file(), "missing UVM source; run front-end/uvm/mdv/fetch_uvm.py first")
        if args.layer == "ctrl":
            expected = ("apb_agent.svh", "apb_if.sv", "boundaries.svh", "ctrl_pkg.sv",
                        "predictor.svh", "ral.svh", "tb.sv", "test.svh")
            require((UV/"gen_csr.py").is_file() and all((UV/"ctrl"/p).is_file() for p in expected),
                    "missing controller sources or gen_csr.py")
        self.out.mkdir(parents=True, exist_ok=False)
        self.uvm = self.out / "1800.2-2020.3.2/src"
        self.meta = {"status": "OPEN", "commands": [], "seed": args.seed,
                     "extra_seeds": args.extra_seed, "jobs": args.jobs, "layer": args.layer,
                     "inputs": snapshot(args.layer),
                     "git": sp.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                     "invocation": sys.argv, "started_utc": time.strftime("%FT%TZ",time.gmtime())}
        self.save()

    def save(self):
        (self.out / "result.json").write_text(json.dumps(self.meta,indent=2)+"\n")

    def step(self, name, commands, cwd=ROOT, negative=None):
        path = self.out / (name + ".log")
        cmd = list(map(str,commands))
        print("RUN", name, flush=True)
        record = dict(name=name, cwd=str(cwd), argv=cmd, expected_fatal=negative)
        self.meta["commands"].append(record)
        self.save()
        t0 = time.monotonic()
        with path.open("x") as f:
            result = sp.run(cmd, cwd=cwd, stdout=f, stderr=sp.STDOUT,timeout=1800)
        record.update(seconds=round(time.monotonic()-t0,3), rc=result.returncode, sha256=digest(path))
        self.save()
        log = path.read_text(errors="replace")
        if negative:
            expected_failure(log,result.returncode,negative)
            print("CAUGHT", negative, flush=True)
        else:
            require(result.returncode == 0, f"failed: {path}\n{log[-1300:]}")
        return log

    def compile(self, top, files):
        output = self.step("build", [EDA, "verilator", "--binary", "--timing", "--assert", "--coverage-user",
                  "--timescale", "1ns/1ps", "--top-module", top, "-j", str(self.args.jobs),
                  "--output-groups", "18", "-DUVM_NO_DPI", "-I" + str(self.uvm),
                  "-I" + str(self.out), "-Iuvm/ctrl", "-Iuvm/mdv", "-Idv/tb",
                  self.uvm / "uvm_pkg.sv", *files, "--Mdir", self.out / "obj",
                  "-MAKEFLAGS", "OPT_FAST=-O0 OPT_SLOW=-O0 OBJCACHE="], FE)
        # Release only temporary compiler caches created by this invocation.
        for cache in (self.out / "obj").glob("V"+top+"__pch.h.*.gch"):
            cache.unlink()
        warnings = [s for s in output.splitlines() if s.startswith("%Warning")]
        require(all(re.match(r"^%Warning-WIDTHEXPAND: rtl/common/rv_fifo\.sv:(18|26|28):",s)
                    for s in warnings), "unexpected build warning")
        self.meta["warnings"] = warnings
        self.exe = self.out / "obj" / ("V" + top)
        self.meta["executable_sha256"] = digest(self.exe)

    def sim(self, name, plusargs, negative=None):
        coverage = self.out / (name+".dat")
        log = self.step(name, [EDA, self.exe, f"+verilator+seed+{self.args.seed}",
                              f"+verilator+coverage+file+{coverage}", *plusargs], negative=negative)
        if negative:
            return log
        require(log.count("--- UVM Report Summary ---")==1 and "Verilog $finish" in log and
                not re.search(r"^(?:%Error|%Fatal|UVM_(?:FATAL|ERROR)\s+(?![\s:]))",log,re.M),
                f"no clean UVM termination in {name}")
        for sev in ("ERROR", "FATAL"):
            require(len(re.findall(rf"^UVM_{sev}\s*:\s*0\s*$", log, re.M))==1, f"{name} {sev}")
        if self.args.layer=="units":
            points = hits(coverage.read_text())
            required=("core_stall","tail","issue","commit","bad_frame","debt_reset",
                      "held_reset","replacement","fault","bad_address","orphan","reader_b",
                      "ambiguous","issue_reset","output_reset")
            counts = {cp:points.get(("user","units_tb.cp_"+cp),0) for cp in required}
            require(all(v>0 for v in counts.values()),f"unit coverage {counts}")
        elif self.args.layer=="ctrl":
            counts = ctrl_gate(coverage.read_text())
        else:
            counts = soc_gate(coverage.read_text(), name in ("read_fault","write_fault","b_fault"))
        self.meta["commands"][-1]["hits"] = counts
        warnings = [line for line in log.splitlines() if line.startswith("UVM_WARNING ")]
        require(all(any(tag in line for tag in ("[NO_DPI_USED]", "[NO_VISIT_CHECK]"))
                    for line in warnings if not re.match(r"^UVM_WARNING\s*:",line)), "unexpected warning")
        self.meta["commands"][-1]["coverage_sha256"] = digest(coverage)
        return log

    def ctrl(self):
        from gen_csr import generate
        generate(ROOT,self.out)
        self.meta["csr_table_sha256"] = digest(self.out/"csr_table.svh")
        rtl = (FE / "rtl/gemm/control/r4_control.sv").read_text()
        # Instrument only the run-local copy. No second driver on a flop.
        anchor = "pending <= (pending & ~irq_ack) | {fatal_edge || config_reject, complete};"
        require(rtl.count(anchor)==1, "unexpected controller source")
        mutant = """
            if ($test$plusargs("DROP_MASKED_DONE") && complete && !irq_enable[0]) begin
                $display("INJECT masked_done");
                pending <= (pending & ~irq_ack) | {fatal_edge || config_reject, 1'b0};
            end else begin
                pending <= (pending & ~irq_ack) | {fatal_edge || config_reject, complete};
            end
"""
        control = self.out / "r4_control.sv"
        control.write_text(rtl.replace(anchor,mutant))
        self.meta["controller_overlay_sha256"]=digest(control)
        self.compile("tb", ["uvm/ctrl/apb_if.sv", "uvm/ctrl/ctrl_pkg.sv",
                            control, "uvm/ctrl/tb.sv"])
        primary=self.args.seed
        for seed in [primary,*self.args.extra_seed]:
            self.args.seed=seed
            baseline=self.sim("ctrl" if seed==primary else f"ctrl-{seed}",[])
            self.verify_ctrl(baseline)
        self.args.seed=primary
        bad=self.sim("drop_done",["+DROP_MASKED_DONE"],"[APB_COMPARE]")
        require("INJECT masked_done" in bad and "addr=040 wr=0" in bad and
                "data=00000000/00000001" in bad, "wrong APB failure")

    def verify_ctrl(self,baseline):
        require("CTRL_PASS cells=5600 irq=512" in baseline and
                "CTRL_BOUNDARY fatal=3f internal=3 wd_cases=3f perf=ff" in baseline and
                "RAL_PASS registers=25 frontdoor=27" in baseline, "controller coverage")
        ids = sorted(map(int,re.findall(r"^IRQ_BIN id=(\d+)",baseline,re.M)))
        require(ids == list(range(512)), "missing/duplicated IRQ cross")
        self.meta["checks"]=[l for l in baseline.splitlines() if l.startswith(("CTRL_", "RAL_PASS"))]
        self.meta.setdefault("per_seed",{})[self.args.seed]=self.meta["checks"]

    def units(self):
        from units_model import unit_plan
        self.compile("units_tb",["-Wno-fatal","-Irtl/compact",*UNIT_FILES,ROOT/MODELS[0],"uvm/mdv/units.sv"])
        primary=self.args.seed
        for seed in [primary,*self.args.extra_seed]:
            self.args.seed=seed
            name="units" if seed==primary else f"units-{seed}"
            plan=self.out/(name+".txt")
            jobs,words,dots=unit_plan(plan,seed)
            log=self.sim(name,["+PLAN="+str(plan)])
            self.meta["commands"][-1]["fixtures"]={plan.name:digest(plan)}
            require(f"UNITS_PASS jobs={jobs} words={words} commits={dots}" in log and
                    "ISSUER_PASS transitions=32 reader_b=1 ambiguous=1" in log,"unit counters")
            counts=self.meta["commands"][-1]["hits"]
            require(counts["commit"]==dots+1 and counts["issue"]==dots+2 and counts["replacement"]==16 and
                    counts["fault"]==16 and counts["bad_frame"]>0, "unit activation mismatch")
            self.meta["checks"]=dict(jobs=jobs,words=words,commits=dots,transitions=32)
            self.meta.setdefault("per_seed",{})[seed]=self.meta["checks"].copy()
        self.args.seed=primary
        args=["+PLAN="+str(self.out/"units.txt")]
        self.sim("false_reservation",[*args,"+BAD_TAKE"],"[ISSUER_RESERVATION]")
        self.sim("sum_bit",[*args,"+BAD_SUM"],"[UNIT_COMMIT]")

    def soc(self):
        fw = self.out / "fw"
        self.step("firmware", [sys.executable,"-B","software/sdk/da20261.py","build",
                              "--research-abi",HERE/"jobs.c","--out",fw])
        raw, = fw.glob("da20261-build-*/ram.hex")
        expected=oracle.make(raw,self.out,self.args.seed)
        self.meta["fixtures"]={p.name:digest(p) for p in (raw.with_name("firmware.elf"),
                                  self.out/"image.hex",self.out/"oracle.txt")}
        self.compile("mdv_tb", ["-DR4_MACRO_SIM","-Wno-fatal","-f","rtl/compact.f",*(ROOT/p for p in MODELS),
                                "uvm/mdv/mdv_bus.sv","uvm/mdv/mdv_pkg.sv","uvm/mdv/mdv_tb.sv"])
        args=["+IMAGE="+str(self.out/"image.hex"),"+ORACLE="+str(self.out/"oracle.txt")]
        self.integrated(args,expected)
        self.extra_seeds(raw)

    def extra_seeds(self,raw):
        # Keep the same ELF/RTL; reseed the operand arrays and simulation.
        primary=self.args.seed
        for seed in self.args.extra_seed:
            self.args.seed=seed
            dest=self.out/f"seed-{seed}"
            dest.mkdir()
            expected=oracle.make(raw,dest,seed)
            args=["+IMAGE="+str(dest/"image.hex"),"+ORACLE="+str(dest/"oracle.txt")]
            log=self.sim(f"matrix-{seed}",args)
            self.verify_jobs(log,expected)
            self.meta["commands"][-1]["fixtures"]={p.name:digest(p) for p in dest.iterdir()}
        self.args.seed=primary

    def integrated(self,args,expected):
        self.verify_jobs(self.sim("matrix",args),expected)
        self.mutations(args)

    def verify_jobs(self,log,expected):
        rows = [tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith("JOB ")]
        require([r[:8] for r in rows]==expected and
                all(len(r)==10 and (i%4<2 or min(r[-2:])>=2) for i,r in enumerate(rows)),
                "job geometry, interrupt, traffic, commit or stall mismatch")
        require(log.count(f"INTEGRATED_PASS jobs={len(rows)} irqs={len(rows)//2}")==1,"missing summary")
        self.meta["checks"]=dict(jobs=len(rows),irqs=len(rows)//2,**{
            key:sum(row[i] for row in rows) for i,key in enumerate(
                ["reads","inputs","writes","panels","stall_read","stall_write"],4)})
        self.meta.setdefault("per_seed",{})[self.args.seed]=self.meta["checks"].copy()

    def mutations(self,args):
        for number,tag in enumerate(("CORE_VALUE","DMA_ORDER","SOC_READBACK"),1):
            self.sim(tag.lower(),[*args,f"+INJECT={number}"],f"[{tag}]")
        for number,tag in ((6,"CORE_QUOTA"),(7,"CORE_DONE_TIMING")):
            self.sim(tag.lower(),[*args,f"+INJECT={number}"],f"[{tag}]")
        for number,tag,code,addr in [(4,"read_fault","10","00001000"),(5,"write_fault","11","00003400"),
                                     (8,"b_fault","10","00002000")]:
            bad=self.sim(tag,[*args,f"+INJECT={number}"])
            require(f"INJECT response_error={number}" in bad and
                    f"FAULT_PASS code={code} addr={addr} state=HALT" in bad, "incorrect fatal response")

    def run(self):
        try:
            require(digest(ARCHIVE)==ACCELLERA,"unexpected UVM source archive")
            with tarfile.open(ARCHIVE) as tf:
                tf.extractall(self.out, filter="data")
            self.step("version", [EDA,"verilator","--version"])
            getattr(self,self.args.layer)()
            require(snapshot(self.args.layer)==self.meta["inputs"],"input changed during run")
            self.meta["status"]="PASS"
        except BaseException as ex:
            self.meta.update(status="FAILED", reason=str(ex))
            raise
        finally:
            self.save()
        print("PASS",self.args.layer,self.out,flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("layer", choices=["ctrl","soc","units"])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=17)
    p.add_argument("--jobs", type=int, choices=[1,2], default=1)
    p.add_argument("--extra-seed",type=int,action="append",default=[],
                   help="additional positive test seeds reusing the primary executable")
    args=p.parse_args()
    require(not args.extra_seed or (
            len({args.seed,*args.extra_seed})==1+len(args.extra_seed) and
            all(0<s<2**31 for s in args.extra_seed)),"need distinct positive seeds")
    require(0 < args.seed < 2**31, "use a fixed nonzero seed")
    Campaign(args).run()


if __name__ == "__main__":
    main()
