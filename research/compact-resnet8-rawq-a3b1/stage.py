"""Reassemble the pinned A3b-1 inputs from two reconstructed prior releases; no EDA."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

pkg=Path(__file__).resolve().parent
a,b,out=map(lambda s: Path(s).resolve(),sys.argv[1:])
assert not out.exists()
assert all(out not in (p,*p.parents) and p not in out.parents for p in (a,b,pkg))
assert not sys.flags.optimize, "assertions are part of the evidence checks"

def digest(raw):
    return sha256(raw).hexdigest()

def pins(name):
    return {p:h for h,p in (x.split() for x in (pkg/name).read_text().splitlines())}

def checked(path,want):
    raw=path.read_bytes()
    assert digest(raw)==want, path.name
    return raw

def stage(rel,raw):
    p=out/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:
        f.write(raw)

checked(a/"STAGE_SHA256SUMS","04a60c9a6ca3c6926d74b21c7ab1d35835a1a720b7f9ed407423d972d4ef76c7")
sources={}
for rel,h in pins("SOURCES_SHA256SUMS").items():
    if rel=="cpu-registers.f":
        p=pkg/rel
    elif rel=="src/a3a_top.sv":
        p=a/"a3a_top.sv"
    elif rel=="src/rtl/soc/r4_soc.sv":
        p=a/"src/r4_soc.sv"
    elif rel.startswith("src/rtl/") or rel in ("cpu.f","capsule.sv"):
        p=b/rel
    else:
        p=a/rel
    sources[rel]=checked(p,h)
assert sources["src/r4_control_a2b.sv"]==checked(
    b/"src/r4_control_a2b.sv","5e8416a9c3885b90524e39859efaf71f6a1df1c76bc811d00cc81d675216bda7")

# A3a public stage rebuilds exact hex/oracles, not the historical source/provenance files.
fp="FIXTURE_SHA256SUMS"
receipt_only={"oracle.py","PROVENANCE.txt","fixture.json"}
fixture={}
for name,h in pins(fp).items():
    if name in receipt_only:
        continue
    assert name.endswith(".hex") and Path(name).name==name
    fixture["fixture/"+name]=checked(a/"fixture"/name,h)
assert len(fixture)==11
fixture["fixture/fixture.sha256"]=checked(
    pkg/fp,"e5b4660bd01cb009e3e1df86653edff5bec0f21dd46661c26b3e990c88bad53a")
derived=pins("DERIVED_SHA256SUMS")
stage("a3a_tb.basis.sv",checked(a/"a3a_tb.sv",derived["a3a_tb.basis.sv"]))
for rel,raw in (sources|fixture).items():
    stage(rel,raw)
(out/"tmp").mkdir()
(out/"fw").mkdir()
(out/"first-observer").mkdir()
for rel in ("derive.py","make_tb.py","fix-observer.py","tb_suffix.sv.txt","audit.py"):
    stage(rel,(pkg/rel).read_bytes())

def py(file,cwd=out):
    subprocess.run([sys.executable,"-B",file],cwd=cwd,check=True)

# Stage-only adapter: skip reads of three archived metadata files, not HEX inputs.
# Keep archived manifest bytes (expected.json records its digest). The shipped
# firmware source is untouched and all three generated outputs must match history.
firmware=pins("FIRMWARE_SHA256SUMS")
raw=checked(pkg/"firmware.py",firmware["firmware.py"])
stage("fw/firmware.py",raw)
line=b"    assert filename==Path(filename).name and H((F/filename).read_bytes())==digest\n"
assert raw.count(line)==1
adapted=raw.replace(line,b"    if filename in ('oracle.py','PROVENANCE.txt','fixture.json'): continue\n"+line,1)
subprocess.run([sys.executable,"-B","-c",adapted.decode()],cwd=out/"fw",check=True)
for rel in ("expected.json","firmware.hex","firmware.bin"):
    checked(out/"fw"/rel,firmware[rel])
py("derive.py")
py("make_tb.py")
stage("first-observer/a3b1_tb.sv",checked(out/"a3b1_tb.sv",derived["first-observer/a3b1_tb.sv"]))
py("fix-observer.py")
for rel,h in derived.items():
    checked(out/rel,h)

# Runtime lock only these bytes; generated artifacts stay outside the cut.
manifest=set(sources)|set(fixture)|set(derived)|{"derive.py","make_tb.py","fix-observer.py",
    "tb_suffix.sv.txt","audit.py"}|{"fw/"+n for n in firmware}
stage("STAGE_SHA256SUMS","".join(f"{digest((out/n).read_bytes())}  {n}\n" for n in sorted(manifest)).encode())
print(f"A3b-1 stage: {len(manifest)} pinned runtime files, exact historical DUT/monitors/input")
