"""Stage pinned files, derive one A2a candidate and exact proof harnesses."""
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

PKG=pathlib.Path(__file__).resolve().parent
PIN="9796bb2eccb4771c404ca6f840f8cb461d099343"
PROD={
 "r4_soc.sv":"front-end/rtl/soc/r4_soc.sv",
 "r4_fabric.sv":"front-end/rtl/soc/fabric/r4_fabric.sv",
 "r4_issuer.sv":"front-end/rtl/gemm/dma/issuer/r4_issuer.sv",
 "r4_writer.sv":"front-end/rtl/gemm/dma/writer/r4_writer.sv",
 "r4_control.sv":"front-end/rtl/gemm/control/r4_control.sv",
 "sram_logical.sv":"front-end/rtl/macros/r4_system_sram.sv",
 "sram_macro.sv":"front-end/rtl/sky130/r4_system_sram.sv",
 "openram.v":"vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v",
}
def sha(data):
 return hashlib.sha256(data).hexdigest()

def run(cmd,cwd,env=None):
 return subprocess.check_output(cmd,cwd=cwd,env=env)

repo,a0,a1,mini,reduce,out=tuple(pathlib.Path(x).resolve() for x in sys.argv[1:])
assert out!=repo and repo not in out.parents
assert out!=PKG and PKG not in out.parents
assert not out.exists()
assert sha((a0/"SHA256SUMS").read_bytes())=="e79ec36a1652b3693bcbf94abe47f7c6c6feb4fd09f3c13cb4ef6b569674ef03"
assert sha((a1/"SHA256SUMS").read_bytes())=="ec89c4e71937526729bf2a4cbbbda03a3c15aa782732203f303d037483ca8c44"
pins={p:h for h,p in (line.split() for line in (PKG/"STAGE_SHA256SUMS").read_text().splitlines())}
def checked(name,data):
 assert sha(data)==pins[name],name
 return data

env={**os.environ,"GIT_NO_LAZY_FETCH":"1"}
source={n:checked("src/"+n,run(["git","-C",str(repo),"show",PIN+":"+p],PKG,env)) for n,p in PROD.items()}
for name in ("a0.sv","a0_fork.sv","fixture.py"):
 source[name]=checked("src/"+name,(a0/name).read_bytes())
source["serial-rshift.sv"]=checked("src/serial-rshift.sv",mini.read_bytes())
source["rawq_reduce.sv"]=checked("src/rawq_reduce.sv",reduce.read_bytes())
fork=checked("tb/fork_formal.sv",(a0/"fork-proof.sv").read_bytes())
macro=(a1/"macro_adapter.py").read_bytes()
assert sha(macro)=="adb9ef62c2894d89e053042c836b30f44b0ddff42928a6b5e034d645ce6dd55f"
out.mkdir()
for d in ("src","tb","cut","tmp"):
 (out/d).mkdir()
for n,b in source.items():
 (out/"src"/n).write_bytes(b)
for n in ("a2_tb.sv","nominal.sv","directed.sv","a2_priority.sv","make_transport.py","make_rank_proof.py"):
 shutil.copyfile(PKG/n,out/"tb"/n)
(out/"tb/fork_formal.sv").write_bytes(fork)
raw=source["r4_soc.sv"]
sync=raw.split(b"    wire fetch_req_valid",1)[0].split(b");\n",1)[1].rstrip(b"\n")
assert sha(sync+b"\n")=="44029d9170534bfe5466d586147547fd6c1a8e3c4b21593b0d7f06484d3ac179"
tmpl=(PKG/"p0_test_shell.template").read_bytes()
assert tmpl.count(b"@EXACT_SYNC@")==1
(out/"tb/p0_test_shell.sv").write_bytes(checked("tb/p0_test_shell.sv",tmpl.replace(b"@EXACT_SYNC@",sync)))
py=[sys.executable,"-B"]
run(py+["fixture.py"],out/"src")
run(py+[str(PKG/"generate_cut.py"),str(repo)],out/"cut",env)
run(py+[str(PKG/"derive_proof.py")],out/"cut")
run(py+["tb/make_transport.py"],out)
run(py+["tb/make_rank_proof.py"],out)
run(py+[str(a1/"macro_adapter.py")],out)
(out/"openram_icarus_decl.v").replace(out/"src/openram_icarus_decl.v")
for n in pins:
 checked(n,(out/n).read_bytes())
(out/"STAGE_SHA256SUMS").write_bytes((PKG/"STAGE_SHA256SUMS").read_bytes())
print("A2a stage inputs/derived-file pins matched")
