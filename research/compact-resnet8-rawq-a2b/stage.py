"""Stage only nine pinned files from A2a; do not read a licensed macro or build EDA."""
from hashlib import sha256
from pathlib import Path
from sys import argv, executable
import os
import shutil
import subprocess

pkg = Path(__file__).resolve().parent
repo, a2, out = (Path(x).resolve() for x in argv[1:])
assert not out.exists() and repo != out and repo not in out.parents
assert pkg != out and pkg not in out.parents and a2 != out and a2 not in out.parents
assert sha256((a2/"STAGE_SHA256SUMS").read_bytes()).hexdigest() == "4302392ac25fbbf37da8b6989b3a4073ab53405d835a8c4ec1fda6327f34bf69"
pins = {k:v for v,k in (x.split() for x in (pkg/"INPUT_SHA256SUMS").read_text().splitlines())}
source = {}
for k, digest in pins.items():
    source[k] = (a2/k).read_bytes()
    assert sha256(source[k]).hexdigest() == digest, k

rc1 = "9796bb2eccb4771c404ca6f840f8cb461d099343"
git = {
    "src/r4_control.sv":("564d97ec8835f859e77eacd219deb735c930c43a","front-end/rtl/gemm/control/r4_control.sv"),
    "src/r4_writer.sv":("3b7234f5c932faeafd3e85848a89beacca284be5","front-end/rtl/gemm/dma/writer/r4_writer.sv"),
    "src/sram_logical.sv":("db4cdccbe782ba0a0741d13852c477edeef80135","front-end/rtl/macros/r4_system_sram.sv"),
}
env = {**os.environ,"GIT_NO_LAZY_FETCH":"1"}
for k,(oid,path) in git.items():
    ref = f"{rc1}:{path}"
    def get(*args):
        return subprocess.check_output(["git","-C",str(repo),*args],env=env)
    assert get("rev-parse",ref).decode().strip() == oid
    assert get("show",ref) == source[k]
for k,v in source.items():
    p=out/"inputs"/k
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_bytes(v)
for k in ("tb.sv","audit.py"):
    shutil.copyfile(pkg/k,out/k)
subprocess.run([executable,"-B",str(pkg/"gen.py")],cwd=out,check=True)
assert sha256((out/"r4_control_a2b.sv").read_bytes()).hexdigest() == "5e8416a9c3885b90524e39859efaf71f6a1df1c76bc811d00cc81d675216bda7"
print("A2b staging: nine pinned inputs, three Git blobs, exact controller overlay")
