"""Offline exact replay. Nominal runner success and tail SRAM are separate gates."""
import json,sys
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path

name=sys.argv[1] if len(sys.argv)>1 else "run.log"
w=lambda file:[int(x,16) for x in Path("fixture/"+file+".hex").read_text().split()]
seed=w("seed")
final=w("expected")
boot=[int(x,16) for x in Path("fw/firmware.hex").read_text().split()]
prog=json.loads(Path("fw/expected.json").read_bytes())
fix=json.loads(Path("fixture/fixture.json").read_bytes())
assert len(seed)==len(final)==len(boot)==4096
assert prog["generated_image_sha256"]==sha256(Path("fw/firmware.bin").read_bytes()).hexdigest()
shape={}
for k in ("ab","c","p","q"):shape[k]=list(zip(w(k+"_addr"),w(k+"_word"),strict=True))
job=[None]+[{"rq":[],"rs":[],"iv":[],"c":[],"cache":[],"quota":[],"irq":[],"cpu_c":[],"cpu_q":[],
              "end":None,"launch":None,"start":None,"native":None,"hash":None} for _ in range(2)]
apb=[];setup=[];cpu=[];cpu_ret=[];ram_dump=[];terminal=[]
rst=[];logs=Path(name).read_text().splitlines()
mem=boot.copy()
cpu_old=dma_old=None
last_tick=0
physical_edges=set()
shadow_job=0
write=lambda ls: b"".join(x.to_bytes(4,"little") for x in ls)
dec=lambda seq:tuple(map(int,seq))
hexints=lambda seq:tuple(int(x,16) for x in seq)
def event_cpu(addr,data,wr,mask):
    assert addr%4==0 and (0<=addr<0x4000)
    if wr:
        assert mask==15
        mem[addr//4]=data
        return 0
    assert mask==0
    return mem[addr//4]
def c_oracle(j):return dict(shape["c"][256*(j-1):256*j])
def q_oracle(j):return dict(shape["q"][64*(j-1):64*j])

for ln in logs:
    if not ln.startswith("E2_"): continue
    tag,*p=ln.split()
    if tag=="E2_BOOT":
        rst.append(p)
        continue
    if tag=="E2_RAM":
        ram_dump.append(hexints(p))
        continue
    tick=int(p[0]);assert tick>=last_tick,(ln,last_tick);last_tick=tick
    if tag=="E2_SETUP":
        setup.append((tick,int(p[1],16),int(p[2],16),int(p[3]),int(p[4],16),int(p[5],16)));continue
    if tag=="E2_APB":
        t=(tick,*hexints(p[1:6]),p[6])
        idx=len(apb)
        before=setup[idx]
        assert before[0]+1==tick and before[1:5]==t[1:5] and (not t[3] or before[5]==t[5])
        apb.append(t);continue
    if tag=="E2_CPU":
        pc,addr,wr,mask,data=hexints(p[1:])
        assert cpu_old is None and tick not in physical_edges
        physical_edges.add(tick)
        exp=event_cpu(addr,data,wr,mask)
        item=(tick,pc,addr,wr,mask,data)
        assert prog["labels"] and (int.from_bytes(Path("fw/firmware.bin").read_bytes()[pc:pc+4],"little")&127)==(0x23 if wr else 3)
        cpu.append(item);cpu_old=(*item[:4],exp)
        continue
    if tag=="E2_CPU_RET":
        pc,addr,wr,data=hexints(p[1:])
        assert cpu_old==(tick-1,pc,addr,wr,data),(cpu_old,ln)
        cpu_ret.append((tick,pc,addr,wr,data))
        if not wr:
            for j in (1,2):
                epoch=prog["epochs"][j-1]
                if pc==epoch["pc_c_lw"]:job[j]["cpu_c"].append((addr,data))
                if pc==epoch["pc_q_lw"]:job[j]["cpu_q"].append((addr,data))
        cpu_old=None
        continue
    k=int(p[1]);assert k in (1,2)
    j=job[k]
    if tag=="E2_LAUNCH":
        assert shadow_job+1==k and j["launch"] is None and dma_old is None and cpu_old is None
        assert hexints(p[2:4])==(0x3400+(k-1)*256,0x3800+(k-1)*256)
        assert int(p[4])==k
        if k==2:
            assert job[1]["hash"] and len(job[1]["cpu_c"])==256 and len(job[1]["cpu_q"])==64
            assert all(mem[a//4]==v for a,v in (c_oracle(1)|q_oracle(1)).items())
            assert mem[0x1c00//4:0x1dc0//4]==seed[0x3000//4:0x31c0//4]
        j["launch"]=tick;shadow_job=k
    elif tag=="E2_START":
        assert dec(p[2:])==(k,1) and j["start"] is None and j["launch"]<tick
        j["start"]=tick
    elif tag=="E2_IV":
        pos=int(p[2]);assert pos==len(j["iv"])<336
        assert hexints(p[3:])==(shape["ab"][(k-1)*336+pos][1],int(pos==335),15)
        j["iv"].append(tick)
    elif tag=="E2_C":
        pos=int(p[2]);assert pos==len(j["c"])<256
        assert hexints(p[3:])==(shape["c"][(k-1)*256+pos][1],int(pos==255))
        j["c"].append(tick)
    elif tag=="E2_CACHE":
        pos=int(p[2]);assert pos==len(j["cache"])+1 and int(p[3])==pos*16
        j["cache"].append(tick)
    elif tag=="E2_QUOTA":
        assert int(p[2])==(len(j["quota"])+1)*64
        j["quota"].append(tick)
    elif tag=="E2_REQ":
        role,epoch,panel,seq=dec(p[2:6]);addr,data,mask=hexints(p[6:])
        assert j["start"]<tick and j["end"] is None and epoch==k and dma_old is None and tick not in physical_edges
        physical_edges.add(tick)
        n=sum(r[1]==role for r in j["rq"])
        if role<2:
            abi=sum(r[1]<2 for r in j["rq"])
            assert (addr,data,mask,panel,seq)==(shape["ab"][(k-1)*336+abi][0],0,0,n//56*(2 if role==0 else 1),n)
            assert (addr>=0x2800)==bool(role)
            assert mem[addr//4]==shape["ab"][(k-1)*336+abi][1]
        else:
            letter="cpq"[role-2]
            span=(256,96,64)[role-2]
            plen=(64,24,16)[role-2]
            ad,val=shape[letter][(k-1)*span+n]
            assert (addr,panel,seq)==(ad,n//plen,n%plen)
            assert (data,mask)==((0,0) if role==3 else (val,15))
            if role==3: assert mem[addr//4]==val
        val=event_cpu(addr,data,mask!=0,mask)
        dma_old=(tick,role,epoch,panel,seq,addr,val)
        j["rq"].append((tick,role,epoch,panel,seq,addr,data,mask))
    elif tag=="E2_RET":
        role,epoch,panel,seq=dec(p[2:6]);addr,data=hexints(p[6:8]);c_ack,q_ack=dec(p[8])
        assert dma_old==(tick-1,role,epoch,panel,seq,addr,data),(ln,dma_old)
        assert (c_ack,q_ack)==(role==2 and seq==63,role==4 and seq==15)
        j["rs"].append((tick,role,epoch,panel,seq,addr,data,c_ack,q_ack))
        dma_old=None
    elif tag=="E2_NATIVE_DONE":
        assert j["native"] is None and len(j["c"])==256 and j["c"][-1]+1==tick
        j["native"]=tick
    elif tag=="E2_DONE":
        assert j["end"] is None and j["start"]<j["native"]<int(p[2])<tick and j["native"]==int(p[3])
        assert dma_old is None and j["rs"][-1][0]==int(p[2]) and j["rs"][-1][1]==4
        assert all(mem[a//4]==v for a,v in (c_oracle(k)|q_oracle(k)).items())
        if k==2:assert all(mem[a//4]==v for a,v in q_oracle(1).items())
        j["end"]=tick;j["done_fields"]=dec(p[4:])
    elif tag=="E2_IRQ":
        j["irq"].append((tick,*dec(p[2:])))
    elif tag=="E2_HASH":
        assert j["hash"] is None
        j["hash"]=(tick,*hexints(p[2:]))
    else:raise AssertionError(ln)

assert rst==[["00000000"]] and cpu_old is None and dma_old is None
assert len(setup)==len(apb)
ae=[x for x in prog["events"] if x["kind"]=="APB"]
phase_apb=[]
def assertevent(g,e):
    _,pc,addr,wr,strb,data,_=g
    assert (pc,addr,wr,strb)==(e["pc"],e["addr"],e["write"],e["strb"]),(g,e)
    if wr or "expected_rdata" in e:assert data==e["wdata" if wr else "expected_rdata"],(g,e)
ai=0
for e in ae:
    if e.get("repeat"):
        pi=ai
        while ai<len(apb) and apb[ai][1]==e["pc"]:
            assertevent(apb[ai],e); ai+=1
        assert ai>pi+1
        assert apb[ai-1][5]==0x322 and all(r[5]&0x16==0 for r in apb[pi:ai-1])
        phase_apb.append(apb[pi:ai])
    else:
        assertevent(apb[ai],e);ai+=1
assert ai==len(apb)
ce=[x for x in prog["events"] if x["kind"]=="P0"]
assert {x["pc"] for x in ce}=={x[1] for x in cpu}
for e in ce:
    expected_count=(e.get("ordered_words",1) if not e.get("runtime_count")
                    else len(phase_apb[0 if e["name"].endswith("_1") else 1])-1)
    ii=[x for x in cpu if x[1]==e["pc"]]
    assert len(ii)==expected_count,(e,len(ii),expected_count)
    for n,(time,pc,addr,wr,mask,data) in enumerate(ii):
        assert (addr,wr,mask)==(e["addr"]+n*e.get("stride",0),e["write"],e["strb"])
        if "wdata" in e:assert data==e["wdata"]
        if e["name"]=="copy_a_sw":assert data==seed[0x3000//4+n]

def roll(data,h=0):
    for v in data:h=(33*h+v)&0xffffffff
    return h
agg=0;out=[]
for k in (1,2):
    j=job[k];req=Counter(r[1] for r in j["rq"]);ret=Counter(r[1] for r in j["rs"])
    assert req==ret=={0:112,1:224,2:256,3:96,4:64}
    assert j["done_fields"][:7]==(336,256,112,224,256,96,64)
    assert len(j["cache"])==4 and len(j["quota"])==4 and len(j["c"])==256 and len(j["iv"])==336
    assert len(j["irq"])==2 and j["irq"][0][1:]==(1,1) and j["irq"][1][1:]==(0,0)
    assert j["irq"][0][0]>j["end"]
    assert j["cpu_c"]==sorted(c_oracle(k).items()) and j["cpu_q"]==sorted(q_oracle(k).items())
    ch=roll([v for a,v in j["cpu_c"]]); qb=write([v for a,v in j["cpu_q"]])
    q=roll(qb);agg=roll(qb,agg)
    assert j["hash"][1:]==(ch,q,agg)
    assert (f"{ch:08x}",f"{q:08x}")==tuple(fix["jobs"][k-1][x] for x in ("c_hash","q_hash"))
    base=int(prog["epochs"][k-1]["pc_start"]);assert next(t[0] for t in apb if t[1]==base)==j["launch"]
    ackpc=int(prog["epochs"][k-1]["pc_w1c"]);acktime=next(t[0] for t in apb if t[1]==ackpc)
    assert j["end"]<acktime<j["irq"][1][0]<j["hash"][0]
    out.append({"epoch":k,"dma_A_B_C_P_Q":[req[i] for i in range(5)],"iv":336,"c_signed_words":256,
                "ack_c":sum(r[-2] for r in j["rs"]),"ack_q":sum(r[-1] for r in j["rs"]),
                "physical_e1_replacements":j["done_fields"][-2],"held_on_sentinel":j["done_fields"][-1],
                "C_hash":f"{ch:08x}","Q_hash":f"{q:08x}",
                "status_polls":len(phase_apb[k-1]),"sentinel_reads":len(phase_apb[k-1])-1,
                "sequence":{"START":j["launch"],"CMD":j["start"],"native_DONE":j["native"],
                           "last_Q_OK":j["rs"][-1][0],"SUCCESS":j["end"],"W1C":acktime}})
assert f"{agg:08x}"==fix["combined_q_hash"]
expect=boot[:1024]+final[1024:]
expect[0xf90//4]=6;expect[0xff8//4]=0;expect[0xffc//4]=agg
assert mem==expect
passed=any(s.startswith("A3B2_REARM_PASS ") for s in logs)
if passed:
    assert ram_dump==[(x*4,mem[x]) for x in range(4096)]
else:
    assert not ram_dump and any("Assertion failed" in s and "END_ACCOUNTING" in s for s in logs)
    assert len(sys.argv)>2 and sys.argv[2]=="--terminal-observer-stop"
print(json.dumps({"source":name,"harness_PASS":passed,"terminal_snapshot_direct":bool(ram_dump),
                  "full_ram_shadow_replay_sha256":sha256(write(mem)).hexdigest(),
                  "APB_access":len(apb),"CPU_P0_accept":len(cpu),"CPU_P0_retire":len(cpu_ret),
                  "boot_count":len(rst),"Q_combined_hash":f"{agg:08x}","epochs":out},indent=2,sort_keys=True))
