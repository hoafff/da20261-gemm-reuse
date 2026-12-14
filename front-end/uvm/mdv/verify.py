#!/usr/bin/env python3
"""Read-only replay of evidence gates. Does not execute commands from manifests."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

import sys

from run import EDA, FE, HERE, ROOT, MODELS, UNIT_FILES, snapshot, require, digest
from evidence import ctrl_gate, expected_failure, hits, soc_gate

TOP = dict(ctrl="Vtb",units="Vunits_tb",soc="Vmdv_tb",recovery="Vwarm_tb",full="Vmdv_tb",irq="Virq_tb")
NEGATIVE = {
    "ctrl":{"drop_done":"APB_COMPARE"},
    "irq":{"bad_priority":"IRQ_PENDING"},
    "units":{"false_reservation":"ISSUER_RESERVATION","sum_bit":"UNIT_COMMIT"},
    "soc":{key.lower():key for key in ("CORE_VALUE","DMA_ORDER","SOC_READBACK",
                                        "CORE_QUOTA","CORE_DONE_TIMING")},
    "recovery":{"early_complete":"EARLY_COMPLETE","stale_replay":"WARM_STALE","stale_response":"WARM_OWNER"},
    "full":{"bad_region":"DMA_READ_ORDER","bad_ack64":"DMA_ACK","bad_data64":"DMA_WRITE_DATA"},
}


def strict_negative(log,rc,marker):
    # Reject a mixed success/failure even if the fatal ID itself matches.
    if any(t in log for t in ("WARM_PASS ","SHARD_PASS ","IRQ_EDGE_PASS ","UNITS_PASS ","INTEGRATED_PASS ")):
        raise ValueError("contradictory success banner in expected failure")
    expected_failure(log,rc,marker)


def check_digest(path,want):
    require(path.is_file() and digest(path)==want,f"missing or modified: {path}")


def metadata(out):
    data=json.loads((out/"result.json").read_text())
    require(data["status"]=="PASS",f"not a passing run: {out}")
    return data


def fixtures(out,record,expected):
    require(set(record.get("fixtures",{}))==set(expected),f"fixture key mismatch at {out}")
    for name,sha in record.get("fixtures",{}).items():
        require(Path(name).name==name,"unexpected fixture path")
        if name=="firmware.elf":
            path,=(out/"fw").glob("da20261-build-*/firmware.elf")
        else:
            path=out/name
        check_digest(path,sha)


# Reconstruct setup commands independently; don't derive the expected flags
# from a saved argv. The same checkout and Python interpreter are required.
PROGRAM = {"soc": "jobs.c", "full": "full/matrix.c",
           "recovery": "recovery/reboot.c", "irq": "irq/timing.c"}


def check_setup(out, data, rec, layer):
    name = rec["name"]
    cwd = ROOT
    if name == "version":
        command = [EDA, "verilator", "--version"]
    elif name == "firmware":
        require(layer in PROGRAM, "unexpected firmware layer")
        command = [sys.executable, "-B", "software/sdk/da20261.py", "build",
                   "--research-abi", HERE / PROGRAM[layer], "--out", out / "fw"]
    elif name == "build":
        cwd = FE
        jobs = data.get("jobs")
        require(type(jobs) is int and jobs in (1, 2), "invalid build parallelism")
        src = out / "1800.2-2020.3.2/src"
        command = [EDA, "verilator", "--binary", "--timing", "--assert", "--coverage-user",
                   "--timescale", "1ns/1ps", "--top-module", TOP[layer][1:], "-j", jobs,
                   "--output-groups", "18", "-DUVM_NO_DPI", "-I"+str(src), "-I"+str(out),
                   "-Iuvm/ctrl", "-Iuvm/mdv", "-Idv/tb", src / "uvm_pkg.sv"]
        if layer == "ctrl":
            command += ["uvm/ctrl/apb_if.sv", "uvm/ctrl/ctrl_pkg.sv",
                        out / "r4_control.sv", "uvm/ctrl/tb.sv"]
        elif layer == "units":
            command += ["-Wno-fatal", "-Irtl/compact", *UNIT_FILES,
                        ROOT / MODELS[0], "uvm/mdv/units.sv"]
        else:
            filelist = out / "compact.f" if layer == "irq" else "rtl/compact.f"
            command += ["-DR4_MACRO_SIM", "-Wno-fatal", "-f", filelist,
                        *(ROOT / p for p in MODELS)]
            command += {
                "soc": ["uvm/mdv/mdv_bus.sv", "uvm/mdv/mdv_pkg.sv", "uvm/mdv/mdv_tb.sv"],
                "full": ["uvm/mdv/mdv_bus.sv", out/"mdv_pkg.sv", out/"mdv_tb.sv"],
                "recovery": ["uvm/mdv/recovery/recovery.sv"],
                "irq": ["uvm/mdv/irq/timing.sv"],
            }[layer]
        command += ["--Mdir", out / "obj", "-MAKEFLAGS", "OPT_FAST=-O0 OPT_SLOW=-O0 OBJCACHE="]
    else:
        raise RuntimeError(f"unknown setup step: {name}")
    require(rec.get("expected_fatal") is None and rec["cwd"] == str(cwd)
            and rec["argv"] == list(map(str, command)), f"wrong {layer} {name} command or cwd")


def check_stage(out,data,rec,layer):
    name=rec["name"]
    seed=data["seed"]
    stage_hashes=set()
    fixture_dir=out
    plus=[]
    if layer in ("ctrl","units","soc") and "-" in name:
        seed=int(name.rsplit("-",1)[1])
        require(seed in data["extra_seeds"],"unexpected seed")
    if layer=="ctrl":
        if name=="drop_done":
            plus.append("+DROP_MASKED_DONE")
    elif layer=="units":
        plan=(name if name.startswith("units") else "units")+".txt"
        if name.startswith("units"):
            stage_hashes.add(plan)
        plus.append("+PLAN="+str(out/plan))
        if name in {"false_reservation","sum_bit"}:
            plus.append({"false_reservation":"+BAD_TAKE","sum_bit":"+BAD_SUM"}[name])
    elif layer in ("soc","full"):
        if layer=="soc" and name.startswith("matrix-"):
            fixture_dir=out/f"seed-{seed}"
            stage_hashes={"image.hex","oracle.txt"}
        plus.extend(["+IMAGE="+str(fixture_dir/"image.hex"),"+ORACLE="+str(fixture_dir/"oracle.txt")])
        if layer=="soc" and not name.startswith("matrix"):
            number=("core_value","dma_order","soc_readback","read_fault","write_fault",
                    "core_quota","core_done_timing","b_fault").index(name)+1
            plus.append(f"+INJECT={number}")
        elif layer=="full" and name.startswith("bad_"):
            plus.append("+"+name.upper())
    elif layer=="recovery":
        from recovery.run_recovery import CASES
        case_map={row[1]:row[0] for row in CASES}
        flags={"early_complete":(5,"BAD_COMPLETE"),"stale_replay":(3,"BAD_REPLAY"),
               "stale_response":(3,"BAD_RESPONSE")}
        case,flag=flags[name] if name in flags else (case_map[name],None)
        plus.extend(["+IMAGE="+str(out/"image.hex"),"+PLAN="+str(out/"warm.txt"),f"+CASE={case}"])
        if flag:
            plus.append("+"+flag)
    elif layer=="irq":
        mode=int(name.split("-")[1]) if name.startswith("edge-") else 4
        plus.extend(["+IMAGE="+str(out/f"mode-{mode}.hex"),f"+MODE={mode}"])
        if name=="bad_priority":
            plus.append("+BAD_PRIORITY")
    exe_root=out.parent if layer=="full" else out
    argv=[str(ROOT/"tools/eda"),str(exe_root/"obj"/TOP[layer]),f"+verilator+seed+{seed}",
          "+verilator+coverage+file+"+str(out/(name+".dat")),*plus]
    require(rec["argv"]==argv and rec["cwd"]==str(ROOT),f"wrong invocation: {name}")
    fixtures(fixture_dir,rec,stage_hashes)


def replay(out,data,layer,expected,negatives):
    out=out.resolve()
    records=data["commands"]
    require(Counter(r["name"] for r in records)==Counter([*expected,*negatives]),
            f"extra, lost, or duplicate stage in {out}")
    for rec in records:
        name=rec["name"]
        log_path=out/(name+".log")
        check_digest(log_path,rec["sha256"])
        require(rec["rc"]==0,f"{name} exited abnormally")
        if name in {"version","build","firmware"}:
            check_setup(out,data,rec,layer)
            continue
        check_stage(out,data,rec,layer)
        log=log_path.read_text()
        if name in negatives:
            marker="["+negatives[name]+"]"
            require(rec["expected_fatal"]==marker,"wrong negative control")
            strict_negative(log,rec["rc"],marker)
            continue
        require(rec.get("expected_fatal") is None and log.count("--- UVM Report Summary ---")==1
                and "Verilog $finish" in log and
                all(re.findall(rf"^UVM_{sev}\s*:\s*(\d+)\s*$",log,re.M)==["0"] for sev in ("ERROR","FATAL"))
                and not re.search(r"^(?:%Error|%Fatal|UVM_(?:FATAL|ERROR)\s+(?![\s:]))",log,re.M),
                f"bad UVM outcome {name}")
        dat=out/(name+".dat")
        check_digest(dat,rec["coverage_sha256"])
        raw=dat.read_text()
        if layer=="ctrl":
            gate=ctrl_gate(raw)
            ids=sorted(map(int,re.findall(r"^IRQ_BIN id=(\d+)",log,re.M)))
            require(ids==list(range(512)) and log.count("CTRL_PASS cells=5600 irq=512")==1 and
                    "RAL_PASS registers=25 frontdoor=27" in log and
                    "CTRL_BOUNDARY fatal=3f internal=3 wd_cases=3f perf=ff" in log, "controller counts")
        elif layer=="irq":
            from irq.run_irq import check_edge
            gate=check_edge(log,dat,int(name.split("-")[1]))
            require(data["checks"][name]==gate,"wrong IRQ edge summary")
        elif layer in {"units","recovery"}:
            points=hits(raw)
            if layer=="units":
                cps=("core_stall","tail","issue","commit","bad_frame","debt_reset","held_reset",
                     "replacement","fault","bad_address","orphan","reader_b","ambiguous","issue_reset","output_reset")
                require(log.count("UNITS_PASS jobs=20 words=2458 commits=15952")==1 and
                        "ISSUER_PASS transitions=32 reader_b=1 ambiguous=1" in log, "standalone totals")
            else:
                from recovery.run_recovery import CASES
                case,_,words,panels,required=next(i for i in CASES if i[1]==name)
                cps=(*required,"recovery","new_done")
                line=f"WARM_PASS case={case} old_writes={words} old_panels={panels} new_writes=63 new_reads=63"
                require(log.count(line)==1 and log.count("RAM_PRESERVED words=4096")==1,"reboot totals")
            prefix="units_tb" if layer=="units" else "warm_tb"
            gate={cp:points["user",prefix+".cp_"+cp] for cp in cps}
            require(all(value>0 for value in gate.values()),"inactive point")
            if layer=="units":
                require((gate["issue"],gate["commit"],gate["replacement"],gate["fault"])==
                        (15954,15953,16,16),"wrong activity including reset probes")
        else:
            fault=name.endswith("_fault")
            gate=soc_gate(raw,fault)
            if fault:
                code,address={"read_fault":("10","1000"),"b_fault":("10","2000"),
                              "write_fault":("11","3400")}[name]
                require(f"FAULT_PASS code={code} addr=0000{address} state=HALT" in log,"missing HALT")
            else:
                verify_matrix(log,layer,dat,data,name)
        require(gate==rec["hits"],f"serialized hit counts do not match {dat}")


def analytical_counts(m,n,k):
    """Independent interval model, not the stream generator or observed DMA."""
    a=b=frames=panels=0
    def words(base,step,rows,length):
        # Count the union of aligned word intervals in one logical frame.
        ranges=((base+i*step,base+i*step+length-1) for i in range(rows))
        return len({word for lo,hi in ranges for word in range(lo//4,hi//4+1)})
    for row in range(0,m,8):
        rm=min(8,m-row)
        for col in range(0,n,8):
            rn=min(8,n-col)
            panels+=1
            for chunk in range(0,k,64):
                rk=min(64,k-chunk)
                if not col or rm*k>512:
                    a+=words(row*k+chunk,k,rm,rk)
                    frames+=(rm*rk+3)//4
                b+=words(chunk*n+col,n,rk,rn)
                frames+=(rn*rk+3)//4
    return a,b,frames,m*n,panels


def verify_matrix(log,layer,dat,data,name):
    from oracle import cases
    if layer=="full":
        from full.run_full import NS, KS
        shapes=[(data["m"],n,k) for n in NS for k in KS]
    else:
        shapes=cases()
    jobs=[list(map(int,row.split()[1:])) for row in log.splitlines() if row.startswith("JOB ")]
    specs=[[m,n,k,irq] for m,n,k in shapes for irq in (0,1,0,1)]
    require([j[:4] for j in jobs]==specs and
            log.count(f"INTEGRATED_PASS jobs={len(specs)} irqs={len(specs)//2}")==1 and
            all(len(j)==10 and j[6]==j[0]*j[1] and j[7]==((j[0]+7)//8)*((j[1]+7)//8) for j in jobs),
            "incomplete geometry/mode matrix")
    counts=[analytical_counts(*s) for s in shapes]
    require([tuple(j[4:8]) for j in jobs]==
            [(a+b,f,w,p) for a,b,f,w,p in counts for _ in range(4)],"independent traffic mismatch")
    if layer=="soc":
        key=str(data["seed"]) if name=="matrix" else name[7:]
        totals={key:sum(j[i] for j in jobs)
                for i,key in enumerate(("reads","inputs","writes","panels","stall_read","stall_write"),4)}
        require(dict(jobs=72,irqs=36,**totals)==data["per_seed"][key] and
                all(i%4<2 or min(j[-2:])>=2 for i,j in enumerate(jobs)),"smoke totals")
    else:
        from full.run_full import check
        ab=tuple(4*sum(row[col] for row in counts) for col in (0,1))
        require(check(log,dat,[tuple(j[:8]) for j in jobs],ab)==data["checks"],"shard totals")


def check_revision(oid):
    # Pin the historical commit. A later documentation/verification commit is
    # acceptable only along the same history and with every input digest intact.
    require(isinstance(oid,str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?",oid),
            "expected a full lowercase commit ID")
    git=["git","--no-replace-objects","--no-lazy-fetch"]
    head=subprocess.check_output([*git,"rev-parse","--verify","HEAD"],cwd=ROOT,text=True).strip()
    require(len(oid)==len(head),"different object format")
    if oid==head:
        return
    obj=subprocess.run([*git,"cat-file","-t",oid],cwd=ROOT,capture_output=True,text=True)
    require(obj.returncode==0 and obj.stdout.strip()=="commit","recorded commit unavailable")
    relation=subprocess.run([*git,"merge-base","--is-ancestor",oid,head],cwd=ROOT,capture_output=True)
    require(relation.returncode==0,"recorded commit is not a verified ancestor of HEAD")


def check_inputs(data):
    check_revision(data["git"])
    require(data["inputs"]==snapshot(data["layer"]),"input set or hash changed")


def verify(out):
    data=metadata(out)
    layer=data["layer"]
    check_inputs(data)
    check_digest(out/"obj"/TOP[layer],data["executable_sha256"])
    fixture_keys={"irq":{"firmware.elf",*(f"mode-{i}.hex" for i in range(6))},
                  "soc":{"firmware.elf","image.hex","oracle.txt"},
                  "recovery":{"firmware.elf","image.hex","warm.txt"}}
    fixtures(out,data,fixture_keys.get(layer,set()))
    stages=["version","build"]
    if layer in {"soc","recovery","full","irq"}:
        stages.append("firmware")
    negatives=NEGATIVE[layer]
    if layer in {"ctrl","units","soc"}:
        require(data["seed"]==17 and data["extra_seeds"]==[73,20261],"expected all three seeds")
        prefix="matrix" if layer=="soc" else layer
        stages.extend([prefix,prefix+"-73",prefix+"-20261"])
        if layer=="ctrl":
            check_digest(out/"r4_control.sv",data["controller_overlay_sha256"])
            check_digest(out/"csr_table.svh",data["csr_table_sha256"])
        if layer=="soc":
            stages.extend(("read_fault","write_fault","b_fault"))
    elif layer=="irq":
        from irq.run_irq import sources
        require(sources()==data["irq_inputs"],"IRQ sources changed")
        for filename in ("r4_control.sv","compact.f"):
            check_digest(out/filename,data["overlay"][filename])
        stages.extend(f"edge-{mode}" for mode in range(6))
    elif layer=="recovery":
        from recovery.run_recovery import directed_sources,CASES
        require(directed_sources()==data["directed_inputs"],"warm sources changed")
        stages.extend(s[1] for s in CASES)
    elif layer=="full":
        from full.run_full import sources,MS
        require(sources()==data["full_inputs"],"full sources changed")
        elf,=(out/"fw").glob("da20261-build-*/firmware.elf")
        check_digest(elf,data["elf_sha256"])
        for name in ("mdv_pkg.sv","mdv_tb.sv"):
            check_digest(out/name,data["testbench_variant"][name])
        totals=Counter()
        require(set(data["shards"])==set(map(str,MS)),"missing M shard")
        for m in MS:
            folder=out/f"m{m}"
            check_digest(folder/"result.json",data["shards"][str(m)])
            child=metadata(folder)
            require(child["m"]==m and child["seed"]==data["seed"],"shard mismatch")
            fixtures(folder,child,{"image.hex","oracle.txt"})
            replay(folder,child,layer,[f"matrix-{m}"],negatives if m==9 else {})
            totals.update(child["checks"])
        negatives={}
        require(dict(totals)==data["checks"] and totals["jobs"]==1408 and totals["writes"]==286000
                and totals["panels"]==6336 and totals["forced_cycles"]==9504
                and (totals["a_words"],totals["b_words"],totals["inputs"])==
                (773516,1070976,1751052),"full totals")
    replay(out,data,layer,stages,negatives)
    print(f"REPLAY_PASS layer={layer} input_hashes={len(data['inputs'])} expected_failures={len(NEGATIVE[layer])}")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("runs",nargs="+",type=Path)
    for folder in parser.parse_args().runs:
        verify(folder)
