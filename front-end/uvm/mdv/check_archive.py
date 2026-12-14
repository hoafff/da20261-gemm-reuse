#!/usr/bin/env python3
"""Read-only integrity check for the recorded campaign, not a new simulation."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output

ROOT = Path(__file__).resolve().parents[3]
RECORD = "73aa7f8a78f60861722f2f9d1ffff0b7162678cb"
BASE = "420cf33f7d81c64769f663a3efd753d1592e9ac2"
INDEX_SHA = "150764070c5a6b2cd09b81167c60139c0017111d6a4a3d1db1af4cf4fecbf15c"


def git(*args):
    return check_output(["git", "--no-replace-objects", "--no-lazy-fetch", *args], cwd=ROOT)


def check_index(index):
    # Only the byte-for-byte archived ledger may supply relative paths.
    if sha256(index).hexdigest() != INDEX_SHA:
        raise ValueError("unexpected campaign index")
    campaigns, shards = {}, {}
    for line in index.decode("utf-8").splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if not path.resolve().is_relative_to((ROOT / "build").resolve()):
            raise ValueError("expected a local build record")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"manifest digest mismatch: {name}")
        item = json.loads(raw)
        if item["status"] != "PASS":
            raise ValueError(f"unaccepted run: {name}")
        if "layer" in item:
            if item["git"] != BASE or item["layer"] in campaigns:
                raise ValueError("wrong revision or duplicate campaign")
            campaigns[item["layer"]] = item
        else:
            shards[str(item["m"])] = expected
    if set(campaigns) != {"ctrl", "units", "soc", "recovery", "irq", "full"}:
        raise ValueError("incomplete campaign set")
    if set(shards) != {str(m) for m in range(9, 17)} or campaigns["full"]["shards"] != shards:
        raise ValueError("shard index mismatch")
    print("ARCHIVE_INDEX_OK manifests=6 shards=8 (integrity only)")


def main():
    # Obtain original paths from the historical tree, never from a new run.
    paths = git("ls-tree", "-r", "--name-only", RECORD, "front-end/uvm").decode().splitlines()
    ledger, = (name for name in paths if name.endswith("/RUNS.sha256"))
    check_index(git("cat-file", "blob", f"{RECORD}:{ledger}"))


if __name__ == "__main__":
    main()
