"""Exercise the real Compact writer, issuer, fabric and firmware on either side of write acceptance."""

import argparse
import json
import re
import resource
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research"))
from experiment_capture import archive, save_json, sha, verify_files

E = ROOT / "evidence/compact/preflight/writer-drain"
WORDS = (
    ROOT
    / "evidence/compact/layout/rc-extraction/routed-sram-q/aggressors/word-boot/capture.tar.gz"
)
TOP = "tb_writer_drain"
CASES = (
    "regular",
    "four-stalls",
    "fatal-while-held",
    "accepted-write-error",
    "bad-final-keep",
)


def run(out, bench):
    out.mkdir(parents=True, exist_ok=False)
    with tarfile.open(WORDS) as t:
        old = json.load(t.extractfile("inputs.json"))
        (out / "mode0.hex").write_bytes(t.extractfile("mode0.hex").read())
    verify_files(ROOT, old["compiled_dependencies"])
    cmd = old["command"].copy()
    cmd[0] = str(ROOT / "tools/eda")
    cmd[cmd.index("--top-module") + 1] = TOP
    ix = cmd.index("--Mdir")
    cmd[ix - 1] = str(bench)
    cmd[ix + 1] = str(out / "obj")
    with (out / "build.log").open("w") as log:
        subprocess.run(
            cmd,
            cwd=ROOT / "front-end",
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    save_json(
        out / "inputs.json",
        {
            "hdl": old["compiled_dependencies"],
            "testbench": sha(bench),
            "firmware": sha(out / "mode0.hex"),
            "archive": sha(WORDS),
            "decision": sha(E / "decision.json"),
            "entry": sha(HERE / "boot.py"),
            "command": cmd,
            "verilator": subprocess.check_output(
                [ROOT / "tools/eda", "verilator", "--version"], text=True
            ).strip(),
        },
    )
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for mode in range(len(CASES)):
        with (out / f"case{mode}.log").open("w") as log:
            proc = subprocess.run(
                [
                    out / "obj" / ("V" + TOP),
                    f"+IMAGE={out / 'mode0.hex'}",
                    f"+CASE={mode}",
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=30,
            )
        print(CASES[mode], proc.returncode, flush=True)
        if proc.returncode:
            raise RuntimeError((out / f"case{mode}.log").read_text()[-1600:])


def review(folder):
    m = json.loads((folder / "inputs.json").read_bytes())
    verify_files(ROOT, m["hdl"])
    if (m["testbench"], m["entry"], m["archive"], m["decision"]) != (
        sha(HERE / "tb.sv"),
        sha(HERE / "boot.py"),
        sha(WORDS),
        sha(E / "decision.json"),
    ):
        raise ValueError("Sources differ")
    with tarfile.open(WORDS) as t:
        if (
            t.extractfile("mode0.hex").read() != (folder / "mode0.hex").read_bytes()
            or sha(folder / "mode0.hex") != m["firmware"]
        ):
            raise ValueError("Different firmware")
        baseline = t.extractfile("mode0.log").read().decode()
    out = {}
    for mode, label in enumerate(CASES):
        log = (folder / f"case{mode}.log").read_text()
        (end,) = re.findall(r"^DRAIN_END (.+)$", log, re.M)
        values = dict(field.split("=", 1) for field in end.split())
        nums = {k: int(v, 16 if k in ("error", "C") else 10) for k, v in values.items()}
        error, active = (
            (0, mode != 4) if mode < 2 else (0x11 if mode == 3 else 0x13, mode != 4)
        )
        expected = {
            "case": mode,
            "firmware": 13 if error else 0,
            "writes": int(active),
            "late": int(mode == 2),
            "responses": int(active),
            "stalls": 4 if mode in (1, 2) else 0,
            "commits": int(not error),
            "done": int(not error),
            "error": error,
            "pending": 2 if error else 0,
            "debt": 0,
            "C": 0xFFFFFFFC if active else 0x12345678,
        }
        if {
            k: v for k, v in nums.items() if k != "cycles"
        } != expected or "%Fatal" in log:
            raise ValueError(label)
        rows = re.findall(
            r"^(NATIVE|RAM_WRITE|WRITE_RESPONSE|FIRST_ERROR) cycle=(\d+) (.+)$",
            log,
            re.M,
        )
        events = {k: (int(c), detail) for k, c, detail in rows}
        if len(rows) != len(events) or set(events) != {"NATIVE"} | (
            {"RAM_WRITE", "WRITE_RESPONSE"} if active else set()
        ) | ({"FIRST_ERROR"} if error else set()):
            raise ValueError(f"Incomplete events: {label}")
        if mode == 0:
            if not re.search(
                rf"^END_BOOT code=0 cycles={nums['cycles']}\b", baseline, re.M
            ) or not re.search(
                rf"^C cycle={events['RAM_WRITE'][0]} addr=00003200 value=-4$",
                baseline,
                re.M,
            ):
                raise ValueError(
                    "Positive write or instruction timing differs from the independent Q28 boot"
                )
        if active and events["WRITE_RESPONSE"][0] != events["RAM_WRITE"][0] + 1:
            raise ValueError("Response ownership")
        if mode == 2 and not (
            events["NATIVE"][0] < events["FIRST_ERROR"][0] < events["RAM_WRITE"][0]
        ):
            raise ValueError("Missed held-write boundary")
        if mode == 3 and events["FIRST_ERROR"][0] != events["WRITE_RESPONSE"][0]:
            raise ValueError("Missed accepted-write boundary")
        if mode == 4 and events["NATIVE"][0] != events["FIRST_ERROR"][0]:
            raise ValueError("Missed native boundary")
        out[label] = {
            "outcome": nums,
            "edges": {k: {"cycle": v[0], "signals": v[1]} for k, v in events.items()},
        }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path)
    p.add_argument("--capture", type=Path)
    a = p.parse_args()
    if a.run:
        run(a.run.resolve(), HERE / "tb.sv")
        review(a.run)
    elif a.capture:
        s = review(a.capture)
        dest = E / "boots.tar.gz"
        if dest.exists() or (E / "result.json").exists():
            raise ValueError("Evidence exists")
        archive(
            a.capture,
            [
                "inputs.json",
                "build.log",
                "mode0.hex",
                *[f"case{i}.log" for i in range(len(CASES))],
            ],
            dest,
        )
        save_json(E / "result.json", s)
    else:
        with tempfile.TemporaryDirectory() as d, tarfile.open(E / "boots.tar.gz") as t:
            t.extractall(d, filter="data")
            if review(Path(d)) != json.loads((E / "result.json").read_bytes()):
                raise ValueError("Replay differs")
    print("WRITER_DRAIN_CHECK")
