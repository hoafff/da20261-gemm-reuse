"""Produce the byte-pinned bench and local source copies, not run simulation."""
import csv
import hashlib
import pathlib
import subprocess
import sys

PIN = "9796bb2eccb4771c404ca6f840f8cb461d099343"
HERE = pathlib.Path(__file__).resolve().parent
NAMES = {"soc_reset_source":"r4_soc.sv", "issuer":"r4_issuer.sv", "fabric":"r4_fabric.sv",
         "sram_logical":"sram_logical.sv", "sram_macro":"sram_macro.sv", "openram":"openram.v"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(repo, out):
    repo, out = pathlib.Path(repo).resolve(), pathlib.Path(out).resolve()
    if out.exists() or repo == out or repo in out.parents:
        raise ValueError("output must be new and outside the repository")
    with (HERE/"PINS.tsv").open() as f:
        pins = list(csv.DictReader(f, delimiter="\t"))
    assert {row["role"] for row in pins} == NAMES.keys() and len(pins) == 6
    material = {}
    for row in pins:
        path = row["git_path"]
        raw = subprocess.check_output(["git","-C",str(repo),"show",PIN+":"+path])
        assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == row["git_blob_sha1"]
        assert sha(raw) == row["sha256"]
        material[NAMES[row["role"]]] = raw

    soc = material["r4_soc.sv"]
    block = soc.split(b"    wire fetch_req_valid",1)[0].split(b");\n",1)[1].rstrip(b"\n")
    assert sha(block+b"\n") == "44029d9170534bfe5466d586147547fd6c1a8e3c4b21593b0d7f06484d3ac179"
    template = (HERE/"tb.template.sv").read_bytes()
    assert template.count(b"@SYNC@") == 1
    tb = template.replace(b"@SYNC@",block)
    assert sha(tb) == "ac718cc77d117dab6f1357dd344bb6a51a9d4d7ff574237ebc3d28e477f3f21a"
    out.mkdir()
    (out/"src").mkdir()
    (out/"tmp").mkdir()
    for name, raw in material.items():
        (out/"src"/name).write_bytes(raw)
    (out/"tb.sv").write_bytes(tb)
    print("PIN", PIN, sha(tb))

if __name__ == "__main__":
    stage(*sys.argv[1:])
