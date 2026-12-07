"""Run and record exploratory physical implementation using the two real SRAM abstracts."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TECH = ROOT / "back-end/tech/sky130"
STAGES = ("floorplan", "placement", "cts", "global_route", "detailed_route")
MACRO_LEFS = {
    "sram22_128x32m4w8": "8dbd4d9e2db1e7617303cc7b493f530ba1275b5d364081a59daeb9907deb10c8",
    "sky130_sram_2kbyte_1rw1r_32x512_8": "e35072ac14a991285619477f13c80fd3837e76ef7ed354ae6ab80d9232ce7a2e",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_geometry(path):
    with path.open() as stream:
        macros = list(csv.DictReader(stream, delimiter="\t"))
    if len(macros) != 9 or len({row["instance"] for row in macros}) != 9:
        raise ValueError("expected nine different SRAM instances")
    bounds = []
    for row in macros:
        x, y, w, h = (int(row[k]) for k in ("x_dbu", "y_dbu", "width_dbu", "height_dbu"))
        if x < 30000 or y < 30000 or x+w > 2970000 or y+h > 1520000:
            raise ValueError(f"macro outside core: {row['instance']}")
        for x0, y0, x1, y1 in bounds:
            if x < x1+20000 and x+w+20000 > x0 and y < y1+20000 and y+h+20000 > y0:
                raise ValueError(f"overlapping 10 um macro halos: {row['instance']}")
        bounds.append((x, y, x+w, y+h))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netlist", type=Path, required=True, help="r4_soc.v from make compact-syn, beside summary.json")
    parser.add_argument("--sram-views", type=Path, required=True, help="two <master>/<master>.lef directories")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--openroad", default="openroad")
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--repair", choices=("none", "reset", "all"), default="none", help="electrical repair before CTS")
    parser.add_argument("--through", choices=STAGES, default="global_route")
    args = parser.parse_args()
    tool = shutil.which(args.openroad)
    if not tool or args.threads < 1:
        parser.error("supply a working OpenROAD executable and a positive thread count")
    out, views, netlist = (p.resolve() for p in (args.out, args.sram_views, args.netlist))
    mapping = json.loads((netlist.parent/"summary.json").read_text())
    net_hash = digest(netlist)
    if mapping["top"] != "r4_soc" or mapping["profile"] != "A1-Compact" or mapping["netlist_sha256"] != net_hash:
        parser.error("netlist does not match the Compact mapping report")
    with (TECH/"manifest.tsv").open() as stream:
        tech_inputs = {r["path"]: r["sha256"] for r in csv.DictReader(stream, delimiter="\t")}
    hashes = {"r4_soc.v": net_hash}
    for name in ("lib/sky130_ss_1.62_125_nldm.lib", "lef/sky130_scl_9T.tlef", "lef/sky130_scl_9T.lef", "lef/sky130_scl_9T_phyCells.lef"):
        hashes[name] = digest(TECH/name)
        if hashes[name] != tech_inputs[name]:
            parser.error(f"9T view mismatch: {name}")
    for master, expected in MACRO_LEFS.items():
        name = f"{master}.lef"
        hashes[name] = digest(views/master/name)
        if hashes[name] != expected:
            parser.error(f"SRAM abstract mismatch: {name}")
    for path in (HERE/"compact.tcl", HERE/"floorplan/read_design.tcl", HERE/"floorplan/read_lefs.tcl", ROOT/"back-end/constraints/r4_soc.sdc", Path(__file__).resolve()):
        hashes[str(path.relative_to(ROOT))] = digest(path)
    if out.exists() and any(out.iterdir()):
        parser.error(f"choose an empty results directory: {out}")
    out.mkdir(parents=True, exist_ok=True)
    tool = str(Path(tool).resolve())
    env = dict(os.environ, LAYOUT_RUN=str(out), NETLIST=str(netlist), SRAM_VIEWS=str(views),
               STDCELL_COUNT=str(mapping["stdcell_instances"]), LAYOUT_REPAIR=args.repair)
    record = {"top": "r4_soc", "profile": "A1-Compact", "die_um": [3000, 1550],
              "stdcell_pvt": mapping["standard_cell_pvt"], "macro_ss_liberty_loaded": [],
              "postroute_ss_acceptance": "open", "threads": args.threads, "electrical_repair": args.repair,
              "openroad": subprocess.check_output([tool, "-version"], text=True).strip(),
              "inputs_sha256": hashes, "stages": {}}
    summary = out/"summary.json"
    for stage in STAGES[:STAGES.index(args.through)+1]:
        log = out/f"{stage}.log"
        with log.open("w") as stream:
            run = subprocess.run([tool, "-no_init", "-exit", "-threads", str(args.threads), HERE/"compact.tcl"],
                                 cwd=ROOT, env=dict(env, LAYOUT_STAGE=stage), stdout=stream, stderr=subprocess.STDOUT)
        output = log.read_text(errors="replace")
        item = {"exit_code": run.returncode, "log_sha256": digest(log),
                "metrics": dict(re.findall(r"^LAYOUT_METRIC (\S+) (.*)$", output, re.M))}
        record["stages"][stage] = item
        complete = f"COMPACT_LAYOUT_COMPLETED {stage}" in output and (out/f"{stage}.odb").is_file()
        item["complete"] = False
        summary.write_text(json.dumps(record, indent=2)+"\n")
        if run.returncode != 0 or not complete:
            raise SystemExit(f"{stage} stopped (exit {run.returncode}); see {log}")
        if stage == "floorplan":
            check_geometry(out/"macros.tsv")
        if stage == "cts":
            item["cts_report"] = (out/"cts.rpt").read_text().strip().splitlines()
        if stage == "global_route":
            congestion = re.findall(r"^Total\s+(\d+)\s+(\d+)\s+([\d.]+)%\s+(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", output, re.M)
            if not congestion or int(congestion[-1][-1]) != 0:
                raise ValueError("global router did not report zero total overflow")
            item["total_overflow"] = int(congestion[-1][-1])
            for name, pattern in (("routed_nets",r"Routed nets: (\d+)"), ("wirelength_um",r"Total wirelength: (\d+) um")):
                item[name] = int(re.findall(pattern,output)[-1])
        if stage == "floorplan":
            item["pdn_via_warnings"] = output.count("[WARNING PDN-0110]")
        artifacts = (out/f"{stage}.odb", out/f"{stage}.def")
        if stage == "cts":
            constraints = out/"post_cts.sdc"
            artifacts += (constraints,)
            if not constraints.is_file():
                raise ValueError("missing constraints for the built clock tree")
        item["artifacts_sha256"] = {p.name: digest(p) for p in artifacts if p.is_file()}
        item["complete"] = True
        summary.write_text(json.dumps(record, indent=2)+"\n")
        print(f"{stage} verified; {log}", flush=True)


if __name__ == "__main__":
    main()
