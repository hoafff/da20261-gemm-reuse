"""Replay the compact OCR evidence against the locked build, workload and simulator markers."""
import argparse
from collections import Counter
from copy import deepcopy
import csv
from functools import partial
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "software/apps/optdigits_mlp"
sys.path.insert(0, str(ROOT / "front-end/dv"))
from env.scoreboard import golden
from sequences.optdigits import bytes_i8, ram_image, read_test
from check_sources import check, sha
from ocr_reference import COUNTERS, REFERENCE_BATCHES as BATCHES, compare

# CSV order. CPU routines boot on the base RTL profile.
MODES = {
    "cpu_scalar": ("base", 2), "cpu_dot4": ("base", 1), "cpu_dot4_pack": ("base", 3),
    "base": ("base", 0), "reload": ("reload", 0), "retain": ("retain", 0),
}
PROFILES = {"base": [0, 0, 0], "reload": [1, 0, 1], "retain": [1, 1, 1]}
REGIONS = ("features", "FC1", "activation", "FC2", "label")
MARKERS = {
    tag: re.compile(tag + " " + " ".join(f"{k}=(?P<{k}>[0-9]+)" for k in keys))
    for tag, keys in (
        ("STAGES", COUNTERS),
        ("TRAFFIC", ("a1", "b1", "c1", "a2", "b2", "c2", "raw", "labels")),
        ("PASS", ("m", "cpu", "aonly", "hold", "e1", "starts", "dones")),
    )
}


def require(test, detail):
    if not test:
        raise ValueError(detail)


def audit_build(folder, *, exact_reference=True):
    lock = json.loads((ROOT / "UPSTREAM.lock").read_text())
    require(json.loads((folder / "UPSTREAM.lock").read_text()) == lock, "archive UPSTREAM.lock")
    build = json.loads((folder / "build.json").read_text())
    require(build.get("upstream_commit") == lock["da20261"]["commit"], "build upstream_commit vs lock")
    require(build.get("uci_sha256") == lock["uci_sha256"], "build uci_sha256 vs lock")
    require({"experiment_commit", "experiment_tracked_dirty"} <= build.keys(), "missing build revision metadata")
    revision, dirty = build["experiment_commit"], build["experiment_tracked_dirty"]
    # This is the tested source revision. A later checkout can audit it using the input hashes.
    require((revision is None and dirty is None) or
            (isinstance(revision, str) and re.fullmatch("[0-9a-fA-F]{40}", revision) and isinstance(dirty, bool)),
            "build experiment_commit and experiment_tracked_dirty must be a full SHA and boolean, or both null")
    products = build["products"]
    expected_products = {"firmware.elf", "firmware.bin", *("sim-" + p for p in PROFILES)}
    require(set(products) == expected_products and
            all(re.fullmatch("[0-9a-f]{64}", value) for value in products.values()), "build products")
    require(sha(folder / "firmware.elf") == products["firmware.elf"], "firmware.elf SHA-256 differs from build")
    if exact_reference:
        require(products["firmware.elf"] == lock["expected_ocr_elf"], "firmware.elf SHA-256 differs from lock")
    require(sha(folder / "firmware.bin") == products["firmware.bin"] and
            0 < (folder / "firmware.bin").stat().st_size == build["firmware_bytes"] <= 4096,
            "firmware.bin hash or size")
    symbols = (folder / "symbols.txt").read_text()
    ends = re.findall(r"^([0-9a-fA-F]+) \w __bss_end$", symbols, re.M)
    require(len(ends) == 1 and int(ends[0], 16) == build["bss_end"] <= 0xb00, "build BSS boundary")

    # check() also verifies the model, UCI archive, MCU blobs and upstream reference mappings.
    require(build["rtl_sha256"] == check(), "build RTL hashes")
    require(build["filelist_sha256"] == sha(ROOT / "front-end/rtl/soc.f"), "build RTL filelist")
    sources = {
        APP: ("model.json", "mlp.c", "job-identified.c"),
        ROOT / "front-end/dv/tb": ("tb_mlp.sv",),
        ROOT / "software/sdk/bsp": ("ram.ld", "start.S", "gemm.h"),
        ROOT / "software/sdk": ("host.ld", "runtime.c", "memory.c"),
        ROOT / "software/sdk/include": ("da20261.h", "string.h"),
    }
    expected_sources = {n: sha(d / n) for d, names in sources.items() for n in names}
    if "activation" not in build:
        # Historical packages were built before selectable activation traversals.
        expected_sources["mlp.c"] = sha(ROOT / "reference/ocr-baseline/mlp.c")
    else:
        flag = "-DMLP_ROWWISE_ACTIVATION"
        require(build["activation"] in ("reference","rowwise") and
                (flag in build["commands"]["link"]) == (build["activation"] == "rowwise"),
                "firmware activation policy and link flags")
    require(build["source_hashes"] == expected_sources,
            "build firmware, model or testbench sources")
    require(build["profiles"] == PROFILES, "build profile parameters")
    for tool in ("verilator", "compiler", "lld"):
        version = build["tools"].get(tool)
        require(isinstance(version, str) and version.strip(), f"missing {tool} version")
    commands = build["commands"]
    for name in ("link", "objcopy", *PROFILES):
        args = commands.get(name)
        require(isinstance(args, list) and len(args) > 1 and all(isinstance(a, str) and a for a in args),
                f"missing build command {name}")
    require(commands["link"][-2:] == ["-o", "firmware.elf"] and
            commands["objcopy"][1:] == ["-O", "binary", "firmware.elf", "firmware.bin"],
            "build firmware commands")
    for name, params in PROFILES.items():
        args = commands[name]
        generics = [f"-G{k}={v}" for k, v in zip(("A_ONLY", "RETAIN_A", "DMA_E1"), params)]
        require(sorted(a for a in args if a.startswith("-G")) == sorted(generics) and
                "--assert" in args and args[-2] == "-o" and Path(args[-1]).name == "sim-" + name,
                f"build command for {name}")
    return products["firmware.elf"]


