#!/usr/bin/env python3
"""Independent byte-oracle checks: each DMA accept/retire with write credit + CPU actual C readback."""
from collections import defaultdict,Counter
from functools import reduce
from pathlib import Path
import hashlib,itertools,json,operator,re,statistics,sys
P=Path(sys.argv[1])
KS=((8,8,64),(8,32,64),(1,10,32),(7,16,73),(16,25,65),(1,1,1),(7,16,74),(1,7,3),(7,1,3))
ARMS=('reference','serial','overlap')
A,B,C=0x1000,0x2000,0x3000
NAMES='t state panel chunk kb rm rn kg hand pop fin re addr rsp rspaddr issue commit dma we byte data keep'.split()
def need(x,msg):
    if not x:raise ValueError(msg)
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hx(r):return int(r,16)
def sx(r):return r if r<128 else r-256
def word(img,a):return int.from_bytes(img[a:a+4],'little')
def coalesce(addrs):return [x for x,_ in itertools.groupby(a&~3 for a in addrs)]

def spec(m,n,k,img):
    vals={C+4*(i*n+j):sum(sx(img[A+i*k+t])*sx(img[B+t*n+j]) for t in range(k))&0xffffffff
          for i in range(m) for j in range(n)}
    ap={};bp={};cp={};keys={}
    for i in range(0,m,8):
        rm=min(8,m-i)
        for j in range(0,n,8):
            rn=min(8,n-j)
            panel=i//8*((n+7)//8)+j//8
            cp[panel]=[C+4*(ii*n+jj) for ii in range(i,i+rm) for jj in range(j,j+rn)]
            for k0 in range(0,k,64):
                rk=min(64,k-k0)
                ck=k0//64
                ap[panel,ck]=[] if j and rm*k<=512 else coalesce(A+ii*k+t for ii in range(i,i+rm) for t in range(k0,k0+rk))
                bp[panel,ck]=coalesce(B+t*n+jj for t in range(k0,k0+rk) for jj in range(j,j+rn))
                for kb in range(0,rk,4):
                    kg=min(4,rk-kb)
                    a=sorted({(ii*rk+kb+t)//4 for ii in range(rm) for t in range(kg)})
                    base=rm*16 if ck and rm*k<=512 else 0
                    masks=[(1<<min(4,kg*rn-bb))-1 for bb in range(0,kg*rn,4)]
                    keys[panel,ck,kb]=(rm,rn,kg,a,base,masks)
    return vals,ap,bp,cp,keys

def check_phase(q,arm,keys):
    lines=(q/'phase.trace').read_text().splitlines()
    start,*body,comp,end=lines
    need(re.fullmatch(r'START \d+',start) and re.fullmatch(r'EXIT \d+',end),'phase markers')
    s0=int(start.split()[1]); e0,nedge=map(int,comp.split()[1:])
    need(comp.startswith('COMPLETE ') and len(body)==nedge==e0-s0 and int(end.split()[1])>e0,'exact launch/complete interval')
    groups=defaultdict(list)
    native_events=[]
    dma=[];gathering=Counter()
    for i,line in enumerate(body):
        z=dict(zip(NAMES,[int(v,16 if k in ('addr','rspaddr','byte','data','keep') else 10)
                         for k,v in zip(NAMES,line.split(),strict=True)],strict=True))
        need(z['t']==i,'edge continuity')
        if 3<=z['state']<=7:
            groups[z['panel'],z['chunk'],z['kb']].append(z)
        if z['dma']:
            dma.append((z['t'],z['we'],z['byte'],z['data'] if z['we'] else None))
        native_events.append(tuple(z[k] for k in NAMES[:10]) + tuple(
            z[k] if z[v] else None for v,k in (('re','addr'),('rsp','rspaddr'),('hand','keep'))) +
            tuple(z[k] for k in ('re','rsp','issue','commit')))
    need(list(groups)==list(keys),'owner/chunk/kgroup schedule')
    for key,(rm,rn,kg,a,base,masks) in keys.items():
        r=groups[key]; col=lambda f:[z for z in r if z[f]]
        f0=[i for i,_ in itertools.groupby(z['state'] for z in r)]
        need(f0==([3,6,7] if arm=='overlap' else [3,4,5,6,7]),'state trajectory')
        need(all((z['rm'],z['rn'],z['kg'])==(rm,rn,kg) for z in r),'group geometry')
        need([x['t'] for x in r]==list(range(r[0]['t'],r[-1]['t']+1)),'group contiguous')
        b0=[z for z in r if z['state']==3 and z['hand']]
        b1=[z for z in r if z['state']==3 and z['pop']]
        need([z['keep'] for z in b0]==masks and len(b1)==len(masks),'B group keeps/count')
        need(all(a['t']+1==b['t'] for a,b in zip(b0,b1,strict=True)) and
             b1[-1]['fin']==1 and sum(x['fin'] for x in b1)==1,'B FIFO pop evidence')
        r0=col('re'); r1=col('rsp')
        need([z['addr'] for z in r0]==[base+i for i in a] and [z['rspaddr'] for z in r1]==a,'A physical read oracle')
        need(all(x['t']+1==y['t'] for x,y in zip(r0,r1,strict=True)),'A fixed response')
        i,ret=col('issue'), col('commit')
        need(len(i)==len(ret)==((rm+1)//2)*((rn+1)//2) and all(x['t']+2==y['t'] for x,y in zip(i,ret,strict=True)),
             'exact Dot4 context count/two-cycle commit')
        ka=r1[-1]['t']; kb=b1[-1]['t']
        need(i[0]['t']==max(ka,kb)+1,'first issue only after both final commits')
        if arm=='overlap':
            need(r0[0]['t']==r[0]['t']+1 and all(z['state']==3 for z in r0+r1),'one prep then native A gather within same group')
        else:
            plan=[z['t'] for z in r if z['state']==4]
            need(plan==[kb+1] and r0[0]['t']==kb+2,'serial comparator')
        gathering['groups']+=1
        gathering['issue']+=len(i)
        gathering['a_reads']+=len(a)
        gathering['a_first' if ka<kb else 'b_first' if kb<ka else 'tie']+=1
        gathering['b_pop_and_a_request']+=len(set(z['t'] for z in b1)&set(z['t'] for z in r0))
        gathering['b_pop_and_a_response']+=len(set(z['t'] for z in b1)&set(z['t'] for z in r1))
    return nedge,dma,dict(gathering),native_events

def check_mem(q,img,vals,ap,bp,cp,dma):
    records=(q/'memory.trace').read_text().splitlines()
    need(records[0]=='LAUNCH' and records[-1].startswith('EXIT '),'one job and one mailbox')
    ab=[]; aval=[];bval=[];c=[];ret_c=[];cpu_reads=[];rdb=[];acks=[]
    debt=None;cpu=None;done=False; all_d=[]
    for ln in records[1:]:
        tag,ts,*v=ln.split(); t=int(ts)
        if tag=='D':
            wr=int(v[0]); addr,val,mask=map(hx,v[1:])
            need(not done and debt is None,'nominal E1 at most one old debt')
            need(mask==(15 if wr else 0),'accepted physical strobes')
            need(addr%4==0 and A<=addr<0x4000,'valid DMA object word')
            if wr:
                need(addr in vals and val==vals[addr],'DMA C data / address')
                c.append(addr)
            else:
                need(addr<C,'nominal DMA only inputs')
                ab.append(addr)
            debt=(t,wr,addr)
            all_d.append((t,wr,addr,val if wr else None))
        elif tag=='R':
            need(debt is not None and t==debt[0]+1,'ordered DMA accepted then retired at next edge')
            val,err,amb=map(hx,v)
            need(err==amb==0,'no successful-case guard/ambiguous response')
            if debt[1]:
                ret_c.append(debt[2])
            else:
                addr=debt[2]
                need(val==word(img,addr),'all observed retired input words exact')
                (aval if addr<B else bval).append(val)
            debt=None
        elif tag=='ACK':
            j=len(acks)
            need(j in cp and ret_c==[i for k in range(j+1) for i in cp[k]],'panel ACK only after every C retirement')
            acks.append(t)
        elif tag=='DONE':
            need(not done and not debt and len(acks)==len(cp),'completion only after retires/ACK')
            done=True
        elif tag=='CPU_D':
            addr=hx(v[0])
            need(done and cpu is None and addr in vals,'ordinary postjob CPU read request')
            cpu=(t,addr)
        elif tag=='CPU_R':
            need(cpu is not None and cpu[0]+1==t,'actual C readback response')
            val=hx(v[0])
            need(val==vals[cpu[1]],'C readback differs from signed oracle')
            rdb.append(val);cpu_reads.append(cpu[1]);cpu=None
        elif tag=='EXIT':
            need(cpu is None and not debt and done,'exit without debts')
        else:raise ValueError(tag)
    need(len(all_d)==len(dma),'matching physical DMA trace length')
    # Passive monitors can run at different phase of the edge counter, but the offset is constant.
    offset={a[0]-b[0] for a,b in zip(all_d,dma,strict=True)}
    need(len(offset)==1 and all(a[1:]==b[1:] for a,b in zip(all_d,dma,strict=True)),'approved DMA trace qualification')
    need(c==ret_c==[i for xs in cp.values() for i in xs] and len(c)==len(vals),'all C exactly once in panel order')
    expect=[i for x in ap for i in ap[x]+bp[x]]
    need(ab==expect,'ordered DMA source stream')
    need(cpu_reads==sorted(vals) and rdb==[vals[x] for x in cpu_reads],'all accepted/retired CPU C readbacks')
    return dict(p0_a=len(aval),p0_b=len(bval),p0_c=len(c),c_cpu_readbacks=len(rdb),ack=len(acks),dma_retired=len(all_d))

results=[]
for shape in KS:
    key='-'.join(map(str,shape))
    img=(P/key/'demo0.bin').read_bytes()
    vals,ap,bp,cp,keys=spec(*shape,img)
    runs={}
    phases={}
    for arm in ARMS:
        p=P/arm/key
        if arm=='overlap' and (P/'reconnected'/key/'run.log').exists():
            p=P/'reconnected'/key
        cyc,dma,g,native=check_phase(p,arm,keys)
        m=check_mem(p,img,vals,ap,bp,cp,dma)
        pin=re.findall(r'^PIN_BITS ([01]{65})$',(p/'run.log').read_text(),re.M)
        xor=reduce(operator.xor,vals.values(),0)
        need(len(pin)==1 and pin[0][:32]=='0'*32 and pin[0][-1]=='1' and int(pin[0][32:64][::-1],2)==xor,
             'exact expected result pin')
        runs[arm]=dict(cycles=cyc,group_counts=g,memory=m,pin=f'{xor:08x}',phase_sha256=h(p/'phase.trace'),mem_sha256=h(p/'memory.trace'))
        phases[arm]=native
    a,b,c=(runs[arm] for arm in ARMS)
    need(a['cycles']==b['cycles'] and a['memory']==b['memory']==c['memory'] and phases['reference']==phases['serial'],
        'serial comparator requires identical clocked phases/event tags')
    need(a['mem_sha256']==b['mem_sha256'],'reference/serial exact qualified memory timing')
    row=dict(shape=shape,arms=runs,reduction=1-c['cycles']/a['cycles'])
    results.append(row);print(json.dumps(row,sort_keys=True,separators=(',',':')))
metric=statistics.median(r['reduction'] for r in results[:5])
wanted=sum(r['arms']['reference']['memory']['p0_c'] for r in results)
print(json.dumps(dict(qualified_shapes=len(results),verified_c_each_arm=wanted,median_original_five=metric,
                      nominal_perf_gates=metric>=.03 and min(r['reduction'] for r in results)>=-.01),sort_keys=True))

