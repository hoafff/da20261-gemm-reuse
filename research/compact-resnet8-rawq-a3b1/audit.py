"""Offline independent A3b-1 edge, firmware PC, data and full RAM audit."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
FW=json.loads((ROOT/"fw/expected.json").read_text())
SOURCE_LOG=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"run.log"
def words(path):
 return [int(x,16) for x in path.read_text().split()]
seed=words(ROOT/"fixture/seed.hex")
image=words(ROOT/"fw/firmware.hex")
expected_ram=words(ROOT/"fixture/expected.hex")
ab=words(ROOT/"fixture/ab_addr.hex")
c,p,q=[list(zip(words(ROOT/f"fixture/{k}_addr.hex"),words(ROOT/f"fixture/{k}_word.hex"))) for k in ("c","p","q")]
name=("A","B","C","P","Q")
def parse(lines):
 rows=defaultdict(list)
 for line in lines:
  pieces=line.split()
  if pieces and pieces[0].startswith(("A3_","B1_")):rows[pieces[0]].append(pieces[1:])
 return rows
rows=parse(SOURCE_LOG.read_text().splitlines())
assert rows["B1_BOOT"]==[["00000000"]]
assert str(rows["B1_PASS"]).count("DMA=752/752")==1
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(b"".join(x.to_bytes(4,"little") for x in image))==FW["generated_image_sha256"]
assert image[1024:]==seed[1024:]

# Firmware APB template. SETUP/ACCESS explicitly tied one cycle and exact LW/SW PC.
setups=rows["B1_SETUP"]; ape=rows["B1_APB"]
assert len(setups)==len(ape)==351
apb=[]
for s,a in zip(setups,ape,strict=True):
 st,pc,addr,w,mask,data=s
 t,apc,aa,aw,am,val,tags=a
 assert int(t)==int(st)+1 and (pc,addr,w,mask)==(apc,aa,aw,am)
 if w=="1": assert data==val
 apb.append((int(t),int(pc,16),int(addr,16),int(w),int(mask,16),int(val,16),tags))
templates=[e for e in FW["events"] if e["kind"]=="APB"]
poll_i=next(i for i,row in enumerate(templates) if row["name"]=="status_poll")
before=templates[:poll_i]; after=templates[poll_i+1:]
polls=apb[len(before):len(apb)-len(after)]
def ab_match(event,row):
 _,pc,addr,w,mask,value,tags=row
 assert (pc,addr,w,mask)==(event["pc"],event["addr"],event["write"],event["strb"]), (event,row)
 if w:assert value==event["wdata"]
 elif "expected_rdata" in event:assert value==event["expected_rdata"]
 assert tags==("10" if event["name"] in ("stage_p","stage_q") else "01" if event["name"]=="rq_start" else "00")
for e,r in zip(before,apb[:len(before)],strict=True):ab_match(e,r)
for e,r in zip(after,apb[-len(after):],strict=True):ab_match(e,r)
assert len(polls)==328 and len(polls)<=FW["max_status_polls"]
for row in polls:ab_match(templates[poll_i],row)
assert all(r[5]&0x1f==1 for r in polls[:-1]) and polls[-1][5]==0x322
assert sum(r[3]==0 for r in apb)==339
assert rows["B1_IRQ"] and [(int(x[1]),int(x[2])) for x in rows["B1_IRQ"]]==[(1,1),(0,0)]

# APB/CPU observer prints before the separate D1 testbench block increments rise;
# the exact same-edge flagged research ACCESS and controller launch calibrate.
start_apb=next(r[0] for r in apb if r[2]==0x40002014 and r[3] and r[6]=="01")
cpu_origin_delta=int(rows["A3_LAUNCH"][0][0])-start_apb
assert cpu_origin_delta==1

# Physical single P0 with old CPU and old DMA retired independently.
cpu_req={};cpu_ret={}
for t,pc,addr,w,mask,val in rows["B1_P0_REQ"]:
 t=int(t)+cpu_origin_delta; assert t not in cpu_req
 cpu_req[t]=(int(pc,16),int(addr,16),int(w),int(mask,16),int(val,16))
for t,pc,addr,w,val in rows["B1_P0_RET"]:
 t=int(t)+cpu_origin_delta; assert t not in cpu_ret
 old=cpu_req[t-1]
 assert (int(pc,16),int(addr,16),int(w))==old[:3]
 cpu_ret[t]=int(val,16)
assert len(cpu_req)==len(cpu_ret)==652
cpu_temp={e["name"]:e for e in FW["events"] if e["kind"]=="P0"}
for key in ("marker_1","marker_2","marker_3","value","exit"):
 e=cpu_temp[key]
 assert [v for v in cpu_req.values() if v[0]==e["pc"]]==[(e["pc"],e["addr"],1,15,e["wdata"])]
reads={key:[(t,a,cpu_ret[t+1]) for t,(pc,a,w,mask,_) in sorted(cpu_req.items()) if pc==cpu_temp[key]["pc"]]
       for key in ("poll_probe","read_c","read_q")}
assert set(t for t,_,_ in reads["poll_probe"])==set(cpu_req).difference(
 [t for t,_,_ in reads["read_c"]+reads["read_q"]]).difference(t for t,v in cpu_req.items() if v[2])
assert len(reads["poll_probe"])==327
assert all(a==0x3ffc and v==0x31b00f5a and cpu_req[t][2:4]==(0,0) for t,a,v in reads["poll_probe"])
assert all(polls[i][0]+cpu_origin_delta<r[0]<polls[i+1][0]+cpu_origin_delta for i,r in enumerate(reads["poll_probe"]))
assert [a for _,a,_ in reads["read_c"]]==list(range(0x2000,0x2400,4))
assert [a for _,a,_ in reads["read_q"]]==list(range(0x3800,0x3900,4))
assert all(v==expected_ram[a//4] and cpu_req[t][2:4]==(0,0) for t,a,v in reads["read_c"]+reads["read_q"])
exit_pc=FW["pc_exit"]
if isinstance(exit_pc,str):exit_pc=int(exit_pc,0)
assert max(cpu_req)==next(t for t,r in cpu_req.items() if r[0]==exit_pc)
wch=0
for _,_,word in reads["read_c"]: wch=(33*wch+word)&0xffffffff
bytech=0
for _,_,word in reads["read_q"]:
 for b in word.to_bytes(4,"little"): bytech=(33*bytech+b)&0xffffffff
assert (wch,bytech)==(0xd2ea32fd,0x163a4a2f)
assert len(rows["B1_RAM"])==4096
new=image.copy()
for i in range(4096):
    a=i*4
    if (0x2000<=a<0x2400 or 0x3800<=a<0x3900): new[i]=expected_ram[i]
new[0xf90//4]=3;new[0xff8//4]=0;new[0xffc//4]=0x163a4a2f
assert [(int(a,16),int(w,16)) for a,w in rows["B1_RAM"]]==[(4*i,w) for i,w in enumerate(new)]

# DMA must match prior rising-edge record; P cache turnover driven only by Q ACK.
dreq={};dret={}
reqs=Counter();ab_n=0
for t,k,pn,n,a,d,mask in rows["A3_REQ"]:
 t,k,pn,n,a,d,mask=int(t),int(k),int(pn),int(n),int(a,16),int(d,16),int(mask,16)
 i=reqs[k];reqs[k]+=1
 assert t not in dreq and t not in cpu_req
 dreq[t]=(k,pn,n,a)
 if k in (0,1):
    assert a==ab[ab_n] and int(a>=0x2800)==k and n==i and mask==d==0
    ab_n+=1
 else:
    vec,wpp={2:(c,64),3:(p,24),4:(q,16)}[k]
    ref,word=vec[i]
    assert (a,pn,n,d,mask)==(ref,i//wpp,i%wpp,0 if k==3 else word,0 if k==3 else 15)
assert reqs=={0:112,1:224,2:256,3:96,4:64}
cacks=[];qacks=[]
for t,k,pn,n,a,d,acks in rows["A3_RET"]:
 t,k,pn,n,a,d=int(t),int(k),int(pn),int(n),int(a,16),int(d,16)
 assert t not in dret
 dret[t]=(k,pn,n,a)
 assert dreq[t-1]==dret[t]
 assert d==(seed[a//4] if k in (0,1,3) else 0)
 assert acks==("10" if k==2 and n==63 else "01" if k==4 and n==15 else "00")
 if acks=="10":cacks.append(t)
 if acks=="01":qacks.append(t)
assert len(dreq)==len(dret)==752 and len(cacks)==len(qacks)==4
cache=[tuple(map(int,a)) for a in rows["A3_CACHE"]]
assert cache==[(v+1,i,16*i) for i,v in enumerate(qacks,1)]
e1={int(t):(int(o),int(n)) for t,o,n in rows["A3_E1"]}
assert len(e1)==len(rows["A3_E1"])==131
assert e1=={t:(dret[t][0],dreq[t][0]) for t in dreq.keys()&dret.keys()}
held=set()
for t,k,a,ca in rows["B1_HELD"]:
 t,k,a,ca=int(t),int(k),int(a,16),int(ca,16)
 assert t not in held and t not in dreq and t in cpu_req and ca==cpu_req[t][1]==0x3ffc
 nxt=min(k2 for k2 in dreq if k2>t)
 assert (dreq[nxt][0],dreq[nxt][3])==(k,a)
 held.add(t)
assert len(held)==27
for j,(t,n,wd,last,keep) in enumerate(rows["A3_IV"]):
 assert int(n)==j and int(wd,16)==seed[ab[j]//4] and int(last)==(j==335) and keep=="f"
for j,(t,n,wd,last,panel) in enumerate(rows["A3_RAW"]):
 assert int(n)==j and int(wd,16)==c[j][1] and int(last)==(j==255) and int(panel)==j//64
assert [tuple(map(int,l[1:])) for l in rows["A3_QUOTA"]]==[(i,64*i) for i in range(1,5)]
assert len(rows["A3_IV"])==336 and len(rows["A3_RAW"])==256
assert len(rows["A3_LAUNCH"])==len(rows["A3_COMPLETE"])==len(rows["A3_NATIVE_DONE"])==1
lc=int(rows["A3_LAUNCH"][0][0]);ct=int(rows["A3_COMPLETE"][0][0])
nd=int(rows["A3_NATIVE_DONE"][0][0]);qr=qacks[-1]
assert lc==next(t+1 for t,pc,a,w,m,d,tags in apb if a==0x40002014)
assert nd==int(rows["A3_RAW"][-1][0])+1 and qr==max(dret) and nd<qr<ct==qr+1
assert rows["A3_COMPLETE"][0][1:]==[f"qlast={qr}",f"done={nd}","C=4","Q=64"]
assert ct<polls[-1][0]+cpu_origin_delta<next(t for t,pc,a,w,m,d,tags in apb if a==0x40001040 and w)+cpu_origin_delta
first=parse((ROOT/"first-observer/run.log").read_text().splitlines())
assert len(first["A3_LAUNCH"])==1 and not first["A3_RET"] and not first["A3_COMPLETE"] and not first["B1_PASS"]
assert "A3_P0_PHYSICAL_MASK" in (ROOT/"first-observer/run.log").read_text()
old_tb=(ROOT/"first-observer/a3b1_tb.sv").read_bytes()
tb=(ROOT/"a3b1_tb.sv").read_bytes()
assert old_tb.count(b"req_epoch!==8'h15")==1 and tb==old_tb.replace(b"req_epoch!==8'h15",b"req_epoch!==8'h01",1)
print(json.dumps({
    "apb_setup_access":len(apb),"cpu_physical_loads":{"C":len(reads["read_c"]),"Q":len(reads["read_q"]),"sentinel":len(reads["poll_probe"])},
    "saved_first_aborted_boot":{"actual_rq_launch":"1","DMA_returns":0,"success":False,"observer_diff_assertion":True},
    "one_successful_nominal_boot":True,"APB_STATUS_polls":len(polls),
    "P0_DMA":{name[k]:v for k,v in sorted(reqs.items())},"req":len(dreq),"ret":len(dret),
    "E1_same_edge_replacements":len(e1),"CPU_physical_grant_dma_hold":len(held),
    "ACK":{"C":len(cacks),"Q":len(qacks)},"full_ram_passive_words":len(new),
    "C_word_digest":f"{wch:08x}","Q_byte_digest":f"{bytech:08x}",
    "end_image_sha256":sha(b"".join(v.to_bytes(4,"little") for v in new)),
    "ordering_anchor_ticks":{"launch":lc,"last_raw_C":nd-1,"native_DONE":nd,"last_Q_ACK":qr,"dual_COMPLETE":ct},
},sort_keys=True,indent=2))