class Workload:
    """Fixed dataset, independent numeric results and inputs to reconstruct each cold boot."""

    def __init__(self, firmware):
        model = json.loads((APP / "model.json").read_text())
        bitmaps, truth = read_test(APP / "data/uci.zip")
        self.truth = [row[-1] for row in truth]
        self.samples = [golden(row[:-1], model) for row in truth]
        matrices = (model["w1"], model["w2"])
        self.ram = partial(ram_image, firmware, [bytes_i8(w) for w in matrices],
                           [bytes_i8(zip(*w)) for w in matrices], model, bitmaps, truth, negative=False)

        # The negative run flips bit 0 of W1[k,0] at the first nonzero feature of image 0.
        fault = deepcopy(model)
        k = next(i for i, v in enumerate(truth[0][:-1]) if v > 0)
        fault["w1"][k][0] ^= 1
        self.negative, self.negative_label = golden(truth[0][:-1], fault)
        require(self.negative[1] != self.samples[0][0][1], "negative oracle has clean FC1")


def dma_words(n, mode):
    """Word counts for FC1 (64x32) and FC2 (32x10) at the accepted DMA port."""
    profile, cpu = MODES[mode]
    if cpu:
        a1 = b1 = c1 = a2 = b2 = c2 = 0
    else:
        row_panels = (n + 7) // 8
        # Reload reads A once for each 8-column panel. Retain reads each A word once.
        a1 = 16 * n * (1 if profile == "retain" else 4)
        a2 = 8 * n * (1 if profile == "retain" else 2)
        b1 = 512 * row_panels
        # At stride 10 the 8-column panel reads 2/3 words on alternating rows,
        # and the 2-column tail reads one more word on each of the 32 rows.
        b2 = (16 * (2 + 3) + 32) * row_panels
        c1, c2 = 32 * n, 10 * n
    return dict(a1=a1, b1=b1, c1=c1, a2=a2, b2=b2, c2=c2, raw=32*n, labels=n)


def read_markers(log, mode, labels, where):
    lines = [s for s in log.splitlines() if s.partition(" ")[0] in (*MARKERS, "LABEL")]
    require("%Error" not in log and "%Fatal" not in log, f"{where}: simulator failure")
    require(len(lines) == len(labels) + 3 and lines[:-3] == [f"LABEL {y}" for y in labels],
            f"{where}: LABEL or marker count")
    values = {}
    for (tag, pattern), line in zip(MARKERS.items(), lines[-3:], strict=True):
        match = pattern.fullmatch(line)
        require(match, f"{where}: malformed or missing {tag} marker")
        values[tag] = {k: int(v) for k, v in match.groupdict().items()}

    n = len(labels)
    profile, cpu = MODES[mode]
    aonly, hold, e1 = PROFILES[profile]
    jobs = 0 if cpu else 2
    require(values["PASS"] == dict(m=n, cpu=cpu, aonly=aonly, hold=hold, e1=e1, starts=jobs, dones=jobs),
            f"{where}: PASS batch, MCU, profile or job count")
    stages = values["STAGES"]
    require(all(stages[k] > 0 for k in COUNTERS[:-1]) and
            stages["total"] == sum(stages[k] for k in COUNTERS[:-1]), f"{where}: STAGES sum")
    traffic = values["TRAFFIC"]
    expected = dma_words(n, mode)
    for k in expected:
        require(traffic[k] == expected[k], f"{where}: TRAFFIC {k}={traffic[k]}, expected {expected[k]}")
    return stages, traffic


