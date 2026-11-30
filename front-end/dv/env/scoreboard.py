"""Reference outputs derive from UCI features and signed matrices independent of RTL addressing."""
import re
import struct

def stage_fields(output, tag):
    line, = [l for l in output.splitlines() if l.startswith(tag+" ")]
    return {k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}


def golden(features, q):
    w1,w2=q["w1"],q["w2"]
    c1=[sum(x*r[j] for x,r in zip(features,w1,strict=True)) for j in range(32)]
    h=[min(127,(max(0,v+b)+(1<<(q["shift"]-1))) >> q["shift"]) for v,b in zip(c1,q["b1"],strict=True)]
    c2=[sum(x*r[j] for x,r in zip(h,w2,strict=True)) for j in range(10)]
    y=max(range(10),key=lambda j:c2[j]+q["b2"][j])
    return [bytes(features),struct.pack("<32i",*c1),bytes(h),struct.pack("<10i",*c2),struct.pack("<i",y)],y


