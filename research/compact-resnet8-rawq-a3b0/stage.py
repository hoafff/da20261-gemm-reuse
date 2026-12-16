"""Stage owned capsule and immutable published RTL/inputs without running EDA."""
from pathlib import Path
import hashlib,os,subprocess,sys

pkg=Path(__file__).resolve().parent
repo,cut,out=(Path(s).resolve() for s in sys.argv[1:])
assert not out.exists() and repo not in out.parents and pkg not in out.parents and cut not in out.parents
base="9796bb2eccb4771c404ca6f840f8cb461d099343"
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha((cut/"SHA256SUMS").read_bytes())=="df3af80e9f4e3191abf28eeb638ba31e3ebb319b37a9883562aa8ccb7a4c893f"
gen=cut/"gen.py"
assert sha(gen.read_bytes())=="fd812e989eae035a7acd8b037057819312f89729bf72ffe9f38a5f5980d87d1a"
env={**os.environ,"GIT_NO_LAZY_FETCH":"1"}
pins={k:v for v,k in (x.split() for x in (pkg/"RTL_SHA256SUMS").read_text().splitlines())}
staged={}
for n,h in pins.items():
    if n=="src/r4_control_a2b.sv":continue
    revpath="front-end/"+n.removeprefix("src/") if n!="inputs/src/r4_control.sv" else "front-end/rtl/gemm/control/r4_control.sv"
    b=subprocess.check_output(["git","-C",str(repo),"show",base+":"+revpath],env=env)
    assert sha(b)==h,n
    staged[n]=b
for n,b in staged.items():
    p=out/n
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(b)
for n in ("cpu.f","audit.py","capsule.sv","firmware.py"):
    (out/n).write_bytes((pkg/n).read_bytes())
subprocess.run([sys.executable,"-B",str(gen)],check=True,cwd=out)
(out/"r4_control_a2b.sv").replace(out/"src/r4_control_a2b.sv")
assert sha((out/"src/r4_control_a2b.sv").read_bytes())==pins["src/r4_control_a2b.sv"]
subprocess.run([sys.executable,"-B","firmware.py"],cwd=out,check=True)
for h,n in (x.split() for x in (pkg/"IMAGE_SHA256SUMS").read_text().splitlines()):
    assert sha((out/n).read_bytes())==h,n
print("A3b-0 staging: immutable RC1, exact A2b overlay, same derived image and oracle")
