"""Recheck the Compact trial die in windows below OpenDB's report cap."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

DIE = (3000, 1550)
RULE_CAP = 10000
MARKER = re.compile(
    r"^violation type: (.+)\n\s*srcs: *([^\n]*)\n"
    r"\s*bbox = \(([-.\d]+), ([-.\d]+)\) - \(([-.\d]+), ([-.\d]+)\) on Layer (\S+)",
    re.MULTILINE,
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_box(box, args):
    tag = "-".join(map(str, box))
    report = args.out / f"{tag}.rpt"
    log = args.out / f"{tag}.log"
    env = dict(os.environ, ROUTE_ODB=str(args.odb.resolve()), TILE_REPORT=str(report.resolve()),
               CHECK_BOX=" ".join(str(v * 1000) for v in box), MALLOC_ARENA_MAX="2")
    tcl = Path(__file__).with_suffix(".tcl")
    with log.open("w") as stream:
        subprocess.run([args.openroad, "-no_init", "-exit", "-threads", "1", tcl],
                       env=env, stdout=stream, stderr=subprocess.STDOUT, check=True)
    raw = report.read_text()
    records = [(rule, tuple(sorted(src.split())), x, y, xx, yy, layer)
               for rule, src, x, y, xx, yy, layer in MARKER.findall(raw)]
    if len(records) != raw.count("violation type:"):
        raise ValueError(f"Could not parse every marker in {report}")
    return records


def scan(box, args, tiles, saved):
    records = read_box(box, args)
    counts = Counter(row[0] for row in records)
    split = max(counts.values(), default=0) >= RULE_CAP
    tiles.append(dict(box_um=box, reported=len(records), subdivided=split))
    if not split:
        saved.update(records)
        return
    x, y, xx, yy = box
    if max(xx-x, yy-y) <= 1:
        raise ValueError(f"Reached the reporting cap in a one-micron box {box}")
    if xx-x >= yy-y:
        mid = (x+xx)//2
        parts = [(x, y, mid, yy), (mid, y, xx, yy)]
    else:
        mid = (y+yy)//2
        parts = [(x, y, xx, mid), (x, mid, xx, yy)]
    for part in parts:
        scan(part, args, tiles, saved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("odb", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--openroad", default="openroad")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        parser.error("--out must be a fresh directory")
    tiles, saved = [], set()
    for y in range(0, DIE[1], 310):
        for x in range(0, DIE[0], 375):
            scan((x, y, min(x+375, DIE[0]), min(y+310, DIE[1])), args, tiles, saved)
        print(f"Scanned through y={y+310} um", flush=True)
    leaves = [row["box_um"] for row in tiles if not row["subdivided"]]
    area = sum((xx-x)*(yy-y) for x, y, xx, yy in leaves)
    if area != DIE[0]*DIE[1]:
        raise ValueError("Accepted regions do not cover the die")

    layers, grid, sources = Counter(), Counter(), Counter()
    markers = args.out / "unique.tsv.gz"
    with gzip.GzipFile(str(markers), "wb", compresslevel=3, mtime=0) as stream:
        stream.write(b"rule\tsources\txmin_um\tymin_um\txmax_um\tymax_um\tlayer\n")
        for rule, src, x, y, xx, yy, layer in sorted(saved):
            stream.write(("\t".join([rule, " ".join(src), x, y, xx, yy, layer])+"\n").encode())
            layers[layer, rule] += 1
            grid[int((float(x)+float(xx))/200)*100, int((float(y)+float(yy))/200)*100] += 1
            if rule == "Short" and layer == "met2":
                sources["+".join(sorted(p.split(":", 1)[0] for p in src))] += 1
    summary = dict(
        scope="independent DRT geometry check on the final ODB; rectangular windows cover the entire die",
        die_um=DIE, odb_sha256=sha(args.odb), individual_rule_reporting_cap=RULE_CAP,
        tiles=tiles, accepted_leaf_boxes=len(leaves), accepted_leaf_area_um2=area,
        unique_markers=len(saved), key="type, sorted sources, bbox, layer",
        rule_layers=[dict(layer=l, rule=r, count=n) for (l, r), n in layers.most_common()],
        met2_short_source_types=dict(sources),
        top_100um_boxes=[dict(x_um=x, y_um=y, count=n) for (x, y), n in grid.most_common(10)],
        marker_list_sha256=sha(markers),
    )
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(f"{len(saved)} distinct markers across {len(leaves)} regions", flush=True)


if __name__ == "__main__":
    main()
