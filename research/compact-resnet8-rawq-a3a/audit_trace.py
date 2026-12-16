"""Offline edge/owner/byte replay; no EDA and no dependency on simulator executable."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parent
FIX=ROOT/"fixture"
NAMES=("A","B","C","P","Q")
def hexes(name):
    return [int(x,16) for x in (FIX/name).read_text().splitlines()]

def replay(lines):
    z=defaultdict(list)
    for ln in lines:
        tokens=ln.split()
        if tokens and tokens[0].startswith("A3_"):
            z[tokens[0]].append(tokens[1:])
    assert len(z["A3_PASS"])==1
    seed=hexes("seed.hex")
    final=hexes("expected.hex")
    ab=hexes("ab_addr.hex")
    c,p,q=[list(zip(hexes(f"{k}_addr.hex"),hexes(f"{k}_word.hex"))) for k in ("c","p","q")]
    assert (len(seed),len(final),len(ab),len(c),len(p),len(q))==(4096,4096,336,256,96,64)
    assert [len({x for x,_ in vec}) for vec in (c,p,q)]==[256,48,64]
    assert all(seed[a//4]==0x31b00f5a for a,_ in c+q)
    req,ret={},{}
    u_ab=0
    next_seq=Counter()
    for t,kind,panel,seq,addr,data,mask in z["A3_REQ"]:
        t,k,pn,n=int(t),int(kind),int(panel),int(seq)
        addr,data,mask=int(addr,16),int(data,16),int(mask,16)
        i=next_seq[k]
        next_seq[k]+=1
        assert t not in req
        req[t]=(k,pn,n,addr)
        if k in (0,1):
            assert addr==ab[u_ab] and n==i and mask==data==0
            assert (addr>=0x2800)==(k==1)
            u_ab+=1
        else:
            v,div={2:(c,64),3:(p,24),4:(q,16)}[k]
            va,vdata=v[i]
            assert (pn,n,addr,data,mask)==(i//div,i%div,va,0 if k==3 else vdata,0 if k==3 else 15)
    assert next_seq=={0:112,1:224,2:256,3:96,4:64}
    ca,qa=[],[]
    for t,kind,panel,seq,addr,data,acks in z["A3_RET"]:
        t,k,pn,n=int(t),int(kind),int(panel),int(seq)
        addr,data=int(addr,16),int(data,16)
        assert t not in ret
        ret[t]=(k,pn,n,addr)
        assert req[t-1]==ret[t]
        assert data==(seed[addr//4] if k in (0,1,3) else 0)
        assert acks==("10" if k==2 and n==63 else "01" if k==4 and n==15 else "00")
        if acks=="10": ca.append(t)
        if acks=="01": qa.append(t)
    assert len(req)==len(ret)==752 and len(ca)==len(qa)==4
    e1={int(t):(int(a),int(b)) for t,a,b in z["A3_E1"]}
    assert len(e1)==len(z["A3_E1"])==138
    assert e1=={t:(ret[t][0],req[t][0]) for t in req.keys()&ret.keys()}
    assert len(z["A3_IV"])==336
    for i,(_,n,data,last,keep) in enumerate(z["A3_IV"]):
        assert int(n)==i and int(data,16)==seed[ab[i]//4] and int(last)==(i==335) and int(keep,16)==15
    assert len(z["A3_RAW"])==256
    for i,(_,n,data,last,pn) in enumerate(z["A3_RAW"]):
        assert int(n)==i and int(data,16)==c[i][1] and int(last)==(i==255) and int(pn)==i//64
    assert [tuple(map(int,r[1:])) for r in z["A3_QUOTA"]]==[(i,64*i) for i in range(1,5)]
    c_cache=[tuple(map(int,row)) for row in z["A3_CACHE"]]
    assert c_cache==[(old_ack+1,n,16*n) for n,old_ack in enumerate(qa,1)]
    assert len(z["A3_LAUNCH"])==len(z["A3_NATIVE_DONE"])==len(z["A3_COMPLETE"])==1
    launch=int(z["A3_LAUNCH"][0][0])
    done=int(z["A3_NATIVE_DONE"][0][0])
    last_raw=int(z["A3_RAW"][-1][0])
    qlast=qa[-1]
    complete,*meta=z["A3_COMPLETE"][0]
    complete=int(complete)
    assert launch<min(req) and done==last_raw+1
    assert complete==qlast+1 and done<qlast and qlast==max(ret)
    assert meta==[f"qlast={qlast}",f"done={done}","C=4","Q=64"]
    apb=[(int(t),int(w),int(a,16),int(d,16)) for t,w,a,d in z["A3_APB"]]
    assert len([1 for _,w,a,d in apb if (w,a,d)==(1,0x18,1)])==1
    assert [(w,a,d) for _,w,a,d in apb[:6]]==[(0,4*i,v) for i,v in enumerate((
       0x44413236,0x80030001,0x707f,0x40080802,0x802020,0x10048001))]
    assert [(w,a,d) for _,w,a,d in apb[-6:]] == [
        (0,0x1c,0x322),(0,0x3c,0xff030404),(0,0x40,1),(1,0x40,1),(0,0x1c,0x32a),(0,0x40,0)]
    mem=[(int(a,16),int(w,16)) for a,w in z["A3_READ"]]
    assert mem==[(4*i,v) for i,v in enumerate(final)]
    raw=b"".join(v.to_bytes(4,"little") for a,v in mem if 0x3800<=a<0x3900)
    digest=0
    for x in raw:
        digest=(33*digest+x)&0xffffffff
    assert len(raw)==256 and digest==0x163a4a2f
    actual_final_digest=hashlib.sha256(b"".join(v.to_bytes(4,"little") for _,v in mem)).hexdigest()
    assert actual_final_digest=="4db4427d68e0ba4c324478e8307d60e30e1276abbecf80f3157e9b5c0fa88e97"
    m=dict(v.split("=") for v in z["A3_PASS"][0])
    assert int(m["OLD_FIFO"])>0 and int(m["QHOLD"])>0
    return {"typed_dma":{NAMES[k]:v for k,v in sorted(next_seq.items())},"requests":len(req),"returns":len(ret),
       "IV_words":len(z["A3_IV"]),"RAW_C":len(z["A3_RAW"]),"C_ACK":len(ca),"Q_ACK":len(qa),
       "same_edge_E1":len(e1),"E1_roles":dict(Counter(NAMES[a]+"->"+NAMES[b] for a,b in e1.values())),
       "queued_older_C_samples":int(m["OLD_FIFO"]),"last_Q_wait_samples":int(m["QHOLD"]),
       "cache_panel_advances":len(c_cache),"APB_command":1,"word_readbacks":len(mem),
       "memory_sha256":actual_final_digest,"Q_byte_digest":f"{digest:08x}",
       "anchors":{"launch":launch,"last_native_C":last_raw,"native_done":done,"last_Q_ret":qlast,"complete":complete}}

if __name__=="__main__":
    src=Path(sys.argv[1] if len(sys.argv)>1 else ROOT/"run.log")
    r=src.read_text().splitlines()
    print(json.dumps(replay(r),sort_keys=True,indent=2))
    if "--sensitivity" in sys.argv:
        lines=r.copy()
        j=next(i for i,x in enumerate(lines) if x.startswith("A3_COMPLETE "))
        terms=lines[j].split()
        terms[1]=terms[2].split("=")[1]
        lines[j]=" ".join(terms)
        try:
            replay(lines)
        except AssertionError:
            print("offline checker rejects COMPLETE at last-Q retirement")
        else:
            raise AssertionError("missed early-SUCCESS text mutation")
