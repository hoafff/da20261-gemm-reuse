"""Check actual Compact DMA reads and input frames against the row-major oracle."""

import argparse
import fcntl
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve()
COMPACT = ROOT / "front-end/rtl/compact"
READER = COMPACT / "r4_reader.sv"
ISSUER = ROOT / "front-end/rtl/gemm/dma/issuer/r4_issuer.sv"
TOP = "compact_reader_boundary"
WRAPPER = ROOT / f"front-end/dv/tb/{TOP}.sv"
BENCH = HERE.with_suffix(".cpp")
EVIDENCE = ROOT / "evidence/compact/preflight/reader-boundary"
TOOL = ROOT / "tools/eda"
MARK = "!end_frame && !waiting && !hit"
FAILURE = r"AGU_BAD m=1 n=1 k=8 cycle=\d+ object=A address=0x2000 accepted_reads=2"
FIELDS = {
    "jobs",
    "cycles",
    "reads",
    "beats",
    "writes",
    "held",
    "competing_writes",
    "output_stalls",
    "replacement",
    "final_word",
    "bank_crossings",
    "retained_frames",
    "reloaded_frames",
    "panel15",
    "chunk1",
    "last_keep1",
    "last_keep2",
    "last_keep3",
    "last_keep4",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    paths = (
        READER,
        COMPACT / "r4_a_pack.svh",
        ISSUER,
        WRAPPER,
        BENCH,
        HERE,
        EVIDENCE / "decision.json",
        TOOL,
    )
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def counts(line, prefix, jobs):
    if not line.startswith(prefix + " "):
        raise ValueError(f"Missing row header {prefix}")
    pairs = line[len(prefix) + 1 :].split()
    fields = {k: int(v) for k, v in (item.split("=") for item in pairs)}
    if len(fields) != len(pairs) or set(fields) != FIELDS or min(fields.values()) < 0:
        raise ValueError("Bad coverage record")
    if (
        fields["jobs"] != jobs
        or sum(fields[f"last_keep{i}"] for i in range(1, 5)) != jobs
    ):
        raise ValueError(
            "Jobs and final streams must each cover the requested descriptors"
        )
    return fields


def measurements(raw, full):
    directed = counts((raw / "native.log").read_text().strip(), "STRESS", 925)
    if not all(directed.values()):
        raise ValueError("Missing directed coverage")
    negative = (raw / "overrun.log").read_text().strip()
    if not re.fullmatch(FAILURE, negative):
        raise ValueError(f"Incorrect mutant observation: {negative}")
    data = {"directed": directed, "mutation": negative}
    if full:
        rows = (raw / "rows.log").read_text().splitlines()
        if len(rows) != 32:
            raise ValueError("Expected one independent sweep per M")
        total = Counter()
        for m, line in enumerate(rows, 1):
            total.update(counts(line, f"M={m} SWEEP", 32 * 128))
        no_stress = {"writes", "output_stalls", "held", "competing_writes"}
        if any(total[k] for k in no_stress) or any(
            total[k] == 0 for k in FIELDS - no_stress - {"replacement"}
        ):
            raise ValueError("Unexpected full-shape coverage")
        data.update(full_shapes=dict(total), rows_sha256=digest(raw / "rows.log"))
    return data


def compile_variant(out, variant, reader):
    build = out / variant
    cmd = [
        TOOL,
        "verilator",
        "--cc",
        "--exe",
        "--build",
        "-j",
        "1",
        "--assert",
        "-Wno-fatal",
        "--top-module",
        TOP,
        "--Mdir",
        build,
        f"-I{COMPACT}",
        reader,
        ISSUER,
        WRAPPER,
        BENCH,
    ]
    with (out / f"{variant}.build.log").open("w") as log:
        subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    return build / ("V" + TOP)


def run(out, full):
    text = READER.read_text()
    if text.count(MARK) != 1:
        raise ValueError("Review prefetch mutation against the current source")
    mutation = text.replace(MARK, "!waiting && !hit")
    provenance = {
        "sources": sources(),
        "mutant_sha256": hashlib.sha256(mutation.encode()).hexdigest(),
        "verilator": subprocess.check_output(
            [TOOL, "verilator", "--version"], text=True
        ).strip(),
        "compiler": subprocess.check_output(
            [TOOL, "g++", "--version"], text=True
        ).splitlines()[0],
        "reader_parameters": {"A_ONLY": 1, "RETAIN_A": 1},
        "issuer_parameters": {"E1": 1, "TK": 64},
    }
    source_record = out / "sources.json"
    if source_record.exists():
        if json.loads(source_record.read_text()) != provenance:
            raise ValueError("Inputs changed; select a separate output directory")
    else:
        if {p.name for p in out.iterdir()} - {"lock"}:
            raise ValueError(
                "Select a fresh output directory or one with matching provenance"
            )
        write_json(source_record, provenance)
    mutant = out / READER.name
    mutant.write_text(mutation)
    for variant, dut, status in (("native", READER, 0), ("overrun", mutant, 1)):
        binary = compile_variant(out, variant, dut)
        p = subprocess.run(
            [binary, "--directed"], capture_output=True, text=True, check=False
        )
        (out / f"{variant}.log").write_text(p.stdout + p.stderr)
        if p.returncode != status:
            raise RuntimeError(f"{variant} exited {p.returncode}: {p.stdout}{p.stderr}")
    print(measurements(out, False), flush=True)
    if full:
        shards = out / "shards"
        shards.mkdir(exist_ok=True)
        lines = []
        for m in range(1, 33):
            row = shards / f"{m:02d}.log"
            if row.exists():
                line = row.read_text().strip()
            else:
                p = subprocess.run(
                    [out / "native" / ("V" + TOP), "--row", str(m)],
                    check=True,
                    stdout=subprocess.PIPE,
                    text=True,
                )
                line = p.stdout.strip()
            counts(line, f"M={m} SWEEP", 32 * 128)
            if not row.exists():
                tmp = row.with_suffix(".tmp")
                tmp.write_text(line + "\n")
                tmp.replace(row)
            lines.append(line)
            print(line, flush=True)
        (out / "rows.log").write_text("\n".join(lines) + "\n")
    if sources() != provenance["sources"]:
        raise ValueError("Source changed during measurement")
    result = dict(
        provenance, **measurements(out, full), exit_codes={"native": 0, "overrun": 1}
    )
    write_json(out / ("result.json" if full else "directed.json"), result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument(
        "--out", type=Path, help="Fresh run or resume a run with identical inputs"
    )
    command.add_argument(
        "--replay",
        type=Path,
        help="Check complete archived logs, counters and input hashes",
    )
    parser.add_argument(
        "--directed-only",
        action="store_true",
        help="Run the controls and 925 directed jobs",
    )
    args = parser.parse_args()
    if args.out:
        dest = args.out.resolve()
        dest.mkdir(exist_ok=True, parents=True)
        with (dest / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(dest, not args.directed_only)
    else:
        result = json.loads((args.replay / "result.json").read_text())
        facts = measurements(args.replay, True)
        if result["sources"] != sources() or any(
            result[k] != v for k, v in facts.items()
        ):
            raise ValueError("Archived logs or source hashes disagree")
        if result["exit_codes"] != {"native": 0, "overrun": 1}:
            raise ValueError("Unexpected recorded return codes")
    print("READER_BOUNDARY_PASS")
