from collections import Counter
from pathlib import Path
import json

root=Path("inputs/src")
words=lambda name: [int(x,16) for x in (root/f"{name}.hex").read_text().split()]
addresses={2:words("c_addr"),3:[0x3400],4:words("q_addr")}
contents={2:words("c_word"),3:[0],4:words("q_word")}
data={a:{"req":[],"ret":[],"join":[],"qret":[],"apb":[],"totals":None,"read":None,"fatal":None} for a in range(4)}
lines=Path("logical.log").read_text().splitlines()
assert lines.count("A2B_NARROW_CONTROLLER_PASS")==1
for s in lines:
    f=s.split()
    if not f:continue
    kind=f[0]
    if kind not in ("REQ","RET","COMPLETE","Q_LAST_RET","APB","TOTAL","READBACK","OLD_C_NATIVE_Q_HELD"):continue
    dest=data[int(f[1])]
    if kind in ("REQ","RET"):
        ts,t,p,k=map(int,f[2:6]);a=int(f[6],16)
        row=(ts,t,p,k,a)
        if kind=="REQ":
            wd=int(f[7],16);phy=int(f[8]);dest["req"].append((*row,wd,phy))
        else:
            dest["ret"].append((*row,int(f[7])))
    elif kind in ("COMPLETE","Q_LAST_RET"):
        dest["join" if kind=="COMPLETE" else "qret"].append((int(f[2]),dict(z.split("=") for z in f[3:])))
    elif kind=="APB":
        dest["apb"].append((int(f[2]),int(f[3]),int(f[4],16),int(f[5],16),int(f[6],16),int(f[7])))
    elif kind=="OLD_C_NATIVE_Q_HELD":
        assert dest["fatal"] is None
        dest["fatal"]=(int(f[2]),dict(z.split("=") for z in f[3:]))
    else:
        key="totals" if kind=="TOTAL" else "read"
        assert dest[key] is None
        dest[key]=dict((k,int(v)) for k,v in (z.split("=") for z in f[2:]))
summaries={}
for arm, d in data.items():
    count=Counter()
    assert len(d["req"])==len(d["ret"])==(256 if arm==0 else 321)
    assert len({r[0] for r in d["req"]})==len(d["req"])
    assert len({r[0] for r in d["ret"]})==len(d["ret"])
    assert [r[0] for r in d["req"]]==sorted(r[0] for r in d["req"])
    for (ts,t,p,k,a,wd,phy),(tr,rt,rp,rk,ra,e) in zip(d["req"],d["ret"],strict=True):
        assert tr==ts+1 and (rt,rp,rk,ra)==(t,p,k,a)
        ix=count[t];count[t]+=1
        span={2:64,3:1,4:16}[t]
        assert (p,k,a,wd)==(ix//span,ix%span,addresses[t][ix],contents[t][ix])
        bad=(arm==2 and t==4 and ix==63)
        assert (phy,e)==(not bad,bad)
    assert count==Counter({2:256} if arm==0 else {2:256,3:1,4:64})
    assert d["read"]=={"signed_C":256,"Q":0 if arm==0 else 64,"guards":6}
    assert d["totals"] | {"held":d["totals"]["held"],"old":d["totals"]["old"],"fresh":d["totals"]["fresh"]} == {
            "C":256,"Q_OK_MEM":(0,64,63,64)[arm],"P":int(arm!=0),
            "C_ACK":3 if arm==3 else 4,"Q_ACK":(0,4,3,3)[arm],"guard":int(arm==2),
            "held":d["totals"]["held"],"old":d["totals"]["old"],"fresh":d["totals"]["fresh"]}
    assert (d["totals"]["held"]==0 if arm==0 else d["totals"]["held"]>=8)
    if arm==0:
        assert d["totals"]["old"]>1000
        assert len(d["join"])==1 and not d["qret"]
        assert d["join"][0][0]==d["ret"][-1][0]
        assert d["join"][0][1]=={"c_before":"3","q_before":"0","ack":"10","dma":"010"}
    else:
        assert len(d["qret"])==1
        ts,q=d["qret"][0]
        assert ts==d["ret"][-1][0] and d["ret"][-1][1]==4
        polls={(addr,wd) for tt,w,addr,wd,m,e in d["apb"] if not w and not e and tt<ts}
        assert (0x4000103c,0xff030404 if arm!=3 else 0x03020403) in polls
        assert (0x4000101c,0x6201 if arm!=3 else 0x515) in polls
        assert q=={"err":str(int(arm==2)),"ack":str(int(arm==1)),"c":"3" if arm==3 else "4","q_before":"63",
                   "fresh":str(int(arm>=2)),"offer":"0"}
        if arm==1:
            assert d["join"]==[(ts+1,{"c_before":"4","q_before":"64","ack":"00","dma":"000"})]
        else:
            assert not d["join"] and d["totals"]["fresh"]>0
            errors={addr:wd for tt,w,addr,wd,m,e in d["apb"] if not w and not e and tt>ts}
            assert errors[0x40001040]==2
            assert errors[0x40001048]==(0x11 if arm==2 else 0x12)
            assert errors[0x4000104c]==(0x38fc if arm==2 else 0)
            assert errors[0x40001050]==(0xff036702 if arm==2 else 0x00034023)
    if arm==3:
        tt,m=d["fatal"]
        assert m=={"old":"000023fc","new":"000038fc"}
        assert (tt,2,3,63,0x23fc,0) in d["ret"] and tt<d["ret"][-1][0]
    else:
        assert d["fatal"] is None
    summaries[arm]={"metrics":d["totals"],"match_count":len(d["ret"]),"readback":d["read"],
                     "completion":d["join"],"last_q_return":d["qret"],"actual_writer_fatal_witness":d["fatal"]}
print(json.dumps(summaries,indent=2,sort_keys=True))
