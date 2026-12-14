"""Re-read the archived physical SoC runs and the linker refusal for the activation study."""
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from run import measurements, sha

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[1] / "evidence/compact/activation"


def read_archive(archive):
    plans = {
        "Os/baseline": (1, 2, 3, 8, 32), "Os/byte-rows": (1, 2, 3, 8, 32),
        "Os/packed": (8, 32), "Os/baseline-noinline": (8, 32), "Os/packed-noinline": (),
    }
    for name in ("baseline", "packed", "baseline-noinline", "packed-noinline"):
        plans["Oz/" + name] = (8, 32)
    products, cases = {}, []
    with tempfile.TemporaryDirectory() as temp, tarfile.open(archive, "r:gz") as tar:
        root = Path(temp)
        tar.extractall(root, filter="data")
        for key, batches in plans.items():
            prod = root / key
            if {p.name for p in prod.glob("m[0-9]*")} != {f"m{n}" for n in batches}:
                raise ValueError(f"{key}: missing or unexpected batch")
            if not batches:
                end = re.search(r"^\s*([0-9a-f]+)\s+[^\n]+ __bss_end = \.$", (prod/"firmware.map").read_text(), re.M)
                if not end or int(end[1], 16) <= 0xb00 or "insufficient user stack" not in (prod/"link.log").read_text():
                    raise ValueError(f"{key}: missing evidence for stack refusal")
                products[key] = {"status": "infeasible_stack", "bss_end": int(end[1], 16), "maximum_bss_end": 0xb00}
                continue
            symbols = subprocess.check_output(["llvm-nm", "-n", prod/"firmware.elf"], text=True)
            bss = int(re.search(r"^([0-9a-f]+) \w __bss_end$", symbols, re.M)[1], 16)
            if bss > 0xb00:
                raise ValueError(f"{key}: firmware no longer fits")
            binary_hash = sha(prod/"firmware.bin")
            products[key] = {"status": "measured", "bss_end": bss, "bytes": (prod/"firmware.bin").stat().st_size,
                             "elf_sha256": sha(prod/"firmware.elf"), "bin_sha256": binary_hash}
            for n in batches:
                case = prod / f"m{n}"
                result = measurements(case, key.split("/")[1].startswith("packed"))
                if not (result["firmware_bin_sha256"] == binary_hash and result["images"] == 1797
                        and result["max_batch"] == n and result["batches"] == (1797+n-1)//n
                        and result["correct_classifications"] == 1733 and result["tensors_per_batch"] == 5
                        and "tensor mismatch marker=3" in (case/"negative.log").read_text()):
                    raise ValueError(f"{case}: firmware, inputs, oracle or negative control mismatch")
                cases.append({"name": key + "/" + case.name, "product": key, **result})
    return products, cases


if __name__ == "__main__":
    archive = EVIDENCE / "boots.tar.gz"
    saved = json.loads((EVIDENCE/"results.json").read_text())
    if sha(archive) != saved["archive_sha256"]:
        raise ValueError("raw archive digest mismatch")
    products, cases = read_archive(archive)
    if (products, cases) != (saved["products"], saved["cases"]):
        raise ValueError("replayed results differ from the saved evidence")
    print(f"{len(cases)} configuration/batch comparisons and the rejected image verified")
