"""Cross-arm measurements after two sealed nominal boots; no simulator."""
from collections import Counter
from pathlib import Path
import json
from audit import verify

A,ra=verify("A",Path("A/run.log"))
B,rb=verify("B",Path("B/run.log"))
assert (A["total"], B["total"])==(30116,23748)
assert A["phases"]["pack"]==B["phases"]["pack"] and A["phases"]["consume"]==B["phases"]["consume"]
def phase(r,j,left,right):
    l=j[left];u=j[right]
    def rows(k):
        return [[int(t)-l,*v] for t,*v in r[k] if l<int(t)<=u]
    return {k:rows(k) for k in ("WB","SP","CPU","CPRET")}
for i,(a,b) in enumerate(zip(A["jobs"],B["jobs"],strict=True)):
    for l,r in (("pack","compute"),("consume","commit")):
        ha=phase(ra,a,l,r);hb=phase(rb,b,l,r)
        for k in ha:
            assert ha[k]==hb[k],(i,l,k,len(ha[k]),len(hb[k]))
def describe(j):
    return [dict(setup=g["launch"]-g["compute"],launch_to_done=g["done"]-g["launch"],
                 done_to_post=g["post"]-g["done"]) for g in j]
out=dict(A=A,B=B,phase_relative_pack_and_consume_WB_P0_CP_RET_same=True,
    A_compute_split=describe(A["jobs"]),B_compute_split=describe(B["jobs"]),
    saving=A["total"]-B["total"],reduction_pct=100*(A["total"]-B["total"])/A["total"],
    threshold_margin=B["target"]-B["total"],acceleration=A["total"]/B["total"],
    limits=["one nominal boot per arm","same preloaded Chelsea 2xM16 N16 K27->28 only",
      "RAW signed C checked at physical writes and passive memory replay per job; ordered Q physically loaded by CPU",
      "no equal-intermediate traffic or cold-acquisition/physical assumptions"])
print(json.dumps(out,sort_keys=True,indent=2))
