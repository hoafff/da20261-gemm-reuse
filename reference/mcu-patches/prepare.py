"""Materialize pinned MCU blobs and the selected integration revision."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
LOCK = json.loads((HERE / "source-lock.json").read_text())


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + bytes([0]) + data).hexdigest()


def populate_cache(dest, data):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, dest)


def prepare(out, cache, seeds, patched=True, fix_mul=True, r45=True, offline=False, fix_irq_csr=True):
    out, cache = Path(out).resolve(), Path(cache).resolve()
    sources = [cache, *(Path(root).resolve() for root in seeds)]
    if out in sources:
        raise ValueError("The prepared tree must be separate from the pristine sources")

    def materialize(item):
        rel, digest = item
        for root in sources:
            source = root / rel
            if source.is_file():
                data = source.read_bytes()
                if blob(data) == digest:
                    break
        else:
            if offline:
                raise ValueError(f"Missing verified offline MCU blob {digest} for {rel}")
            url = f"repositories/{LOCK['repository_id']}/git/blobs/{digest}"
            data = base64.b64decode(json.loads(subprocess.check_output(["gh", "api", url], timeout=30))["content"])
            if blob(data) != digest:
                raise ValueError(f"MCU blob mismatch: {rel}")
            source = None

        if source != cache / rel:
            populate_cache(cache / rel, data)
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(materialize, LOCK["files"].items()))
    if patched:
        patches = ["integration.patch"]
        if fix_mul:
            patches.append("mul-consume.patch")
        if r45:
            patches.append("r45.patch")
            if fix_irq_csr:
                patches.append("irq-csr.patch")
        for name in patches:
            subprocess.run(["patch", "-s", "-p1", "--binary", "--batch", "--forward", "--fuzz=0",
                            "--no-backup-if-mismatch", "-i", str(HERE / name)], cwd=out, check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--source", action="append", type=Path, default=[])
    p.add_argument("--offline", action="store_true", help="Require hash-matched local sources for every blob")
    version = p.add_mutually_exclusive_group()
    version.add_argument("--pristine", action="store_true", help="Exact upstream MCU, including the reset-fetch red control")
    version.add_argument("--prior-if", action="store_true", help="Historical slice with the original P1 pins")
    version.add_argument("--prior-irq-csr", action="store_true", help="r4.5 before the IRQ/CSR retirement fix")
    p.add_argument("--prior-mul", action="store_true", help="Omit only the MUL consume fix in the selected slice")
    a = p.parse_args()
    prepare(a.out, a.cache, a.source, patched=not a.pristine, fix_mul=not a.prior_mul,
            r45=not a.prior_if, offline=a.offline, fix_irq_csr=not a.prior_irq_csr)
