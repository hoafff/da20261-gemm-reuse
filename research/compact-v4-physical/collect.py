"""Summarize two known checkpoints. Do not execute anything from their outputs."""
from pathlib import Path
from decimal import Decimal
import json
import re
import sys


def sha(path):
    with path.open("rb") as f:
        from hashlib import file_digest
        return file_digest(f, "sha256").hexdigest()


def value(pattern, text):
    hit = re.search(pattern, text, flags=re.M)
    if not hit:
        raise ValueError(pattern)
    return hit[1]


def screen(path, view):
    raw = path.read_text()
    if f"TIMING_FINISHED {view} global_route" not in raw or raw.count("SRAM_ARCS ") != 3:
        raise ValueError("incomplete timing screen")
    area = {}
    for kind, _, w, h, n in re.findall(r"^AREA (\S+) (\S+) (\d+) (\d+) (\d+)$", raw, re.M):
        key = "hard" if kind == "BLOCK" else "standard"
        size = area.setdefault(key, [0, 0])
        size[0] += int(n)
        size[1] += int(w) * int(h) * int(n)
    if area["hard"] != [9, 2369795395200] or raw.count("DBU 1000\n") != 2:
        raise ValueError("macro footprint or unit mismatch")
    data = {"logic_instances": area["standard"][0],
            "logic_um2": area["standard"][1] / 1e6, "macro_um2": area["hard"][1] / 1e6}
    slacks = {}
    for part in raw.split("\nTIMING ")[1:]:
        key = part.splitlines()[0]
        slacks[key] = None if "No paths found." in part else float(value(r"^\s*([-\d.]+)\s+slack \(", part))
    if len(slacks) != 30 or any(slacks[x+" all all"] is None for x in ("max", "min")):
        raise ValueError("incomplete path groups")
    return data, slacks


def collect(folder):
    syn = folder/"syn"
    phys = folder/"fanout"
    mapped = json.loads((syn/"summary.json").read_text())
    stats = json.loads((syn/"cells.json").read_text())["modules"]["\\r4_soc"]
    if (mapped["parameters"] != dict(A_ONLY=1, RETAIN_A=1, DMA_E1=1) or
            mapped["netlist_sha256"] != sha(syn/"r4_soc.v") or mapped["script_sha256"] != sha(syn/"mapping.ys")):
        raise ValueError("wrong mapping profile or netlist")
    for rel, expected in mapped["inputs_sha256"].items():
        if sha(folder/rel) != expected:
            raise ValueError(f"modified mapping input: {rel}")
    cells = stats["num_cells_by_type"]
    lef = (folder/"back-end/tech/sky130/lef/sky130_scl_9T.lef").read_text()
    sizes = {name: Decimal(w)*Decimal(h) for name, w, h in
             re.findall(r"(?ms)^MACRO\s+(\S+).*?\n\s*SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef)}
    if {name: n for name, n in cells.items() if name not in sizes} != mapped["sram_instances"]:
        raise ValueError("unexpected cell types")
    mapping = {k: mapped[k] for k in ("stdcell_instances", "stdcell_area_um2", "netlist_sha256", "script_sha256")}
    mapping.update(flip_flops=sum(n for name, n in cells.items() if name.startswith("DFF")),
                   sequential_area_um2=stats["sequential_area"],
                   stdcell_lef_um2=float(sum(sizes[n]*k for n, k in cells.items() if n in sizes)),
                   input_manifest_sha256=sha(syn/"summary.json"))
    grt = (phys/"global_route.log").read_text()
    cts = (phys/"cts.rpt").read_text()
    pair = (folder/"pair.log").read_text()
    if not all(token in doc for token, doc in (("COMPACT_LAYOUT_COMPLETED global_route", grt),
            ("PAIR_COMPLETED", pair), ("LAYOUT_METRIC macro_clock_pins_traced_to_root 17",
                                     (phys/"cts.log").read_text()))):
        raise ValueError("incomplete physical checkpoint")
    overflow = re.findall(r"^Total\s+\d+\s+\d+\s+[\d.]+%\s+(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", grt, re.M)
    setup = {p.splitlines()[0]: float(value(r"^\s*([-\d.]+)\s+slack \(", p))
             for p in pair.split("\nPAIR ")[1:]}
    if len(setup) != 2:
        raise ValueError("incomplete matched paths")
    post = dict(cts_buffers=int(value(r"Buffers Inserted: (\d+)", cts)),
                sinks=int(value(r"Sinks: (\d+)", cts)),
                nets=int(value(r"Routed nets: (\d+)", grt)),
                wirelength_um=int(value(r"Total wirelength: (\d+)", grt)),
                overflow_h_v_total=list(map(int, overflow[-1])),
                odb_sha256=sha(phys/"global_route.odb"), ss_logic_only_pairs_ns=setup)
    timing = {}
    for mode in ["mixed", "alltt"]:
        a, timing[mode] = screen(folder/f"global_route-{mode}.log", mode)
        if "logic_instances" in post and any(post[k] != v for k, v in a.items()):
            raise ValueError("area varied between timing views")
        post.update(a)
    return {"source": (folder/"SOURCE").read_text().strip(), "mapped": mapping,
            "global_route": post, "slack_ns": timing}


if __name__ == "__main__":
    print(json.dumps({key: collect(Path(sys.argv[1])/key) for key in ("pre", "v4")}, indent=2, sort_keys=True))
