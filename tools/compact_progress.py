"""Reproducible progress and MCU checks. The r4.5 baseline stays byte-locked."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import sys

import compact_transactions as tx

ROOT = Path(__file__).resolve().parents[1]
FE = ROOT / "front-end"
sys.path.insert(0, str(FE / "dv/tests"))
import compact_access as access

DECODER = "rtl/mcu/core/instruction_decoder.v"
ACTIVE = "rtl/compact/instruction_decoder.v"
CANDIDATE_SHA = "49a482398e493ef885627f567a290c7c64a213e7e98d5e965235d56384136a32"
NEGATIVE = {"no-credit": "DMA_GRANT_BOUND"}
FORMAL = {"fabric": 5, "reader_wait": 2, "writer_wait": 2, "core_steps": 5, "fifo2": 2, "fifo8": 2, "decode": 4}


def require(ok, why):
    if not ok:
        raise ValueError("Progress: " + why)


def task_names():
    for unit, count in FORMAL.items():
        for phase in ("prove", "cover"):
            yield unit, phase, f"{unit}-{phase}", count


def bounds():
    # Count distinct operand word indices for each possible local K4 slab.
    maximum = contexts = transitions = slabs = 0
    for r in range(1,9):
        for depth in range(1,65):
            for start in range(0,depth,4):
                words = {(row*depth+t)//4 for row in range(r) for t in range(start,min(start+4,depth))}
                require(0 < len(words) <= 14 and max(words)<128, "operand span")
                maximum = max(maximum, len(words))
                for n in range(1,9):
                    issue = ((r+1)//2)*((n+1)//2)
                    contexts = max(contexts,issue)
                    transitions = max(transitions,len(words)+issue+3)
                    slabs += 1
    # Each post-PLAN group needs a new B transfer before another PLAN.
    # No silent cycle can contain a DMA response, request fire or native beat.
    debit = {"fifo_heads": 2, "plan_through_commit_inclusive": transitions+1,
             "panel_or_chunk_control": 1, "reader_credit_and_bytes": 5,
             "denied_first_grant": 1, "pack_first_output": 1, "boundary_margin": 4}
    require(sum(debit.values())==48, "gap budget")
    return dict(slabs=slabs, R=maximum, I=contexts, PLAN_to_commit=transitions,
                conditional_gap=sum(debit.values()), terms=debit, full_soc_proof=False)


def run(out, step, eda, models):
    candidate=out/"candidate"
    candidate.mkdir()
    src=candidate/"instruction_decoder.v"
    require(sha256((FE/DECODER).read_bytes()).hexdigest()==
            "bb5cf94fe9296d578c02e70f32b7d602588d340c28ea701296550fb5f13a7f0e", "locked decoder")
    src.write_text((FE/DECODER).read_text())
    step("decoder-patch",["patch","--batch","--fuzz=0",src,"-i",FE/"rtl/variants/load-store-funct3.patch"])
    require(sha256(src.read_bytes()).hexdigest()==CANDIDATE_SHA, "candidate content")
    require(src.read_bytes() == (FE/ACTIVE).read_bytes(), "active vs reconstructed decoder")
    shutil.copyfile(FE/ACTIVE, src)
    for path in (FE/"rtl/mcu/defines/riscv_core_defines.vh", FE/"formal/compact_decode.sby", FE/"formal/compact_decode.sv"):
        shutil.copyfile(path,candidate/path.name)
    for unit,phase,name,_ in task_names():
        fifo=unit.startswith("fifo")
        task=phase[0]+unit[-1] if fifo else phase
        file="compact_fifo.sby" if fifo else f"compact_{unit}.sby"
        step(name,[eda,"sby","-d",out/name,file,task],candidate if unit=="decode" else FE/"formal")

    def compile_tb(tag, top, patched):
        obj=out/(tag+"-obj")
        # Explicit source array keeps paths with spaces intact.
        paths=(FE/"rtl/compact.f").read_text().splitlines()
        require(paths.count(ACTIVE)==1 and DECODER not in paths, "unique production decoder")
        if not patched:
            paths[paths.index(ACTIVE)]=DECODER
        step(tag+"-build",[eda,"verilator","--binary","--timing","--assert","-j","2","--top-module",
                           top,"-Wno-fatal","-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=",
                           "--Mdir",obj,"--timescale","1ns/1ps","-Idv/tb","-DR4_MACRO_SIM",*paths,
                           *["../"+p for p in models],"dv/tb/"+top+".sv"],FE)
        return obj/("V"+top)

    images={}
    for name in access.NAMES:
        data=access.build(name).image()
        file=out/f"mcu-{name}.hex"
        file.write_bytes(data)
        images[file.name]=sha256(data).hexdigest()
    for variant in ("locked","fixed"):
        exe=compile_tb(variant,"tb_compact_access",variant=="fixed")
        for name in access.NAMES:
            tag=variant+"-"+name
            step(tag,[exe,"+IMAGE="+str(out/f"mcu-{name}.hex")])
            access.review(name,(out/(tag+".log")).read_text(),original=variant=="locked")
        if variant=="fixed":
            step("no-credit",[exe,"+IMAGE="+str(out/"mcu-p-15-32-73.hex"),"+NO_CREDIT"],
                 expected_failure=NEGATIVE["no-credit"])
    for feature, top in (("write","tb_compact_write"),("irq","tb_compact_faultirq"),("ocr","tb_compact_mlp")):
        tag="locked-"+feature
        exe=compile_tb(tag,top,False)
        if feature=="irq":
            for i in range(8):
                step(f"{tag}-{i}",[exe,"+IMAGE="+str(out/f"faultirq-{i}.hex"),f"+CASE={i}"])
        elif feature=="ocr":
            step(tag,[sys.executable,"-B",Path(__file__).resolve(),exe,out/tag])
        else:
            step(tag,[exe,"+IMAGE="+str(out/f"write-{len(tx.SHAPES)}.hex")])
    return dict(images=images, decoder_sha256=CANDIDATE_SHA, locked_aliases="REPRODUCED",
                selected="rtl/compact/instruction_decoder.v")


def review(log):
    for unit,phase,name,count in task_names():
        raw=log(name)
        require(raw.count("DONE (PASS, rc=0)")==1 and "returned pass" in raw.lower(), name)
        if phase=="cover":
            hits={s.split(" at ",1)[-1] for s in raw.splitlines() if "Reached cover statement" in s}
            require(len(hits)==count, name+" reachability")
    for key,marker in NEGATIVE.items():
        tx.check_negative(log(key), marker)
        require("ACCESS_END" not in log(key), key)
    sides={}
    for variant in ("locked","fixed"):
        sides[variant]={name:access.review(name,log(variant+"-"+name),original=variant=="locked")
                        for name in access.NAMES}
    for name in access.NAMES:
        if name!="reserved":
            require(sides["fixed"][name]==sides["locked"][name], "unexpected comparison "+name)
    require(sides["locked"]["reserved"]["traps"]==8 and sides["fixed"]["reserved"]["traps"]==16,
            "reserved encodings")
    require(tx.check_writes(log("locked-write"),len(tx.SHAPES))==tx.check_writes(log("write-sweep"),len(tx.SHAPES)),
            "write check")
    require(log("locked-write").split("WRITE_PASS")[0]==log("write-sweep").split("WRITE_PASS")[0],"write trace")
    for i in range(8):
        require(tx.check_irq(log(f"locked-irq-{i}"),i)==tx.check_irq(log(f"irq-{i}"),i), "interrupt recovery")
    require("COMPACT_OCR_PASS images=1797 batches=57 correct=1733 cycles=4000450" in log("locked-ocr")
            and "tensor mismatch marker=3" in log("locked-ocr/negative"),"locked OCR")
    def batches(raw):
        return re.findall(r"^COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)$",raw,re.M)
    reference=batches(log("compact/blocks/compact-ocr/sim"))
    require(len(reference)==57 and batches(log("locked-ocr/sim"))==reference, "OCR batch trace")
    return dict(local_proofs=len(FORMAL), cover_points=sum(FORMAL.values()), geometry=bounds(),
                variants=sides, legacy_decoder="LOCKED_ALIAS_REPRODUCED", default_decoder="DIRECTED_CHECKS_PASSED")


if __name__=="__main__":
    from compact_ocr import run_ocr
    folder=Path(sys.argv[2])
    folder.mkdir()
    print(run_ocr(Path(sys.argv[1]),folder))
