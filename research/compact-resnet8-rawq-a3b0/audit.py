from pathlib import Path
from collections import Counter
import json,hashlib
expected=json.loads(Path("expected.json").read_text())
bin_data=Path("firmware.bin").read_bytes()
assert len(bin_data)==16384
assert bin_data==b"".join(int(x,16).to_bytes(4,"little") for x in Path("firmware.hex").read_text().split())
summ={}
for a,ex in expected["events"].items():
    s=Path(f"{a}.log").read_text().splitlines()
    obs=[]
    setup=None
    setups=0
    irqs=[]
    boot=[]
    passes=[]
    for line in s:
        h,*r=line.split() if line else [""]
        if h=="BOOT":
            boot.append(r)
        elif h=="SETUP":
            assert setup is None
            setup=(int(r[0],16),int(r[1],16),int(r[2]),int(r[3],16),int(r[4],16))
            setups+=1
        elif h=="APB":
            pc,addr,wr,strobe,data,err,hit,stage,reject=(int(z,b) for z,b in zip(r,(16,16,10,16,16,10,10,10,10),strict=True))
            assert setup is not None and setup[:4]==(pc,addr,wr,strobe)
            assert not wr or setup[4]==data
            assert addr%4==0
            setup=None
            obs.append(dict(kind="apb",pc=pc,addr=addr,wr=wr,strb=strobe,data=data,err=err,hit=hit,stage=stage,reject=reject))
        elif h=="TRAP":
            pc,cause,mtval=(int(i,16) for i in r)
            obs.append(dict(kind="trap",pc=pc,cause=cause,mtval=mtval))
        elif h=="WB":
            pc,data=(int(i,16) for i in r)
            obs.append(dict(kind="wb",pc=pc,data=data))
        elif h=="P0":
            pc,addr,data=(int(i,16) for i in r)
            obs.append(dict(kind="p0",pc=pc,addr=addr,data=data))
        elif h=="IRQ":
            irqs.append(tuple(map(int,r)))
        elif h=="PASS":
            passes.append(r)
    rx=[{k:v for k,v in row.items() if k!="name"} for row in ex]
    for got,want in zip(obs,rx,strict=True):
        assert got==want,(a,got,want)
        op=int.from_bytes(bin_data[got["pc"]:got["pc"]+4],"little")&0x7f
        assert op in (3,0x23)
        if got["kind"]=="trap":
            assert op==(3 if got["cause"]==5 else 0x23)
        if got["kind"]=="apb":
            assert op==(0x23 if got["wr"] else 3)
    cnt=Counter(r["kind"] for r in obs)
    assert setup is None and setups==cnt["apb"] and boot==[[str(int(a=="on")),"pc0=00000000"]]
    assert irqs==([] if a=="off" else [(1,2),(0,0)])
    assert len(passes)==1
    tested=Counter()
    for event in ex:
        if event["kind"]=="trap":tested[event["cause"]]+=1
    assert list(map(int,passes[0][:-1]))==[int(a=="on"),setups,setups,cnt["wb"],cnt["trap"],cnt["p0"],int(a=="on"),int(a=="on")]
    assert int(passes[0][-1],16)==(0x1aa38160 if a=="on" else 0x0ff07216)
    summ[a]={"SETUP":setups,"APB_ACCESS":cnt["apb"],"APB_ERROR":sum(r.get("err",0) for r in obs),
             "rq_selected_accepted_or_descriptor_reject":sum(r.get("hit",0) for r in obs),
             "APB_load_WB":cnt["wb"],"trap":dict(tested),"P0":cnt["p0"],"Q_stage_writes":sum(r.get("stage",0) for r in obs),
             "descriptor_reject":sum(r.get("reject",0) for r in obs),"pin_IRQ":irqs,
             "VALUE":passes[0][-1],"EXIT":0,"capsule_sha256":hashlib.sha256(bin_data).hexdigest()}
print(json.dumps(summ,sort_keys=True,indent=2))
