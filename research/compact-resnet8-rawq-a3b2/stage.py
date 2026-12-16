"""Pure staging. No EDA, project edits, downloads, or historical trace access."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

pkg=Path(__file__).resolve().parent
prior,work,out=(Path(x).resolve() for x in sys.argv[1:])
assert not sys.flags.optimize
assert not out.exists() and all(s not in out.parents and out not in s.parents for s in (prior,work,pkg))
def h(b):return sha256(b).hexdigest()
def pins(n):return {p:d for d,p in (r.split() for r in (pkg/n).read_text().splitlines())}
def checked(path,d):
    b=path.read_bytes()
    assert h(b)==d,path.name
    return b
def stage(n,b):
    dest=out/n
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open("xb") as f:f.write(b)
def python(*a,cwd=out):
    subprocess.run([sys.executable,"-B",*a],cwd=cwd,check=True)

checked(prior/"STAGE_SHA256SUMS","8407a200a32c5978756eead99316adf33dd2315c9761bfa529328cf2c26f9afc")
source=pins("SOURCE_SHA256SUMS")
for n,d in source.items():
    b=checked(prior/n,d)
    stage("a3b1_soc.base.sv" if n=="a3b1_soc.sv" else n,b)
python(str(pkg/"derive_epoch.py"))
checked(out/"a3b1_soc.sv","716fa160c9e81fc15ca303ac7c1f43840fa0ccf7db15b16d5956bb7a58b1771b")
for n in ("rearm_tb.sv","audit.py"):
    stage(n,(pkg/n).read_bytes())
old=b"    if(!soc.pwrite&&soc.paddr==32'h4000101c&&active)polls[job]++;"
new=b"    if(!soc.pwrite&&soc.paddr==32'h4000101c&&((job==1&&pc==32'h1f4)||(job==2&&pc==32'h480)))polls[job]++;"
tb=(out/"rearm_tb.sv").read_bytes()
assert h(tb)=="e99a0c599237b8e4bc770289e65cdaa93cb8f5e09db4bee9fd260f308d47ed77"
assert tb.count(new)==1 and old not in tb
first=tb.replace(new,old,1)
assert h(first)=="5fd0b80a91c6ce31aed871f5bbc76f22de7c643c49d6b3e337a166cc8d26780f"
stage("first/rearm_tb.sv",first)
f=checked(pkg/"FIXTURE_SHA256SUMS","0dedc1db03008e8b457f4ae8e2bd10d3f67e8c053ea37e8afd9719093415f8a1")
stage("fixture/fixture.sha256",f)
python(str(pkg/"fixture.py"),str(work),str(prior),cwd=out/"fixture")
for n,d in pins("FIXTURE_SHA256SUMS").items():
    if n=="oracle.py": continue # historical recipe receipt, not a deployed file
    checked(out/"fixture"/n,d)
fw=pins("FIRMWARE_SHA256SUMS")
original=checked(pkg/"firmware.py",fw["firmware.py"])
stage("fw/firmware.py",original)
line=b"    h,n=row.split();assert n==Path(n).name and H((F/n).read_bytes())==h\n"
assert original.count(line)==1
# Archive manifest remains exact; skip only missing historical source receipt.
adapted=original.replace(line,b"    if row.split()[1]=='oracle.py': continue\n"+line,1)
python("-c",adapted.decode(),cwd=out/"fw")
for n,d in fw.items(): checked(out/"fw"/n,d)

files=set(source)-{"a3b1_soc.sv"}
files|={"a3b1_soc.base.sv","a3b1_soc.sv","rearm_tb.sv","first/rearm_tb.sv","audit.py","fixture/fixture.sha256"}
files|={"fixture/"+n for n in pins("FIXTURE_SHA256SUMS") if n!="oracle.py"}
files|={"fw/"+n for n in fw}
stage("STAGE_SHA256SUMS", "".join(f"{h((out/n).read_bytes())}  {n}\n" for n in sorted(files)).encode())
print("A3b-2 stage: exact DUT, both monitor builds, firmware and all regenerated tensor/guard bytes")
