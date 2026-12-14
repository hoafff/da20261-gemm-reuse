"""Measure FC2 preparation and reuse across real successive inferences after one reset."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
APP = ROOT / "software/apps/optdigits_mlp"
FRONT = ROOT / "front-end"
sys.path.insert(0, str(APP))
from build import firmware_command
sys.path.insert(0, str(FRONT/"dv/tests"))
from compact_ocr import bytes_i8, golden, ram_image, read_test, write_hex

MODES = (0, 4, 5, 6)
BOUNDARIES = (37, 637, 1437)
CONTROLS = ((4, "bad_w2t", "W2T RAM sample=1"), (5, "bad_w2", "bad W2T store"),
            (4, "bad_w2", ""), (0, "bad_late_oracle", "tensor mismatch sample=11 marker=5"))


@dataclass(frozen=True)
class Boot:
    start: int
    count: int
    mode: int
    fault: str = ""

    def name(self):
        return f"i{self.start}-n{self.count}-m{self.mode}" + ("-" + self.fault if self.fault else "")


def cases():
    groups = [(i, min(31, 1797-i)) for i in range(0, 1797, 31)]
    groups += [(i, count) for i in BOUNDARIES for count in (10, 11)]
    return [Boot(i, count, mode) for i, count in groups for mode in MODES] + [
        Boot(0, 11, mode, fault) for mode, fault, _ in CONTROLS]


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


class Images:
    def __init__(self, fw):
        self.fw = fw
        self.model = json.loads((APP/"model.json").read_text())
        self.raw, self.truth = read_test(APP/"data/uci.zip")
        self.refs = [golden(row[:64], self.model)[0] for row in self.truth]
        self.weights = [bytes_i8(self.model[key]) for key in ("w1", "w2")]
        self.w2t = bytes_i8(zip(*self.model["w2"]))

    def prepare(self, case):
        b = ram_image(self.fw, self.weights, [], self.model, self.raw, self.truth, case.start, 1, 0, False)
        struct.pack_into("<4I", b, 0xf80, 1, case.count, 0, case.mode)
        end = case.start + case.count
        b[0x2080:0x2080+128*case.count] = b"".join(self.raw[case.start:end])
        b[0x3a80:0x3bc0] = self.w2t if case.mode == 4 else bytes(x ^ 255 for x in self.w2t)
        oracle = bytearray(self.w2t + b"".join(block for tensors in self.refs[case.start:end] for block in tensors))
        active_k = next(i for i, x in enumerate(self.refs[case.start][2]) if x)
        if case.fault == "bad_w2t":
            b[0x3a80 + active_k] ^= 1
        if case.fault == "bad_w2":
            b[0x3000 + 10*active_k] ^= 1
        if case.fault == "bad_late_oracle":
            oracle[4 * (80 + 67*(case.count-1) + 56)] ^= 1
        if len(b) != 16384 or len(oracle) != 4*(80+67*case.count):
            raise ValueError("invalid RAM or oracle extent")
        return b, oracle


def build(out):
    def logged(args, cwd, path):
        with path.open("w") as log:
            subprocess.run(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)
    with (HERE/"image.patch").open() as patch:
        subprocess.run(["patch", "--batch", "--fuzz=0", "-o", out/"image.c", APP/"mlp.c"], stdin=patch, check=True)
    compiler = firmware_command("-Os", HERE/"stream.c", activation="rowwise")
    compiler[1:1] = ["-I" + str(out)]
    logged(compiler, out, out/"firmware-build.log")
    subprocess.run(["llvm-objcopy", "-O", "binary", "firmware.elf", "firmware.bin"], cwd=out, check=True)
    sim = [ROOT/"tools/eda","verilator","--binary","--timing","--assert","-j","1","--top-module","tb_fc2_reuse",
           "--timescale","1ns/1ps","-Wno-fatal","-Wno-WIDTHEXPAND","-Wno-WIDTHTRUNC","-Wno-TIMESCALEMOD",
           "-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=",
           "--Mdir",out/"obj","-Idv/tb","-DR4_MACRO_SIM","-f","rtl/compact.f",
           "../vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
           "../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v",HERE/"tb_fc2_reuse.sv"]
    logged(sim, FRONT, out/"simulator-build.log")
    exe = out/"obj/Vtb_fc2_reuse"
    filelist = FRONT/"rtl/compact.f"
    src = {HERE/"run.py", HERE/"stream.c", HERE/"image.patch", HERE/"tb_fc2_reuse.sv", APP/"mlp.c",
           APP/"build.py", APP/"model.json", APP/"data/uci.zip", FRONT/"dv/tb/compact_boot.svh",
           FRONT/"dv/env/scoreboard.py", FRONT/"dv/sequences/optdigits.py", FRONT/"dv/tests/compact_ocr.py",
           ROOT/"software/sdk/bsp/gemm.h", ROOT/"software/sdk/include/da20261.h", filelist}
    src.update(Path(arg) for arg in compiler if isinstance(arg, Path) and arg.is_file() and arg.is_relative_to(ROOT))
    for entry in filelist.read_text().splitlines():
        if entry.startswith("+incdir+"):
            src.update(p for p in (FRONT/entry[8:]).rglob("*") if p.suffix in (".vh",".svh"))
        elif entry.strip():
            src.add(FRONT/entry)
    src.update((FRONT/p).resolve() for p in sim if isinstance(p,str) and p.endswith(".v"))
    meta = {"source_commit": subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "compiler": subprocess.check_output(["clang","--version"],text=True).splitlines()[0],
            "linker": subprocess.check_output(["ld.lld","--version"],text=True).strip(),
            "verilator": subprocess.check_output([ROOT/"tools/eda","verilator","--version"],text=True).strip(),
            "sources": {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sorted(src)},
            "specialized_image_c_sha256":sha((out/"image.c").read_bytes()),
            "firmware_command":list(map(str,compiler)), "simulator_command":list(map(str,sim)),
            "bin_sha256":sha((out/"firmware.bin").read_bytes()),"elf_sha256":sha((out/"firmware.elf").read_bytes()),
            "simulator_sha256":sha(exe.read_bytes())}
    (out/"build.json").write_text(json.dumps(meta, indent=2)+"\n")
    return exe


def expected_error(case):
    return next((msg for mode, fault, msg in CONTROLS if (mode, fault) == (case.mode, case.fault)), "")


def capture(case, data, out, sim):
    ram, oracle = data.prepare(case)
    with tempfile.TemporaryDirectory(dir=out) as td:
        work = Path(td)
        write_hex(work/"ram.hex", ram)
        write_hex(work/"gold.hex", oracle)
        proc = subprocess.run([sim,"+IMAGE=ram.hex","+GOLD=gold.hex"],cwd=work,capture_output=True,text=True,timeout=90)
    log = proc.stdout + proc.stderr
    (out/"logs"/(case.name()+".log")).write_text(log)
    if bool(proc.returncode) != bool(expected_error(case)):
        raise ValueError(f"{case.name()}: unexpected simulation exit {proc.returncode}")
    return case.name(), [sha(ram), sha(oracle)]


def matches(log, pattern):
    return [list(map(int, row)) for row in re.findall("^"+pattern+"$", log, re.M)]


def read_boot(case, log):
    err = expected_error(case)
    if err:
        if err not in log or "STREAM_EXIT" in log:
            raise ValueError(f"{case.name()}: missing expected failure")
        return None
    start, = matches(log, r"STREAM_SETUP cycles=(\d+) stores=(\d+)")
    rows = matches(log, r"STREAM_IMAGE i=(\d+) prefix=(\d+) tick=(\d+) fc1=(\d+) fc2=(\d+) jobs=(\d+) dma=(\d+) stores=(\d+)")
    exit_row, = matches(log, r"STREAM_EXIT images=(\d+) mode=(\d+) ticks=(\d+) span=(\d+) stores=(\d+)")
    count, mode = case.count, case.mode
    if len(rows) != count or start[1] != 80 * (mode == 5) or exit_row[:2] != [count, mode]:
        raise ValueError(f"{case.name()}: incorrect setup or exit")
    prev_time, prev_dma = start[0], 0
    for index, (i, prefix, tick, fc1, fc2, jobs, dma, stores) in enumerate(rows, 1):
        expected_stores = 80 if mode == 5 else 80*index if mode == 6 else 0
        if (i != index or prefix-prev_time <= fc1+fc2 or min(fc1,fc2)<=0 or tick-prefix != exit_row[2]-exit_row[3]
                or jobs != index*(2 if mode == 0 else 1) or dma<=prev_dma or stores != expected_stores):
            raise ValueError(f"{case.name()}: invalid counts at image {index}")
        prev_time, prev_dma = prefix, dma
    if exit_row[3] <= prev_time or exit_row[4] != rows[-1][-1]:
        raise ValueError(f"{case.name()}: inconsistent measurement span")
    return {"prefix":[row[1] for row in rows],"setup":start[0],"reset_to_exit":exit_row[2],"stores":exit_row[4]}


def summarize(out):
    data = Images((out/"firmware.bin").read_bytes())
    manifest = json.loads((out/"inputs.json").read_text())
    if set(manifest) != {c.name() for c in cases()}:
        raise ValueError("incomplete corpus")
    fw_hash = sha(data.fw)
    if fw_hash != json.loads((out/"build.json").read_text())["bin_sha256"]:
        raise ValueError("different firmware")
    series = {}
    for c in cases():
        ram, oracle = data.prepare(c)
        if manifest[c.name()] != [sha(ram),sha(oracle)]:
            raise ValueError(f"{c.name()}: input or oracle hash differs")
        obs = read_boot(c,(out/"logs"/(c.name()+".log")).read_text())
        if not c.fault:
            pair = series.setdefault((c.start,c.count), {})
            ram[0xf8c:0xf90] = bytes(4)
            if c.mode == 4:
                ram[0x3a80:0x3bc0] = bytes(x ^ 255 for x in data.w2t)
            obs["normalized"] = sha(ram)
            pair[c.mode] = obs
    corpus, edges = [], []
    for (start, count), pair in series.items():
        ip, warm, cold, repack = (pair[m] for m in MODES)
        if len({obs["normalized"] for obs in pair.values()}) != 1:
            raise ValueError("unmatched boot memory outside mode and W2T")
        wc, cc = [[a-b for a,b in zip(ip["prefix"],obs["prefix"],strict=True)] for obs in (warm,cold)]
        marginal = [b-a for a,b in zip([0]+wc[:-1],wc,strict=True)]
        faster = [j+1 for j,v in enumerate(cc) if v>0]
        row = {"start":start,"images":count,"first_faster":faster[0] if faster else None,
               "faster_through_tail":bool(faster) and faster == list(range(faster[0],count+1)),
               "setup_cost":cold["setup"]-warm["setup"],
               "warm_marginal_range":[min(marginal),max(marginal)],
               "ip_minus_cold_after_10":cc[9], "ip_minus_cold_after_11":cc[10] if count>=11 else None,
               "ip_minus_cold_at_exit":ip["reset_to_exit"]-cold["reset_to_exit"],
               "ip_minus_repack_at_exit":ip["reset_to_exit"]-repack["reset_to_exit"],
               "ip_minus_warm_at_exit":ip["reset_to_exit"]-warm["reset_to_exit"],
               "ip_exit":ip["reset_to_exit"], "normalized_boot_sha256":ip["normalized"]}
        (edges if start in BOUNDARIES and count in (10,11) else corpus).append(row)
    if sum(r["images"] for r in corpus) != 1797:
        raise ValueError("corpus does not cover all test images")
    return {"bin_sha256":fw_hash,"boots":len(cases()),"corpus":corpus,"boundary_runs":edges,
            "controls":{Boot(0,11,m,f).name():msg or "pass" for m,f,msg in CONTROLS}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    route = p.add_mutually_exclusive_group(required=True)
    route.add_argument("--out",type=Path)
    route.add_argument("--review",type=Path)
    p.add_argument("--workers",type=int,default=2)
    a=p.parse_args()
    if a.review:
        with tempfile.TemporaryDirectory() as td, tarfile.open(a.review/"boots.tar.gz") as archive:
            archive.extractall(td,filter="data")
            result=summarize(Path(td))
            if result != json.loads((a.review/"result.json").read_text()):
                raise ValueError("saved results differ from replay")
        print(f"Verified {result['boots']} boots and all recorded prefixes.")
        return
    if a.workers < 1:
        p.error("--workers must be positive")
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    (out/"logs").mkdir()
    sim=build(out)
    data=Images((out/"firmware.bin").read_bytes())
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        completed={}
        for name, hashes in pool.map(lambda case:capture(case,data,out,sim),cases()):
            completed[name]=hashes
            if len(completed)%40 == 0:
                print(f"{len(completed)}/{len(cases())} boots",flush=True)
    (out/"inputs.json").write_text(json.dumps(completed,indent=2)+"\n")
    result=summarize(out)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(f"Verified {result['boots']} boots on the running RTL.",flush=True)


if __name__ == "__main__":
    main()
