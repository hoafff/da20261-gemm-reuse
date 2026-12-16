"""Copy and rebuild only into fresh staging. Never execute RTL tools."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
pkg=Path(__file__).resolve().parent
repo,d1,a2,ctl,mini,reduce,work,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert not out.exists() and repo not in out.parents and pkg not in out.parents
assert out not in (pkg,repo)
pin="9796bb2eccb4771c404ca6f840f8cb461d099343"
local={"r4_core.sv":d1/"r4_core.sv", "r4_control_a2b.sv":ctl/"r4_control_a2b.sv",
 "r4_issuer_a2.sv":a2/"cut/r4_issuer_a2.sv", "r4_fabric_a2.sv":a2/"cut/r4_fabric_a2.sv",
 "a0_fork.sv":a2/"src/a0_fork.sv", "serial-rshift.sv":mini, "rawq_reduce.sv":reduce}
git={
 "r4_a_pack.svh":"front-end/rtl/compact/r4_a_pack.svh",
 "r4_dot4.sv":"front-end/rtl/gemm/compute/r4_dot4.sv",
 "r4_operand_sram.sv":"front-end/rtl/macros/r4_operand_sram.sv",
 "r4_reader.sv":"front-end/rtl/compact/r4_reader.sv",
 "r4_soc.sv":"front-end/rtl/soc/r4_soc.sv",
 "r4_writer.sv":"front-end/rtl/gemm/dma/writer/r4_writer.sv",
 "rv_fifo.sv":"front-end/rtl/common/rv_fifo.sv",
 "sram_logical.sv":"front-end/rtl/macros/r4_system_sram.sv",
}
pins={n:h for h,n in (line.split() for line in (pkg/"STAGE_SHA256SUMS").read_text().splitlines())}
sha=lambda b:hashlib.sha256(b).hexdigest()
def exact(n,b):
    assert sha(b)==pins[n],n
    return b
sources={n:exact("src/"+n,p.read_bytes()) for n,p in local.items()}
env={**os.environ,"GIT_NO_LAZY_FETCH":"1"}
for name,path in git.items():
    raw=subprocess.check_output(["git","-C",str(repo),"show",pin+":"+path],env=env)
    sources[name]=exact("src/"+name,raw)
rst=sources["r4_soc.sv"].split(b"    wire fetch_req_valid",1)[0].split(b");\n",1)[1].rstrip(b"\n")
assert sha(rst+b"\n")=="44029d9170534bfe5466d586147547fd6c1a8e3c4b21593b0d7f06484d3ac179"
template=(pkg/"a3a_top.template.sv").read_bytes()
assert template.count(b" @PINNED_RESET@")==1
top=exact("a3a_top.sv",template.replace(b" @PINNED_RESET@",rst))
out.mkdir()
for path in ("src","fixture","tmp"):
    (out/path).mkdir()
for n,raw in sources.items():
    (out/"src"/n).write_bytes(raw)
(out/"a3a_top.sv").write_bytes(top)
for name in ("audit_trace.py","a3a_tb.sv"):
    shutil.copyfile(pkg/name,out/name)
subprocess.run([sys.executable,"-B",str(pkg/"rebuild_fixture.py"),str(work),str(out/"fixture")],check=True)
for n in pins:
    exact(n,(out/n).read_bytes())
(out/"STAGE_SHA256SUMS").write_bytes((pkg/"STAGE_SHA256SUMS").read_bytes())
print("A3a exact runtime source and fixture pins matched")
