"""Check the locked r4.5 reference, pristine MCU, active filelist and OCR inputs offline."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT_END = ROOT / "front-end"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check():
    lock = json.loads((ROOT / "UPSTREAM.lock").read_text())
    ref = json.loads((ROOT / lock["reference_manifest"]).read_text())
    vendor = json.loads((ROOT / lock["mcu_blob_lock"]).read_text())
    if set(ref["rtl_files_sha256"]) != set(lock["reference_paths"]):
        raise ValueError("reference path mapping is incomplete")
    for original, digest in ref["rtl_files_sha256"].items():
        # The imported lock and HDL filelist use front-end-relative RTL identifiers.
        target = Path(lock["reference_paths"][original])
        base = FRONT_END if target.parts[0] == "rtl" else ROOT
        if sha(base / target) != digest:
            raise ValueError(f"r4.5 reference differs at {original}")
    for name, expected in vendor["files"].items():
        data = (ROOT / "vendor/mcu-8355" / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != expected:
            raise ValueError(f"vendor blob differs at {name}")
    filelist = (FRONT_END / "rtl/soc.f").read_text().splitlines()
    inc = "+incdir+rtl/mcu/defines"
    if filelist.count(inc) != 1:
        raise ValueError("MCU header directory missing or duplicated")
    sources = [p for p in filelist if p != inc]
    if sha(FRONT_END / "rtl/compact/instruction_decoder.v") != (
            "49a482398e493ef885627f567a290c7c64a213e7e98d5e965235d56384136a32"):
        raise ValueError("Compact LOAD/STORE decoder differs from reviewed revision")
    replacements = {
        "rtl/mcu/core/instruction_decoder.v": "rtl/compact/instruction_decoder.v",
        "rtl/gemm/compute/r4_core.sv": "rtl/compact/r4_core.sv",
        "rtl/gemm/dma/reader/r4_reader.sv": "rtl/compact/r4_reader.sv",
        "rtl/macros/r4_operand_sram.sv": "rtl/sky130/r4_operand_sram.sv",
        "rtl/macros/r4_system_sram.sv": "rtl/sky130/r4_system_sram.sv",
    }
    compact = (FRONT_END / "rtl/compact.f").read_text().splitlines()
    if compact != ["+incdir+rtl/compact", *(replacements.get(p, p) for p in filelist)]:
        raise ValueError("Compact filelist differs from the five intended substitutions")
    expected = {p.relative_to(FRONT_END).as_posix() for ext in ("*.v","*.sv") for p in (FRONT_END/"rtl").rglob(ext)}
    if (len(sources) != len(set(sources)) or set(replacements) - set(sources)
            or not set(replacements.values()).issubset(expected)
            or set(sources) != expected - set(replacements.values())):
        raise ValueError("RTL filelist omits or duplicates an active module")
    app = ROOT / "software/apps/optdigits_mlp"
    stock = (ROOT / "software/sdk/bsp/job.c").read_text()
    guard = "#if !defined(R4_DEMO45) || defined(DA20261_RESEARCH_ABI)\n    /* Explicitly supported by the historical reload/hold experiment runner. */"
    updated = guard.replace("DA20261_RESEARCH_ABI", "MLP_RESEARCH_ABI")
    if stock.count(guard) != 1 or (app / "job-identified.c").read_text() != stock.replace(guard, updated):
        raise ValueError("OCR firmware driver drifted from the one opt-in ABI guard")
    for name, key in (("model.json","model_sha256"),("data/uci.zip","uci_sha256")):
        if sha(app / name) != lock[key]:
            raise ValueError(f"changed {name}")
    print(f"r4.5 reference {len(ref['rtl_files_sha256'])}, vendor blobs {len(vendor['files'])}, modular RTL units {len(sources)}, model and UCI OK")
    return {p: sha(FRONT_END / p) for p in sorted([*sources, "rtl/mcu/defines/riscv_core_defines.vh"])}

if __name__ == "__main__":
    check()
