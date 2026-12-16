"""Unchanged T0 assertions/replay plus held-out pad and paired dynamic thresholds."""
import json,sys
from hashlib import sha256
from pathlib import Path as P
from collections import Counter
from audit_contract import verify
def audit(tag):
    res,r=verify(tag,P(tag)/'run.log')
    maps=json.loads(P('oracle-position.json').read_text())
    ga=bytes.fromhex(P('oracle-A.hex').read_text())
    c={int(t):(int(w),int(a,16),int(m,16),int(v,16)) for t,w,a,m,v in r['CPU']}
    cr={int(t):(int(pc,16),int(w),int(a,16),int(v,16)) for t,pc,w,a,v in r['CPRET']}
    wb={int(t):int(pc,16) for t,pc in r['WB']}
    packed=[]
    for i,g in enumerate(res['jobs']):
        v=maps[i];assert len(v)==448
        want=[]
        for ix,ofs in enumerate(v):
            if ofs is not None:want.append((0x6ce,0,0x1000+(ofs&~3),0,None))
            a=0x1c00+ix
            want.append((0x6e6 if ix%28==27 else 0x6d2,1,a&~3,1<<(a&3),ga[448*i+ix]))
        got=[]
        for t in sorted(c):
            if not g['pack']<t<g['compute']:continue
            w,a,m,d=c[t];pc,ww,aa,ret=cr[t+1]
            assert (w,a)==(ww,aa) and wb[t+1]==pc
            if 0x6a2<=pc<0x6fc:
                lane=(m.bit_length()-1) if w else None
                got.append((pc,w,a,m,((d>>(8*lane))&255) if w else None))
            else:
                assert a<0x1000 and pc not in (0x6ce,0x6d2,0x6e6)
        assert got==want,(i,len(got),len(want),next(((a,b) for a,b in zip(got,want) if a!=b),None))
        read_cpu_C=[];read_cpu_P=[];write_cpu_Q=[]
        for t in sorted(c):
            if not g['post']<t<g['consume']:continue
            w,a,m,d=c[t]
            if 0x2000<=a<0x2400: assert not w;read_cpu_C.append(a)
            if 0x3400<=a<0x34c0: assert not w;read_cpu_P.append(a)
            if 0x3800<=a<0x3a00: assert w and m==15;write_cpu_Q.append(a)
        if tag=='A':
            assert sorted(read_cpu_C)==list(range(0x2000,0x2400,4))
            assert sorted(read_cpu_P)==list(range(0x3400,0x34c0,4))
            assert sorted(write_cpu_Q)==list(range(0x3800+i*256,0x3900+i*256,4))
        else:assert not(read_cpu_C or read_cpu_P or write_cpu_Q)
        packed.append(dict(x_loads=sum(x is not None for x in v),a_writes=len(v),spatial_pad=sum(x is None and j%28!=27 for j,x in enumerate(v)),
                      k_tail=16,CPU_C_reads=len(read_cpu_C),CPU_P_reads=len(read_cpu_P),CPU_Q_writes=len(write_cpu_Q)))
    if tag=='A':
        # Same non-poll legacy control operations as the T0 recording, no trace needed.
        normal=[(pc,w,a,m,d) for _,pc,w,a,m,d in r['AX'] if int(pc,16)!=0x4f2]
        raw=json.dumps(normal,separators=(',',':')).encode()
        assert len(normal)==44 and sha256(raw).hexdigest()=='148d2e9ab8c16236c9ec100a83d978c658a953f90ffb25806e07a63bfa5b51b7'
        polls=[sum(g['launch']<int(t)<g['post'] and int(pc,16)==0x4f2 for t,pc,*_ in r['AX']) for g in res['jobs']]
        assert all(0<n<=4096 for n in polls)
    res['exact_pack_and_cpu_epilogue']=packed
    return res,r
def describe(j):
    return [dict(setup=g['launch']-g['compute'],launch_to_done=g['done']-g['launch'],
                 done_to_post=g['post']-g['done']) for g in j]
def rel(r,g,left,right):
    l,u=g[left],g[right]
    return {k:[[int(t)-l,*v] for t,*v in r[k] if l<int(t)<=u]
            for k in ('WB','SP','CPU','CPRET')}
if __name__=='__main__':
    if sys.argv[1:] in (['A'],['B']):
        a,_=audit(sys.argv[1])
    else:
        assert sys.argv[1:]==['pair']
        A,ra=audit('A');B,rb=audit('B')
        for i,(aa,bb) in enumerate(zip(A['jobs'],B['jobs'],strict=True)):
            for l,r in (('pack','compute'),('consume','commit')):
                ha,hb=rel(ra,aa,l,r),rel(rb,bb,l,r)
                for k in ha:assert ha[k]==hb[k],(i,l,k,len(ha[k]),len(hb[k]))
        for k in ('pack','consume','tail'):assert A['phases'][k]==B['phases'][k]
        x,y=A['total'],B['total']
        a=dict(A=A,B=B,compute_split={'A':describe(A['jobs']),'B':describe(B['jobs'])},
               threshold=y<=9*x//10,threshold_cycles=9*x//10,threshold_margin=9*x//10-y,
               saving=x-y,reduction_pct=100*(x-y)/x,acceleration=x/y,
               scope='One boot per arm; preloaded Coffee, Conv0 y0/y1 x8..23, same M=N16 K27->28. No cold timing, arbitrary shape/model, PPA, or signoff claim')
    print(json.dumps(a,indent=2,sort_keys=True))
