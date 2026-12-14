"""Build the shared six-mode firmware and the three modular SoC testbenches."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

APP = Path(__file__).resolve().parent
ROOT = APP.parents[2]
FRONT_END = ROOT / "front-end"
sys.path.insert(0, str(ROOT / "tools"))
from check_sources import check, sha

PROFILES = {"base": (0, 0, 0), "reload": (1, 0, 1), "retain": (1, 1, 1)}
TB = FRONT_END / "dv/tb/tb_mlp.sv"


def positive_jobs(value):
    try:
        jobs = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer") from None
    if jobs < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return jobs


def firmware_command(opt, source=APP / "mlp.c", *, activation="reference"):
    """Canonical linker invocation, also used for controlled firmware comparisons."""
    fw, sdk = ROOT / "software/sdk/bsp", ROOT / "software/sdk"
    shift = json.loads((APP / "model.json").read_text())["shift"]
    if activation not in ("reference", "rowwise"):
        raise ValueError(f"Unknown activation policy: {activation}")
    flags = ["-DMLP_ROWWISE_ACTIVATION"] if activation == "rowwise" else []
    return ["clang","--target=riscv32-unknown-elf","-fuse-ld=lld",
        "-march=rv32ic_zicsr","-mabi=ilp32",opt,"-ffreestanding","-fno-builtin","-fno-stack-protector",
        "-msmall-data-limit=0","-nostdlib","-ffunction-sections","-fdata-sections","-DR4_DEMO45",
        "-DMLP_RESEARCH_ABI",*flags,f"-DHIDDEN_SHIFT={shift}","-I"+str(fw),"-I"+str(sdk/"include"),
        "-Wl,--gc-sections,--no-relax,--wrap=main,-Map,firmware.map","-T",fw/"ram.ld","-T",sdk/"host.ld",
        fw/"start.S",APP/"job-identified.c",sdk/"runtime.c",sdk/"memory.c",source,"-o","firmware.elf"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--jobs", type=positive_jobs, default=2, metavar="N",
                        help="positive number of concurrent profile builds (default 2, capped at 3)")
    parser.add_argument("--opt", choices=("-Os", "-Oz"), default="-Os", metavar="FLAG",
                        help="RV32 firmware optimization (default -Os, use --opt=-Oz to minimize size)")
    parser.add_argument("--activation", choices=("reference", "rowwise"), default="reference",
                        help="select the activation traversal in the MCU firmware")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rtl = check()
    lock = json.loads((ROOT / "UPSTREAM.lock").read_text())
    revision = None
    dirty = None
    if (ROOT / ".git").exists():
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = bool(subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True
        ).strip())
    fw, sdk = ROOT / "software/sdk/bsp", ROOT / "software/sdk"
    commands = {}

    def run(tag, cmd, cwd):
        cmd = list(map(str, cmd))
        with (out / (tag + ".log")).open("w") as log:
            proc = subprocess.run(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
        if proc.returncode:
            diagnostic = (out / (tag + ".log")).read_text()[-3000:]
            if tag == "link" and args.opt == "-Os" and "insufficient user stack" in diagnostic:
                diagnostic += "\nTry make ocr-functional OCR_OPT=-Oz with a fresh RUN directory."
            raise RuntimeError(diagnostic)
        return cmd

    commands["link"] = run("link", firmware_command(args.opt, activation=args.activation), out)
    commands["objcopy"] = run("objcopy",["llvm-objcopy","-O","binary","firmware.elf","firmware.bin"],out)
    symbols = subprocess.check_output(["llvm-nm","-n",out/"firmware.elf"],text=True)
    (out/"symbols.txt").write_text(symbols)
    bss = int(re.search(r"^([0-9a-f]+) \w __bss_end$",symbols,re.M)[1],16)
    if bss > 0xb00:
        raise RuntimeError(f"BSS ends at {bss:#x}")

    def compile_one(name):
        a, h, e = PROFILES[name]
        cmd = [ROOT/"tools/eda","verilator","--binary","--timing","--assert","-j","1",
            "--top-module","tb_mlp",f"-GA_ONLY={a}",f"-GRETAIN_A={h}",f"-GDMA_E1={e}",
            "-Wno-fatal","-Wno-WIDTHEXPAND","-Wno-WIDTHTRUNC","-Wno-TIMESCALEMOD",
            "-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=",
            "--Mdir",out/("obj-"+name),"-f","rtl/soc.f",TB,"-o",out/("sim-"+name)]
        return name, run("verilate-"+name,cmd,FRONT_END)

    workers = min(args.jobs, len(PROFILES))
    print(f"building {len(PROFILES)} profiles with {workers} workers (requested {args.jobs})", flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        commands.update(dict(pool.map(compile_one, PROFILES)))
    version = lambda cmd: subprocess.check_output(cmd,text=True).splitlines()[0]
    products = [*("sim-"+p for p in PROFILES),"firmware.elf","firmware.bin"]
    sources = [APP/"model.json", APP/"mlp.c", TB, APP/"job-identified.c", fw/"ram.ld",fw/"start.S",
               fw/"gemm.h",sdk/"host.ld", sdk/"runtime.c",sdk/"memory.c",sdk/"include/da20261.h",sdk/"include/string.h"]
    manifest = {"upstream_commit":lock["da20261"]["commit"],"experiment_commit":revision,
        "experiment_tracked_dirty":dirty,"activation":args.activation,"uci_sha256":lock["uci_sha256"],
        "rtl_sha256":rtl,"profiles":PROFILES,"bss_end":bss,"firmware_bytes":(out/"firmware.bin").stat().st_size,
        "tools":{"verilator":version([ROOT/"tools/eda","verilator","--version"]),
                 "compiler":version(["clang","--version"]),"lld":version(["ld.lld","--version"])},
        "products":{p:sha(out/p) for p in products},"commands":commands,"source_hashes":{p.name:sha(p) for p in sources},
        "filelist_sha256":sha(FRONT_END/"rtl/soc.f")}
    (out/"build.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(f"built three profiles, firmware {manifest['firmware_bytes']} B, BSS ends at {bss:#x}")

if __name__ == "__main__":
    main()
