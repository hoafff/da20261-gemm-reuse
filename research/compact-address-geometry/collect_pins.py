from pathlib import Path
import json, re, sys
m=json.loads(Path("sky130.json").read_text())["modules"]["r4_core"]
def bitset(pattern,bits):
 s=[k for k in m["netnames"] if re.fullmatch(pattern,k)]
 print("matched",pattern,s)
 out=set().union(*(set(m["netnames"][name]["bits"]) for name in s))
 assert len(out)==bits,(s,len(out),bits)
 assert all(isinstance(x,int) for x in out)
 return out
acc=bitset(r"accum\[\d+\]",16*4*int(sys.argv[1]))
sums=bitset(r"sums\[\d+\]",4*18)
def find(bits):
 out=set()
 dins=set()
 for name,c in m["cells"].items():
  b=c["connections"]
  if c["type"].startswith("DFF") and b.get("Q",[None])[0] in bits:
   assert not len(b["Q"])!=1 or len(b["D"])!=1,(name,b)
   assert '/' not in name and '{' not in name and '}' not in name, name
   out.add(name+"/Q")
   dins.add(name+"/D")
 assert len(out)==len(dins)==len(bits),(len(out),len(dins),len(bits))
 return sorted(out),sorted(dins)
accQ,accD=find(acc)
sumsQ,_=find(sums)
print("FF pins",{"accQ":len(accQ),"accD":len(accD),"sumsQ":len(sumsQ)})
with open("path_sets.tcl","w") as f:
 for label,pins in [("accQ",accQ),("accD",accD),("sumsQ",sumsQ)]:
  f.write("set "+label+" [get_pins {"+' '.join(pins)+"}]\n")
  f.write("if {[llength $"+label+"] != "+str(len(pins))+"} {error \""+label+" collection mismatch\"}\n")
ctrl={
    "geoQ":(("md","nd","kd","m0","n0","k0","kb"),"Q"),
    "loadQ":(("accepted","written"),"Q"),
    "loadD":(("accepted","written"),"D"),
    "gatherD":(("remain","response_index","reserved_a","have_a"),"D"),
}
with open("path_sets.tcl","a") as f:
    for tag,(names,direction) in ctrl.items():
        bits=set()
        for name in names:
            ns=m["netnames"][name]["bits"]
            assert all(isinstance(i,int) for i in ns),(tag,name,ns)
            bits.update(ns)
        q,d=find(bits)
        pins=q if direction=="Q" else d
        f.write("set "+tag+" [get_pins {"+' '.join(pins)+"}]\n")
        f.write("if {[llength $"+tag+"] != "+str(len(pins))+"} {error \""+tag+" collection mismatch\"}\n")
