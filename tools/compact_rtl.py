"""Run the A1-Compact front-end checks in a new directory. Never run physical design."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone

import compact_transactions as transactions
import compact_progress as progress

ROOT = Path(__file__).resolve().parents[1]
FE = ROOT / "front-end"
EDA = ROOT / "tools/eda"
MODELS = ["vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
          "vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v"]
PARAMS = {"A_ONLY": 1, "RETAIN_A": 1, "DMA_E1": 1}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    paths = [ROOT / name for name in MODELS + [
        "report/vplan/compact-lint-baseline.txt",
        "Makefile", "tools/compact_rtl.py", "tools/compact_progress.py", "tools/compact_transactions.py", "tools/check_sources.py", "tools/eda", "UPSTREAM.lock",
        "research/experiment_capture.py", "research/dispatch.py", "research/activation/run.py",
        "evidence/compact/dispatch/runs.tar.gz", "evidence/compact/dispatch/result.json",
        "evidence/standalone/ocr/firmware.bin", "evidence/standalone/ocr/build.json",
        "evidence/compact/preflight/decision.json", "evidence/compact/preflight/reader-boundary/decision.json",
        "evidence/compact/preflight/writer-drain/panels/decision.json",
        "evidence/compact/preflight/writer-drain/panels/recovery-decision.json",
    ]]
    for directory in ["front-end/rtl", "front-end/formal", "front-end/dv", "software/sdk",
                      "software/apps/optdigits_mlp", "research/writer-drain"]:
        paths.extend(p for p in (ROOT / directory).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".md")
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(paths)}


def report(out):
    """Check observed bin counts, results and negative controls beyond process return codes."""
    def require(ok, label):
        if not ok:
            raise ValueError(f"Incomplete Compact regression: {label}")

    def log(name):
        return (out / (name + ".log")).read_text()

    def data(name):
        return json.loads((out / name).read_text())

    formal = log("compact-formal")
    for name, expected in [("compact-formal", 5), ("apb-prove", 1), ("apb-cover", 1)]:
        require(log(name).count("DONE (PASS, rc=0)") == expected, name)
    for name, raw, expected in [("compact_addr_formal", formal, 2), ("issuer_e2_formal", formal, 7),
                                ("apb_bridge_phase", log("apb-cover"), 9)]:
        hit = {ln.split(" at ", 1)[-1] for ln in raw.splitlines()
               if "Reached cover statement" in ln and name in ln}
        require(len(hit) == expected, f"{name} cover {len(hit)}/{expected}")
    require("permission_cells=5600 states=7 launches=2" in log("csr"), "CSR")
    require("CONTRACT_PASS sdk_reject=1 apb_low=1 jobs=4 irqs=1 signed=3" in log("contract"), "contract")
    require("PANEL_CHECK" in log("panels"), "recovery")
    for case, count in ((2, 65), (4, 64)):
        msg = log(f"panels/case{case}")
        require("code=13 addr=00000000 info=ff017004 csr_panels=01000401" in msg
                and f"writes={count} panel=1" in msg and "HALT_TRAP" in msg and "C_RECOVERY" in msg,
                f"partial C, case {case}")
    require("All paired RAM images, mode witnesses and stage counters reproduced." in log("dispatch-replay"),
            "dispatch replay")
    require("PREFLIGHT_PASS shapes=131072 boundary=618" in log("compact-preflight")
            and "wrap32 1 PREFLIGHT_MISMATCH" in log("compact-preflight"), "admission")
    rb = data("compact/reader-boundary/result.json")
    require(rb["full_shapes"]["jobs"] == 131072 and rb["directed"]["jobs"] == 925
            and rb["exit_codes"] == {"native": 0, "overrun": 1}, "reader")
    blocks = data("compact/blocks/summary.json")
    require(set(blocks) == {"physical-ports", "fast-e1", "fast-e2", "compact-native",
                            "compact-soc", "compact-ocr"}, "block suite")
    for key, pattern in [("physical-ports", "banks=8 masks=16"), ("fast-e1", "TK=64 E1=1 checks=441"),
                         ("compact-native", "TK=64 retain=1"), ("compact-soc", "jobs=16 irqs=8")]:
        require(pattern in blocks[key], key)
    require("COMPACT_AGU_PASS code=14 accepted=0 debt=0" in log("compact/blocks/compact-soc/agu"), "AGU")
    ocr = data("compact/blocks/compact-ocr/result.json")
    require((ocr["images"], ocr["batches"], ocr["labels_matching_oracle"], ocr["correct_classifications"],
             ocr["marker_1_to_6_cycles"]) == (1797, 57, 1797, 1733, 4000450), "reference OCR")
    require("tensor mismatch marker=3" in log("compact/blocks/compact-ocr/negative"), "negative FC1")
    current = Counter(line for line in log("lint").splitlines() if line.startswith("%Warning-"))
    baseline = Counter((ROOT / "report/vplan/compact-lint-baseline.txt").read_text().splitlines())
    require(not current - baseline, f"new lint warnings {list((current - baseline).elements())[:3]}")
    diagnostics = Counter(re.findall(r"^%Warning-([^:]+):", log("lint"), re.M))
    return {"transactions": transactions.review(log), "progress": progress.review(log), "blocks": blocks, "ocr": ocr, "lint_counts": dict(sorted(diagnostics.items())),
            "lint_review": "OPEN" if diagnostics else "NO_WARNINGS_OBSERVED",
            "rtl_signoff": "NOT_EVALUATED"}


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    meta = {"profile": "A1-Compact", "parameters": PARAMS, "filelist": "front-end/rtl/compact.f",
            "input_sha256": inputs(), "commands": [], "result": "INCOMPLETE"}

    def save():
        (out / "run.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    def step(name, cmd, cwd=ROOT, *, expected_failure=None):
        args = list(map(str, cmd))
        entry = {"name": name, "cwd": str(cwd.relative_to(ROOT)) if cwd.is_relative_to(ROOT) else str(cwd), "argv": args,
                 "started": datetime.now(timezone.utc).isoformat()}
        meta["commands"].append(entry)
        save()
        print(name, flush=True)
        path = out / (name + ".log")
        with path.open("xb") as f:
            proc = subprocess.run(args, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
        entry.update(exit=proc.returncode, sha256=sha(path))
        save()
        if expected_failure is not None:
            if proc.returncode != 1:
                raise RuntimeError(f"{name} expected controlled failure exit 1, got {proc.returncode}")
            transactions.check_negative(path.read_text(), expected_failure)
            entry["expected_failure"] = expected_failure
            save()
        elif proc.returncode:
            raise RuntimeError(f"{name} failed, see {path}")

    try:
        meta["git"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        meta["working_tree"] = subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True).splitlines()
        for prog, option in [("verilator", "--version"), ("yosys", "-V"), ("sby", "--version")]:
            step(prog, [EDA, prog, option])
        py = [sys.executable, "-B"]
        step("sources", py + ["tools/check_sources.py"])
        step("lint", [EDA, "verilator", "--lint-only", "--timing", "--timescale", "1ns/1ps",
                      "--assert", "--top-module", "r4_soc", "-Wall", "-Wno-fatal",
                      *[f"-G{k}={v}" for k, v in PARAMS.items()], "-DR4_MACRO_SIM",
                      "-f", "rtl/compact.f", *["../" + path for path in MODELS]], FE)
        step("contract-fw", py + ["software/sdk/da20261.py", "build", "--research-abi",
                                  "front-end/dv/sequences/compact_contract.c", "--out", out / "contract-fw"])
        fw, = (out / "contract-fw").glob("da20261-build-*")
        meta["contract_firmware"] = json.loads((fw / "manifest.json").read_text())["firmware"]
        top = "tb_compact_contract"
        step("contract-build", [EDA, "verilator", "--binary", "--timing", "--assert", "-j", "1",
                                "--top-module", top, "-Wno-fatal", "-MAKEFLAGS",
                                "VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE= OPT_FAST=-O0 OPT_SLOW=-O0",
                                "--Mdir", out / "contract-obj", "--timescale", "1ns/1ps", "-Idv/tb",
                                "-DR4_MACRO_SIM", "-f", "rtl/compact.f", *["../" + path for path in MODELS],
                                "dv/tb/" + top + ".sv"], FE)
        step("contract", [out / "contract-obj" / ("V" + top), "+IMAGE=" + str(fw / "ram.hex")])
        meta["transaction_images"] = transactions.execute(out, step, EDA, MODELS)
        for task in ("prove", "cover"):
            step("apb-" + task, [EDA, "sby", "-d", out / ("apb-" + task), "apb_bridge_phase.sby", task],
                 FE / "formal")
        step("csr", py + ["front-end/dv/tests/blocks.py", "--case", "csr-research", "--out", out / "csr"])
        for name in ("compact-formal", "compact-preflight", "compact-blocks", "compact-reader-boundary"):
            step(name, ["make", "-j1", name, "RUN=" + str(out)])
        step("panels", py + ["research/writer-drain/panels.py", "--run", out / "panels"])
        step("dispatch-replay", py + ["research/dispatch.py", "--review", "evidence/compact/dispatch"])
        meta["progress"] = progress.run(out, step, EDA, MODELS)
        meta["observations"] = report(out)
        if meta["input_sha256"] != inputs():
            raise ValueError("Design or verification inputs changed during execution")
        meta["result"] = "CHECKS_PASSED"
    except Exception as exc:
        meta.update(result="FAILED", reason=str(exc))
        raise
    finally:
        save()
    print("CHECKS_PASSED", out / "run.json", "review lint and outstanding vPlan items separately")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    run(cli.parse_args().out.resolve())
