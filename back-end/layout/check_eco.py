"""Compare original cell input drivers in two OpenROAD DEFs across a buffer/CTS ECO."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
TECH = ROOT / "back-end/tech/sky130"


def entries(text, section):
    body = re.search(rf"(?ms)^{section} (\d+) ;\s*(.*?)^END {section}\s*$", text)
    items = re.findall(r"(?ms)^\s*- (\S+) (.*?);", body[2])
    if len(items) != int(body[1]):
        raise ValueError(f"incomplete {section}")
    return items


def directions(lefs):
    pins = {}
    for path in lefs:
        for name, body in re.findall(r"(?ms)^[ \t]*MACRO (\w+)\s+(.*?)^[ \t]*END[ \t]+\1\s*$", path.read_text()):
            pins[name] = {p: d for p, d in re.findall(r"(?m)^\s*PIN (\S+)\s+\s*DIRECTION (\w+)", body)}
    return pins


def liberty_functions():
    text = (TECH/"lib/sky130_ss_1.62_125_nldm.lib").read_text()
    groups = re.split(r"(?m)^  cell \((\w+)\) \{", text)
    signatures = {}
    for name, body in zip(groups[1::2], groups[2::2]):
        attributes = re.findall(r'(?m)^\s*(?:ff\s*\([^)]*\)|(?:next_state|clocked_on|clear|preset|clear_preset_var[12])\s*:\s*[^;]+)', body)
        pins = re.split(r"(?m)^    pin \((\w+)\) \{", body)
        functions = {p: re.findall(r'(?m)^      (?:direction|function)\s*:\s*([^;]+)', v)
                     for p, v in zip(pins[1::2], pins[2::2])}
        signatures[name] = (attributes, functions)
    return signatures


def observe(path, pin_dirs, original=None):
    text = path.read_text()
    cells = {n: v.split()[0] for n, v in entries(text, "COMPONENTS")}
    fixed = cells if original is None else original
    if missing := fixed.keys() - cells.keys():
        raise ValueError(f"original instance disappeared: {min(missing)}")
    changed = {n: (m, cells[n]) for n, m in fixed.items() if m != cells[n]}
    funcs = liberty_functions()
    for a, b in set(changed.values()):
        if not funcs[a][1] or funcs[a] != funcs[b]:
            raise ValueError(f"functional signature differs between {a} and {b}")
    extra = cells.keys() - fixed.keys()
    for name in extra:
        master = cells[name]
        if master in {"TIEHI", "TIELO"}:
            continue
        if master not in {"BUFX2", "BUFX4", "BUFX8", "BUFX16", "CLKBUFX2", "CLKBUFX4", "CLKBUFX8"}:
            raise ValueError(f"unexpected added cell {name}/{master}")
        if funcs[master][1].get("Y") != ["output", '"A"']:
            raise ValueError(f"{master} lacks verified noninverting Y=A function")
    ports = {n: re.search(r"\+ DIRECTION (\w+)", v)[1] for n, v in entries(text, "PINS")
             if "+ USE SIGNAL" in v or "+ USE CLOCK" in v}
    drivers, inputs, buffer_inputs = {}, {}, {}
    for net, body in entries(text, "NETS"):
        drive = []
        for inst, pin in re.findall(r"\( (\S+) (\S+) \)", body.split(" + ")[0]):
            if inst == "PIN":
                if pin not in ports:
                    continue
                source = ports[pin] == "INPUT"
            else:
                source = pin_dirs[cells[inst]][pin] == "OUTPUT"
            if source:
                drive.append((inst, pin))
            elif inst in extra:
                buffer_inputs[inst] = net
            else:
                inputs[inst, pin] = net
        if len(drive) > 1:
            raise ValueError(f"multiple drivers on {net}")
        if drive:
            drivers[net] = drive[0]
        elif net in ("one_", "zero_"):
            drivers[net] = ("constant", "1" if net == "one_" else "0")

    def origin(net):
        seen = set()
        while True:
            if net in seen:
                raise ValueError(f"buffer cycle on {net}")
            seen.add(net)
            inst, pin = drivers[net]
            if inst not in extra:
                return (inst, pin)
            if cells[inst] in ("TIEHI", "TIELO"):
                return ("constant", "1" if cells[inst] == "TIEHI" else "0")
            net = buffer_inputs[inst]

    records = {sink: origin(net) for sink, net in inputs.items()}
    return cells, changed, records


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("floorplan", type=Path)
    ap.add_argument("placed", type=Path)
    ap.add_argument("--sram-views", type=Path, required=True)
    args = ap.parse_args()
    lefs = list((TECH/"lef").glob("*.lef")) + list(args.sram_views.glob("*/*.lef"))
    pin_dirs = directions(lefs)
    cells, _, before = observe(args.floorplan, pin_dirs)
    current, changed, after = observe(args.placed, pin_dirs, cells)
    if before != after:
        for pin in sorted(before.keys() | after.keys()):
            if before.get(pin) != after.get(pin):
                raise SystemExit(f"different driver for {pin}: {before.get(pin)} vs {after.get(pin)}")
    stable = hashlib.sha256()
    for k, v in sorted(after.items()):
        stable.update(json.dumps([k, v], separators=(",", ":")).encode()+b"\n")
    print(json.dumps({"original_instances":len(cells), "result_instances":len(current), "verified_sinks":len(after),
                      "changed_original_masters":changed, "canonical_driver_sha256":stable.hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
