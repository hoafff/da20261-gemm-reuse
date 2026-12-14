"""Target a single RTL change per local proof in an isolated directory, without changing DUT files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
FORMAL = ROOT / "front-end/formal"
MUTANTS = {
    "fabric": ("r4_fabric.sv", "fetch_req_ready = rst_n && !collision", "fetch_req_ready = rst_n", 43),
    "reader_wait": ("r4_reader.sv", "state<=GATHER;\n                end\n                GATHER:",
                    "state<=CREDIT;\n                end\n                GATHER:", 20),
    "writer_wait": ("r4_writer.sv", "assign ordy = rst_n && live", "assign ordy = 1'b0 && live", 31),
    "core_steps": ("r4_core.sv", "remain<=required;", "remain<=0;", 34),
    "fifo2": ("rv_fifo.sv", "((count<DEPTH)||pop)", "(count<DEPTH)", 23),
    "fifo8": ("rv_fifo.sv", "((count<DEPTH)||pop)", "(count<DEPTH)", 23),
    # Test the strict decoder property against the exact locked RTL, no artificial mutation.
    "decode": ("instruction_decoder.v", "", "", (10,13)),
}


def require(value, why):
    if not value:
        raise ValueError("Mutation " + why)


def case(unit):
    filename, old, new, line = MUTANTS[unit]
    top = "compact_" + ("fifo" if unit.startswith("fifo") else unit)
    spec = (FORMAL / (top + ".sby")).read_text()
    script, sources = spec.split("[script]\n")[1].split("[files]\n")
    script = script.replace("large: ", "") if unit == "fifo8" else re.sub("^large: .*\n", "", script, flags=re.M)
    data = {}
    for item in sources.splitlines():
        path = FORMAL / item
        if unit == "decode" and item in ("instruction_decoder.v", "riscv_core_defines.vh"):
            path = ROOT / "front-end/rtl/mcu" / ("core" if item.endswith(".v") else "defines") / item
        data[path.name] = path.read_bytes()
    if old:
        require(data[filename].count(old.encode()) == 1, "source drift " + unit)
        data[filename] = data[filename].replace(old.encode(), new.encode())
    deck = "[options]\nmode bmc\ndepth 14\n[engines]\nsmtbmc yices\n[script]\n" + script + "[files]\n"
    data["test.sby"] = (deck + "\n".join(data) + "\n").encode()
    return data, top, line if isinstance(line,tuple) else (line,)


def check(unit, log, rc):
    _, top, lines = case(unit)
    require(rc == 2 and log.count("DONE (FAIL, rc=2)") == 1 and "BMC failed!" in log, unit + " result")
    first = next((s for s in log.splitlines() if "Assert failed in " in s), "")
    require(any(f"{top}.sv:{n}." in first for n in lines), unit + " wrong property " + first)
    return first.split("Assert failed in ")[1]


def verify(archive):
    manifest = json.loads(archive.read("manifest.json"))
    require(set(manifest) == set(MUTANTS), "inventory")
    for unit in MUTANTS:
        data, _, _ = case(unit)
        record = manifest[unit]
        log = archive.read(unit + "/sim.log")
        trace = archive.read(unit + "/trace.vcd")
        require(record["target"] == check(unit,log.decode(),record["exit"]), "target " + unit)
        require(record["files"] == {k:sha256(v).hexdigest() for k,v in
                                   {**data, "sim.log":log, "trace.vcd":trace}.items()}, "digest " + unit)
        require(b"$enddefinitions" in trace, "trace " + unit)
    print("7 counterexamples hit their intended local assertions, including the locked decoder")


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    metadata = {}
    with ZipFile(out / "mutations.zip", "x", ZIP_DEFLATED) as z:
        for unit in MUTANTS:
            data, _, _ = case(unit)
            folder = out / unit
            folder.mkdir()
            for name, payload in data.items():
                (folder / name).write_bytes(payload)
            args = ["tools/eda","sby","-d","work","test.sby"]
            result = subprocess.run([ROOT / args[0], *args[1:]], cwd=folder,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            (folder / "sim.log").write_bytes(result.stdout)
            target = check(unit, result.stdout.decode(), result.returncode)
            print(unit, target, flush=True)
            for name, raw in [("sim.log", result.stdout),
                              ("trace.vcd",(folder / "work/engine_0/trace.vcd").read_bytes())]:
                data[name] = raw
                z.writestr(unit + "/" + name, raw)
            metadata[unit] = dict(argv=args, exit=result.returncode, target=target,
                                  files={k:sha256(v).hexdigest() for k,v in data.items()})
        z.writestr("manifest.json", json.dumps(metadata, indent=2))
    with ZipFile(out / "mutations.zip") as archive:
        verify(archive)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    run(cli.parse_args().out.resolve())
