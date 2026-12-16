"""Independent signed/pairing/masked byte oracle on recorded rising-edge events."""
from pathlib import Path
from collections import Counter, defaultdict
from hashlib import sha256
import json
import sys

P=Path
M=(0x580,0x5dc,0x5fc,0x62e,0x64c,0x666,0x680)
CRC=0x29873398
names=("pack","compute","post","consume","commit")
h=lambda b:sha256(b).hexdigest()
u=lambda b:int.from_bytes(b,"little")
def decode(path):
    out=defaultdict(list)
    for line in path.read_text().splitlines():
        xs=line.split()
        if xs and xs[0][0].isalpha():out[xs[0]].append(xs[1:])
    return out

def check_A_reference(rows):
    exact=json.loads(P("A-reference.json").read_text())
    assert len(exact)==15
    for k,x in exact.items():
        selected=sorted(rows[k]) if k=="RAM" else rows[k]
        encoded=json.dumps(selected,separators=(",",":")).encode()
        assert dict(rows=len(selected),sha256=h(encoded))==x,(k,len(selected))

def verify(tag,path,pre=False):
    r=decode(path)
    b=tag=="B"
    init=b"".join(int(x,16).to_bytes(4,"little") for x in P(f"{tag}/image.hex").read_bytes().splitlines())
    ga,gc,gq=[bytes.fromhex(P(f"oracle-{n}.hex").read_text()) for n in "ACQ"]
    assert h(gc)=="2603c842469ff2fabc10184d4e5a56f66d0d93069746b33ca49ee9552be9b595"
    assert h(gq)=="72402ad474744c5bb67c87d6631169594b19f4b5103247b2a7a190e717ecbcc2"
    assert r["PROFILE"]==[["1"]] and r["RESET"]==[[str(v) for v in (6000+12000*i,int(i>=4),int(i>=6),min(i+1,4))] for i in range(7)]
    wb={int(t):int(pc,16) for t,pc in r["WB"]}
    marks=[(t,pc) for t,pc in wb.items() if pc in M]
    assert [pc for t,pc in marks]==[M[0],*M[1:-1],*M[1:-1],M[-1]],marks
    begin,end=marks[0][0],marks[-1][0]
    jobs=[dict(zip(names,[t for t,pc in marks[start:start+5]],strict=True)) for start in (1,6)]
    for j,g in enumerate(jobs,1):
        launch,done=[(int(r[k][j-1][0]),int(r[k][j-1][1])) for k in ("LAUNCH","DONE")]
        assert launch[1]==done[1]==j and g["compute"]<launch[0]<done[0]<g["post"]
        g.update(launch=launch[0],done=done[0])
        assert list(map(int,r["DESC"][j-1][:5]))==[launch[0]+1,j,16,16,28] and list(map(lambda z:int(z,16),r["DESC"][j-1][5:]))==[0x1c00,0x2800,0x2000]
    sums={k:sum(g[e]-g[s] for g in jobs) for k,e,s in (("pack","compute","pack"),("compute","post","compute"),("postprocess","consume","post"),("consume","commit","consume"))}
    sums["tail"]=end-begin-sum(sums.values())
    if not b:assert (begin,end,sums)==(170,30286,dict(pack=7958,compute=4640,postprocess=14550,consume=2874,tail=94))
    else:assert {k:sums[k] for k in ("pack","consume","tail")}==dict(pack=7958,consume=2874,tail=94),sums
    cpu={}
    for t,w,a,m,x in r["CPU"]:
        t=int(t);assert t not in cpu
        cpu[t]=(int(w),*(int(y,16) for y in (a,m,x)))
    dma={}
    for t,j,w,a,m,x in r["REQ"]:
        t=int(t);assert t not in dma and t not in cpu
        dma[t]=int(j),int(w),*(int(y,16) for y in (a,m,x))
    dr={}
    for t,j,w,a,x in r["RET"]:
        t=int(t);assert t not in dr
        dr[t]=int(j),int(w),int(a,16),int(x,16)
    assert set(dr)=={t+1 for t in dma}
    cr={} if pre else {int(t):(int(pc,16),int(w),int(a,16),int(x,16)) for t,pc,w,a,x in r["CPRET"]}
    if not pre:
        assert len(cr)==len(r["CPRET"]) and set(cr)=={t+1 for t in cpu if cpu[t][1]!=0xff8}
    dt={int(t):tuple(map(int,v)) for t,*v in r["DT"]}
    st={int(t):tuple(map(int,v)) for t,*v in r["ST"]}
    if b:
        assert len(dt)==len(st)==1504 and set(dt)==set(dr) and set(st)==set(dma)
        assert all(st[t]==dt[t+1] for t in st)
    else:assert not st and not dt and not r["SNAP"] and not r["QACK"]
    mem=bytearray(init);counts=[Counter(),Counter()]; writes=[Counter(),Counter()]; qreads=[[],[]]
    acs=[Counter(),Counter()]; corder=[[],[]]; expected_ret={}
    row_native=[[],[]]; cqtime=[[],[]]; qtime=[[],[]]; event_notes=[{},{}]
    gc_ref=lambda j,a:u(gc[1024*j+a-0x2000:1024*j+a-0x2000+4])
    gq_ref=lambda a:u(gq[a-0x3800:a-0x3800+4])
    epoch_idx=lambda t:len([g for g in jobs if t>=g["pack"]])-1
    shakt=lambda a:u(mem[a:a+4])
    timepoints=set(wb)|set(cpu)|set(dma)|set(cr)|set(dr)
    low_sp=min(int(x,16) for _,x in r["SP"])
    assert low_sp>=0xb00 and low_sp<=0xd00 and [int(x,16) for _,x in r["SP"][:2]]==[0x1000,0xd00]
    for t in sorted(timepoints):
        j=epoch_idx(t)
        if t in dr:
            dj,w,a,x=dr[t]
            assert (dj,w,a)==dma[t-1][:-2] and (w or x==expected_ret[t]),(t,dr[t],dma[t-1])
        if t in cr:
            pc,w,a,x=cr[t]
            assert (w,a)==cpu[t-1][:2] and (w or x==expected_ret[t]),(t,cr[t],cpu[t-1])
        if t in wb and j>=0:
            g=jobs[j];q0=0x3800+256*j
            if t==g["compute"]:assert mem[0x1c00:0x1dc0]==ga[j*448:(j+1)*448]
            if t==g["post"]:assert mem[0x2000:0x2400]==gc[j*1024:(j+1)*1024]
            if t==g["consume"]:assert mem[q0:q0+256]==gq[j*256:(j+1)*256]
            if t==g["commit"]:assert mem[0x3800:q0+256]==gq[:(j+1)*256]
        if t not in dma and t not in cpu:continue
        d=t in dma
        if d:
            dj,w,a,m,x=dma[t];assert j==dj-1 and jobs[j]["launch"]<=t<jobs[j]["done"]
        else:w,a,m,x=cpu[t]
        assert a%4==0 and 0<=a<0x4000 and (m>0 if w else m==0)
        expected_ret[t+1]=shakt(a)
        if d:
            k=(0 if 0x1c00<=a<0x1dc0 else 1 if 0x2800<=a<0x29c0 else 2 if 0x2000<=a<0x2400 else 3 if 0x3400<=a<0x34c0 else 4)
            assert (w,m)==((1,15) if k in (2,4) else (0,0))
            g=jobs[j]; q0=0x3800+256*j
            if k==2:
                assert x==gc_ref(j,a)
                corder[j].append((t,a,x));cqtime[j].append(t+1)
            if k==4:
                assert q0<=a<q0+256 and x==gq_ref(a)
                qtime[j].append(t+1)
            if b:
                sj,sk,se,pa,sq=st[t]
                assert (sj,sk,se)==(j+1,k,j+1) and 0<=pa<4
                if k==2:
                    idx=len(corder[j])-1
                    i=(a-0x2000)//4
                    assert pa==idx//64==(i//16//8)*2+(i%16//8) and sq==idx%64
                if k==3:assert sq<24 and a==0x3400+64*(sq//8)+4*(8*(pa%2)+sq%8)
                if k==4:
                    idx=len(qtime[j])-1
                    assert pa==idx//16 and sq==idx%16 and a==q0+16*(8*(idx>>5)+(idx>>1&7))+8*(idx>>4&1)+4*(idx&1)
            else:assert k<=2
            acs[j][(k,a)]+=1;counts[j][k]+=1
        elif 0x3800<=a<0x3a00:
            assert j>=0 and jobs[j]["pack"]<t<jobs[j]["commit"]
            if w:assert not b and jobs[j]["post"]<t<jobs[j]["consume"] and x==gq_ref(a) and m==15
            else:
                assert jobs[j]["consume"]<t<jobs[j]["commit"] and wb[t+1]==0x9c4
                if not pre:assert cr[t+1]==(0x9c4,0,a,gq_ref(a))
                qreads[j].append(a)
        if not w:continue
        if a>=0x1000:
            assert j>=0 and jobs[j]["pack"]<=t<jobs[j]["consume"]
            assert (not d and 0x1c00<=a<0x1dc0 and t<jobs[j]["compute"]) or (d and 0x2000<=a<0x2400) or 0x3800+256*j<=a<0x3900+256*j
        else:
            assert not d and (0xa78<=a<0xac8 or 0xb00<=a<0xd00 or a in (0xffc,0xff8)),(t,hex(a))
        for k in range(4):
            if m>>k&1:
                mem[a+k]=(x>>(8*k))&255
                if a>=0x1000:writes[j][a+k]+=1
    for j,g in enumerate(jobs):
        q0=0x3800+256*j
        assert counts[j]==Counter({0:112,1:224,2:256,**({3:96,4:64} if b else {})})
        expected=Counter({(0,a):1 for a in range(0x1c00,0x1dc0,4)}|{(1,a):2 for a in range(0x2800,0x29c0,4)}|{(2,a):1 for a in range(0x2000,0x2400,4)})
        if b:expected.update({(3,a):2 for a in range(0x3400,0x34c0,4)}|{(4,a):1 for a in range(q0,q0+256,4)})
        assert acs[j]==expected
        assert writes[j]==Counter(a for l,rng in [(0x1c00,448),(0x2000,1024),(q0,256)] for a in range(l,l+rng))
        assert qreads[j]==list(range(q0,q0+256,4))
        cack=[int(t) for t,k in r["ACK"] if int(k)==j+1]
        assert cack==cqtime[j][63::64]
        xab=[list(map(int,z)) for z in r["ABX"] if g["launch"]<=int(z[0])<=g["done"]]
        assert [z[0] for z in xab]==list(range(g["launch"],g["done"]+1))
        assert sum(z[12] for z in xab)==336
        if not pre:
            raw=[(int(t),int(x,16),int(l)) for t,k,x,l in r["RAW_C"] if int(k)==j+1]
            assert len(raw)==256 and [x for t,x,l in raw]==[x for t,a,x in corder[j]] and [l for t,x,l in raw]==[0]*255+[1]
            nd=[int(t) for t,k in r["NDONE"] if int(k)==j+1]
            assert nd==[raw[-1][0]+1]
            if b:
                qa=[int(t) for t,k in r["QACK"] if int(k)==j+1]
                assert qa==qtime[j][15::16] and nd[0]<qa[-1]<g["done"]==qa[-1]+1
        event_notes[j].update(cack=cack)
    assert len(r["RAM"])==4096
    ram={int(a,16):int(x,16) for a,x in r["RAM"]}
    assert len(ram)==4096 and all(ram[a]==u(mem[a:a+4]) for a in range(0,16384,4)) and mem[0x3800:0x3a00]==gq
    assert shakt(0xffc)==CRC and shakt(0xff8)==0
    assert len(r["END_R8"])==1 and cpu[int(r["END_R8"][0][0])]==(1,0xff8,15,0)
    if not b:assert h(mem)=="48cea5d35aab0caad0363639f525e847e9e901b3c0dc943467e336884a7f4ff8"
    if not pre:
        assert len(r["AX"])==len(r["AXS"])==len(r["APB"])
        for (t,pc,w,a,m,x),(s,sp,sw,sa,sm,sx) in zip(r["AX"],r["AXS"],strict=True):
            assert int(t)==int(s)+1 and (pc,w,a,m)==(sp,sw,sa,sm) and (w=="0" or x==sx)
        ax=[(int(t),int(pc,16),int(w),int(a,16),int(m,16),int(x,16)) for t,pc,w,a,m,x in r["AX"]]
        if b:
            assert [(int(t),int(j),int(e),int(p,16),int(q,16)) for t,j,e,p,q in r["SNAP"]]==[
                (g["launch"]+1,j+1,j+1,0x3400,0x3800+256*j) for j,g in enumerate(jobs)]
            for j,g in enumerate(jobs):
                aa=[(t,pc,w,a,m,x) for t,pc,w,a,m,x in ax if g["compute"]<t<g["post"]]
                count=Counter(pc for t,pc,w,a,m,x in aa)
                static={0x752:6,0x7a8:1,0x7b4:1,0x7ee:1,0x802:1,0x812:7,0x81e:1,0x822:1,0x826:1,0x83c:1,
                        0x85e:1,0x866:1,0x874:1,0x888:1,0x88e:1,0x896:1,0x89a:1,0x89e:1}
                if j==0:static[0x7d6]=3
                np=count.pop(0x846)
                assert count==Counter(static) and 0<np<=4096,(j,count,static,np)
                one=lambda pc:next((t,w,a,m,x) for t,p,w,a,m,x in aa if p==pc)
                assert one(0x83c)==(g["launch"],1,0x40002014,15,0x10001)
                assert one(0x896)[1:]==(1,0x40001040,15,1)
                assert one(0x85e)[-1]==1 and one(0x866)[-1]==0xff030404 and one(0x89a)[-1]==0 and one(0x89e)[-1]==0x32a
                assert one(0x7ee)[-1]==(0x11140 if j else 0) and one(0x874)[-1]==((j+1)<<16|0x1140)
                assert one(0x888)[-1]==0x3400 and one(0x88e)[-1]==0x3800+256*j
                polls=[(t,x) for t,pc,w,a,m,x in aa if pc==0x846]
                assert all(x&0x1f==1 for t,x in polls[:-1]) and polls[-1][1]==0x322 and polls[-1][0]>g["done"]
                event_notes[j].update(apb_total=len(aa),poll=np,qack=[int(t) for t,k in r["QACK"] if int(k)==j+1])
            assert not any(a==0x3ffc for w,a,m,x in cpu.values())
            assert not any(0x2000<=a<0x2400 for w,a,m,x in cpu.values())
    result=dict(arm=tag,markers=marks,phases=sums,total=end-begin,jobs=jobs,observed=event_notes,dma=[dict(c) for c in counts],
      APB=len(r["APB"]),ordered_Q_LW=sum(map(len,qreads)),exit=int(r["END_R8"][0][0]),C_Q_hash=f"{CRC:08x}",final_RAM=h(mem))
    if b:result.update(target=27104,target_pass=end-begin<=27104,delta=end-begin-30116)
    return result,r

if __name__=="__main__":
    tag,=sys.argv[1:]
    assert tag in ("A","B")
    path=P(tag)/"run.log"
    result,r=verify(tag,path)
    if tag=="A":check_A_reference(r)
    print(json.dumps(result,indent=2,sort_keys=True))