def check_regions(stream, regions, where):
    for name, expected in zip(REGIONS, regions, strict=True):
        require(stream.read(len(expected)) == expected, f"{where}: {name} capture differs from oracle")


def next_row(stream, where):
    line = stream.readline()
    require(line, f"{where}: missing JSONL row")
    return json.loads(line)


def audit_batch(dest, m, workload, elf_digest):
    summary = json.loads((dest / "summary.json").read_text())
    images = summary["images"]
    require(summary["status"] == "PASS" and summary["suite"] == "full" and images == len(workload.truth)
            and 1 <= m <= 32 and summary["batch_size"] == m, f"M={m}: expected a passing full run at this batch size")
    require(summary["negative_control"] == {"control": "changed one active FC1 weight; oracle rejected C1"},
            f"M={m}: negative control summary")
    cases = [(f"batch{i:04d}", i, min(m, images-i)) for i in range(0, images, m)]
    require(summary["batch_sizes"] == [n for _, _, n in cases], f"M={m}: batch sizes")
    require(summary["ELF_sha256"] == elf_digest and set(summary["modes"]) == set(MODES),
            f"M={m}: ELF or modes")
    totals = {mode: {"cycles": Counter(), "traffic": Counter(), "hits": 0} for mode in MODES}
    # Both JSONL streams follow the runner's batch order. Keep only the current six cases.
    with (gzip.open(dest / "runs.jsonl.gz", "rt") as records,
          gzip.open(dest / "logs.jsonl.gz", "rt") as logs,
          gzip.open(dest / "stages.bin.gz", "rb") as captures):
        for tag, start, n in [*cases, ("singleton", 0, 1)]:
            where = f"M={m} {tag}"
            samples = workload.samples[start:start+n]
            regions = [b"".join(s[k] for s, _ in samples) for k in range(len(REGIONS))]
            labels = [label for _, label in samples]
            hits = sum(a == b for a, b in zip(labels, workload.truth[start:start+n], strict=True))
            digest = hashlib.sha256(b"".join(regions)).hexdigest()
            init = {cpu: hashlib.sha256(workload.ram(start, n, cpu)).hexdigest() for cpu in range(4)}
            if tag != "singleton":
                check_regions(captures, regions, where)
            group = {}
            for _ in MODES:
                r = next_row(records, where)
                mode = r["mode"]
                key = f"{tag}-{mode}"
                context = f"M={m} {key}"
                require(r["case"] == tag and mode in MODES and mode not in group, f"{context}: case/mode")
                log_key, log = next_row(logs, context)
                require(log_key == key, f"{context}: log key {log_key}")
                require((r["start"], r["m"], r["labels"], r["hits"], r["observed_sha256"]) ==
                        (start, n, labels, hits, digest), f"{context}: output hash, bounds, labels or hits")
                require(r["init_sha256"] == init[MODES[mode][1]], f"{context}: cold-boot RAM hash")
                stages, traffic = read_markers(log, mode, labels, context)
                require((r["stages"], r["traffic"]) == (stages, traffic), f"{context}: record vs log")
                group[mode] = stages
                data = totals[mode]
                if tag == "singleton":
                    data["singleton"] = stages
                else:
                    if start == 0:
                        data["first_batch"] = stages
                    data["cycles"].update(stages)
                    data["traffic"].update(traffic)
                    data["hits"] += hits
            for k in ("pre", "act", "post"):
                require(group["reload"][k] == group["retain"][k], f"{where}: reload/retain {k}")
        require(not records.readline() and not captures.read(1), f"M={m}: extra records or stage bytes")

        context = f"M={m} negative-retain"
        key, log = next_row(logs, context)
        require(key == "negative-retain" and not logs.readline(), f"{context}: missing or extra log")
        read_markers(log, "retain", [workload.negative_label], context)
        with gzip.open(dest / "negative-stages.bin.gz", "rb") as capture:
            check_regions(capture, workload.negative, context)
            require(not capture.read(1), f"{context}: trailing stage bytes")

    for mode, result in totals.items():
        for field, value in result.items():
            require(value == summary["modes"][mode][field], f"M={m} {mode}: raw {field} vs summary")
    print(f"M={m}: {len(cases)} measured batches, {images} images, six modes, singleton and negative verified")
    return summary


def audit(folder):
    compare(folder, BATCHES)
    with (ROOT / "evidence/reference/ocr-cycles.csv").open() as a, (folder / "cycles.csv").open() as b:
        require(list(csv.reader(a)) == list(csv.reader(b)), "cycle matrix or header")
    elf = audit_build(folder)
    workload = Workload((folder / "firmware.bin").read_bytes())
    for m in BATCHES:
        audit_batch(folder / f"m{m}", m, workload, elf)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "evidence/standalone/ocr")
    audit(parser.parse_args().folder)
