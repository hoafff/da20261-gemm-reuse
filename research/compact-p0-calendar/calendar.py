#!/usr/bin/env python3
"""Read-only, event-level resource model. Synthetic tests are not RTL measurements."""
import argparse, collections, hashlib, itertools, json
from pathlib import Path

A,B,C = 0x1000,0x2000,0x3000
def div(x,y): return (x+y-1)//y
def w(a): return a & ~3

def frames(m,n,k,ms=0,base=(A,B,C)):
    """Original V4 descriptors whose row zero is global ms."""
    abase,bbase,cbase = base
    F=[]; G=[]
    for i in range(ms,ms+m,8):
        rm=min(8,ms+m-i)
        for j in range(0,n,8):
            rn=min(8,n-j); panel_last = i+rm==ms+m and j+rn==n
            p=(i-ms)//8*div(n,8)+j//8
            for t in range(0,k,64):
                rk=min(64,k-t)
                a_frame = j==0 or rm*k>512
                if a_frame:
                    F.append(('A', rk, [abase+ii*k+tt for ii in range(i,i+rm) for tt in range(t,t+rk)]))
                F.append(('B', rn, [bbase+tt*n+jj for tt in range(t,t+rk) for jj in range(j,j+rn)]))
                for kb in range(0,rk,4):
                    kg=min(4,rk-kb); lastg=kb+kg==rk
                    words=len({(x*rk+kb+q)//4 for x in range(rm) for q in range(kg)})
                    G.append(dict(aw=div(rm*rk,4) if a_frame and kb==0 else 0,bw=div(rn*kg,4),R=words,
                                  I=div(rm,2)*div(rn,2),panel=p,kb=kb,p_last=lastg and t+rk==k,
                                  c_last=lastg,tg=panel_last,
                                  outs=[cbase+4*(ii*n+jj) for ii in range(i,i+rm) for jj in range(j,j+rn)]))
    return F,G

def counts(shape,parts):
    m,n,k=shape
    assert m==sum(parts)
    assert A+4*div(m*k,4)<=B and B+4*div(k*n,4)<=C and C+4*m*n<=0x4000
    z=collections.Counter(); start=0; covered=[]
    for p in parts:
        assert 1<=p<=32 and (A+start*k)%8==0 and (C+4*start*n)%8==0
        # At internal row boundaries the declared rounded A object must not
        # meet the next A tile. 8-byte aligned bases imply exact boundary.
        assert start+p==m or ((start+p)*k)%8==0
        F,G=frames(p,n,k,start)
        for kind,_,bs in F:
            # Monotone row-major iteration in each frame. A new frame resets
            # the one-word cache, so this is NOT a set across job/frame edges.
            z[kind] += sum(1 for _ in itertools.groupby(map(w,bs)))
        for g in G:
            z['a_put']+=g['aw']; z['a_get']+=g['R']; z['b_native']+=g['bw']; z['dot4_issue']+=g['I']
            if g['p_last']:
                covered.extend(g['outs'])
                z['C']+=len(g['outs'])
    # Increment start at the end of every descriptor's frame list.
        start+=p
    assert sorted(covered)==list(range(C,C+4*m*n,4))
    return z

class Reader:
    def __init__(self,fs):
        self.fs=fs; self.f=0; self.i=0; self.lane=0
        self.state='OFF'; self.wait=False; self.tag=None; self.cache=False
        self.pack_last=False
    def comb(self,ir,pr):
        if self.state in ('OFF','END','CREDIT'): return None,False,False
        kind,cols,aa=self.fs[self.f]
        end=self.i==len(aa)
        addr=None if end else w(aa[self.i]); hit=not end and self.cache and self.tag==addr
        valid=self.state=='EMIT'
        prefetch=valid and ir and not end and not self.wait and not hit
        want=addr if ((self.state=='GATHER' and not self.wait and not hit) or prefetch) else None
        fast=not end and self.lane==0 and aa[self.i]%4==0 and cols-self.i%cols>=4
        gathering=(4 if fast and (hit or (pr and self.wait)) else 1 if hit else 0) if self.state=='GATHER' else 0
        return (kind,want) if want is not None else None, valid,gathering
    def edge(self,ir,pr,chosen,inc,t):
        if t==1:
            self.state='CREDIT'
            return
        if chosen is not None:
            self.wait=True; self.tag=chosen[1]; self.cache=False
        if pr:
            assert self.wait
            self.wait=False
            if inc!=4: self.cache=True
        if self.state=='CREDIT' and ir:
            self.i=0;self.lane=0;self.cache=False;self.state='GATHER'
        elif self.state=='GATHER' and inc:
            self.i+=inc;self.lane+=inc
            if self.lane==4 or self.i==len(self.fs[self.f][2]): self.state='EMIT'
        elif self.state=='EMIT' and ir:
            self.lane=0
            if self.i==len(self.fs[self.f][2]):
                self.f+=1
                self.state='CREDIT' if self.f<len(self.fs) else 'END'
            else: self.state='GATHER'

class Core:
    def __init__(self,gs,over):
        self.gs=gs; self.over=over; self.idx=0; self.phase='IDLE'
        self.input=0;self.accept=0;self.written=0
        self.prep=False;self.left=0;self.rsp=False;self.afin=False;self.bfin=False
        self.issue=0;self.ret=0;self.pack=0
        self.out=collections.deque()
    def select(self):
        g=self.gs[self.idx]
        self.phase='A' if g['aw'] else 'B'
        self.prep=False;self.left=0;self.rsp=False;self.afin=False;self.bfin=False
        self.issue=0
    def comb(self,slot,com):
        g=self.gs[self.idx]; state=self.phase
        load=state=='A' or (state=='B' and not self.bfin)
        can_pop=load and self.input>0
        fw=g['aw'] if state=='A' else g['bw']
        ir=load and self.accept<fw and (self.input<2 or can_pop)
        last=can_pop and self.written+1==fw
        req=((state=='READ') or (state=='B' and self.prep)) and self.left>0
        end_response=self.rsp and self.left==0
        o=self.out[0] if self.out and slot is None and self.out[0][0]==com else None
        pk=state=='PACK' and (len(self.out)<8 or o is not None)
        return ir,can_pop,last,req,end_response,o,pk
    def edge(self,t,v,signals,z):
        ir,pop,last,req,e_rsp,o,pk=signals
        s=self.phase; g=self.gs[self.idx]
        if o is not None: self.out.popleft()
        self.input+=int(v and ir)-int(pop)
        assert 0<=self.input<=2
        if v and ir: self.accept+=1
        if pop: self.written+=1
        if last:
            assert self.input==0 and self.accept==self.written
            self.accept=self.written=0
        if req: self.left-=1; z['a_get']+=1
        self.rsp=req
        if t==1:
            self.phase='CLEAR'
        elif s in ('CLEAR','RESERVE'):
            self.select()
        elif s=='A':
            if pop: z['a_put']+=1
            if last: self.phase='B'
        elif s=='B':
            if pop: z['b_native']+=1
            if not self.over:
                if last: self.phase='PLAN'
            else:
                if last: self.bfin=True
                if not self.prep:
                    self.prep=True;self.left=g['R']
                if e_rsp: self.afin=True
                if self.afin and self.bfin: self.phase='ISSUE'
        elif s=='PLAN':
            self.left=g['R'];self.phase='READ'
        elif s=='READ' and e_rsp:
            self.phase='ISSUE'
        elif s=='ISSUE':
            self.issue+=1;z['dot4_issue']+=1
            if self.issue==g['I']: self.phase='RETIRE'; self.ret=2
        elif s=='RETIRE':
            self.ret-=1
            if self.ret==0:
                if g['p_last']:
                    self.phase='PACK';self.pack=0
                else:
                    self.idx+=1
                    if g['c_last']: self.phase='RESERVE'
                    else: self.select()
        elif s=='PACK' and pk:
            last_o=self.pack+1==len(g['outs'])
            self.out.append((g['panel'],g['outs'][self.pack],last_o,last_o and g['tg']))
            self.pack+=1
            if last_o:
                if g['tg']: self.phase='WAIT'
                else: self.idx+=1;self.phase='CLEAR'
        elif s=='WAIT' and o is not None and o[-1]:
            self.phase='DONE'
        elif s=='DONE':
            self.phase='IDLE'
        assert len(self.out)<=8

class CPU:
    """Release one finite program; request i+1 follows actual retire(i)+gap.
    Same absolute release/retired workload in every arm, not a recorded ready mask.
    """
    def __init__(self,start=10**99,number=0,gap=0):
        self.ready=start; self.number=number; self.gap=gap
        self.accepted=0; self.ret=0; self.finish=0
        self.collisions=0; self.denied=0; self.consec=0; self.maxdenied=0
    def try_issue(self,t,prev,allowed):
        return allowed and self.accepted==self.ret and self.ret<self.number and t>=self.ready and prev!='CPU'
    def sample(self,t,prev,own,eligible,deligible):
        if prev=='CPU':
            self.ret+=1;self.finish=t;self.ready=t+self.gap+1
        if own=='CPU': self.accepted+=1
        if eligible and deligible: self.collisions+=1
        if eligible and own!='CPU':
            self.denied+=1; self.consec+=1;self.maxdenied=max(self.maxdenied,self.consec)
        else: self.consec=0
        assert 0<=self.accepted-self.ret<=1

def one(shape,over=True,part=None,row=0,o=0,cpu=None,initial_turn_dma=False):
    m,n,k=shape;p=m if part is None else part
    R=Reader(frames(p,n,k,row)[0]); H=Core(frames(p,n,k,row)[1],over)
    z=collections.Counter(); actual=[]; acks=[]; sl=None; pending=False; committed=0
    held=None; prev=None; prev_kind=None; turn=initial_turn_dma
    cpu=CPU() if cpu is None else cpu
    for t in range(50000):
        sr,sp,slast,req,rend,out,push=H.comb(sl,committed)
        pr=prev=='DMA' and prev_kind in ('A','B')
        pw=prev=='DMA' and prev_kind=='C'
        rd,v,inc=R.comb(sr,pr)
        cr=cpu.try_issue(o+t,prev,True)
        wants=held if held is not None else (('C',sl[1]) if sl is not None and not pending else rd)
        dm=wants is not None # old successful DMA retire supplies E1 credit
        go='DMA' if dm and (not cr or turn) else ('CPU' if cr else None)
        cpu.sample(o+t,prev,go,cr,dm)
        if pw:
            assert pending and sl is not None
            if sl[2]: committed+=1;acks.append(t)
            sl=None;pending=False
        if H.phase=='IDLE' and t>3 and R.state=='END' and not H.out and sl is None and held is None:
            assert go!='DMA'
            return t,z,actual,acks,turn if go is None else go=='CPU'
        chosen=wants if held is None else None
        if chosen is not None and chosen[0]=='C': pending=True
        if out is not None:
            assert sl is None
            sl=out
        if go=='DMA':
            actual.append((t,*wants)); z[wants[0]]+=1
        R.edge(sr,pr,chosen if chosen is not None and chosen[0]!='C' else None,inc,t)
        H.edge(t,v,(sr,sp,slast,req,rend,out,push),z)
        if go is not None: turn=go=='CPU'
        held=wants if dm and go!='DMA' else None
        prev,prev_kind=go,wants[0] if go=='DMA' else None
    raise AssertionError('bounded nominal calendar did not terminate')

def trace_replay(p):
    rows=(p/'phase.trace').read_text().splitlines()
    m,n,k=map(int,p.name.split('-')); s=int(rows[0].split()[1]); measured=int(rows[-2].split()[2])
    image=(p.parent.parent/p.name/'demo0.bin').read_bytes()
    assert len(image)==16384
    sx=lambda b:b if b<128 else b-256
    expected={C+4*(i*n+j):sum(sx(image[A+i*k+t])*sx(image[B+t*n+j])
                for t in range(k))&0xffffffff for i in range(m) for j in range(n)}
    event=[]
    for text in rows[1:-2]:
        a=text.split()
        assert len(a)==22
        if a[17]=='1':
            addr=int(a[19],16)
            kind='C' if a[18]=='1' else 'A' if A<=addr<B else 'B'
            if kind=='C': assert expected.pop(addr)==int(a[20],16),(p.name,addr)
            event.append((int(a[0]),kind,addr))
    assert not expected
    ack=[int(l.split()[1])-s for l in (p/'memory.trace').read_text().splitlines() if l.startswith('ACK ')]
    return measured,event,ack

def audit(base):
    print('ARCHIVE vs independent event model (archived traces are measured; only legal job window)')
    for p in sorted(x for x in base.iterdir() if x.is_dir() and (x/'phase.trace').exists()):
        sh=tuple(map(int,p.name.split('-'))); m,me,ma=trace_replay(p)
        t,z,e,acks,_=one(sh)
        assert z==counts(sh,(sh[0],)), (sh,z,counts(sh,(sh[0],)))
        assert [(a,b) for _,a,b in me]==[(a,b) for _,a,b in e], (sh,'word order')
        assert (m,me,ma)==(t,e,acks), (sh,m,t,[(a,b) for a,b in zip(me,e) if a!=b][:3],ma,acks)
        print(sh,t,len(e),len(acks),'exact P0 order+edges, ACKs, complete')

# Selection frozen before any scan. 48 edges/descriptor primary; 16/96
# cost sensitivity only. No result-dependent search over placements, seeds
# or schedules. Exact among legal cuts in existing dense layout.
SHAPES=((7,10,76),(8,10,76),(12,10,76),(8,16,64),(1,12,64))
PROFILES={'early':(250,128,4),'late':(1450,128,4)}
BILLS=(48,16,96)

def parts_for(sh):
    m,n,k=sh
    cuts=[r for r in range(1,m) if r*k%8==0 and 4*r*n%8==0]
    for mask in range(1<<len(cuts)):
        aa=[0,*[r for i,r in enumerate(cuts) if mask>>i&1],m]
        yield tuple(b-a for a,b in zip(aa,aa[1:]))

def multi(sh,parts,bill,cpu):
    o=0;turn=False;row=0; agg=collections.Counter()
    for p in parts:
        # Same MCU executes/configures this descriptor before launching.
        # It cannot offer scratch operations during these billed edges;
        # an already accepted operation still retires at the next edge.
        for _ in range(bill):
            prev='CPU' if cpu.accepted!=cpu.ret else None
            cpu.sample(o,prev,None,False,False)
            o+=1
        t,z,_,_,turn=one(sh,True,p,row,o,cpu,turn)
        row+=p;agg.update(z)
        # t is the COMPLETE edge relative to this descriptor launch.
        o+=t+1
    assert agg==counts(sh,parts)
    job_done=o-1
    # CPU program has a fixed amount of work even if GEMM ended first.
    while cpu.ret<cpu.number:
        assert o<100000
        prev='CPU' if cpu.accepted!=cpu.ret else None
        cr=cpu.try_issue(o,prev,True)
        cpu.sample(o,prev,'CPU' if cr else None,cr,False)
        o+=1
    assert cpu.maxdenied<=1
    return (job_done,cpu.finish,cpu.denied,cpu.collisions)

def exhaustive():
    print('MODEL ONLY, primary bill 48 and sensitivity 16/96; synthetic retire-paced CPU, no measured speedup')
    print('M,N,K | legal row partitions | null A/B/C | min prospective static calendar')
    for sh in SHAPES:
        null=(sh[0],)
        plans=sorted(set(parts_for(sh)))
        bas=counts(sh,null)
        print('SHAPE',sh,'PLAN_COUNT',len(plans),'NULL_TRAFFIC',dict(bas))
        # Explicit alternatives/counterexamples chosen before result:
        for p in ((6,6),(4,8),(6,2),(4,4),(4,3),(6,1)):
            if p in plans: print('LEGAL_TRAFFIC',p,dict(counts(sh,p)))
        for bill in BILLS:
            M={p:{k:multi(sh,p,bill,CPU(*v)) for k,v in PROFILES.items()} for p in plans}
            def allowed(p,k): return M[p][k][1]<=M[null][k][1]
            def order(p,k): return (M[p][k][0],len(p),p)
            common=[p for p in plans if all(allowed(p,k) for k in PROFILES)]
            static=min(common,key=lambda p:(sum(M[p][k][0] for k in PROFILES),len(p),p))
            best={k:min((p for p in plans if allowed(p,k)),key=lambda p:order(p,k))
                       for k in PROFILES}
            oracle={k:M[best[k]][k] for k in PROFILES}
            headroom=sum(M[static][k][0]-oracle[k][0] for k in PROFILES)
            print('CAL',bill,'N_STATIC',len(common),'NULL',M[null],
                  'STATIC',static,M[static],'ORACLE',best,oracle,'HEADROOM_SUM_EDGES',headroom)
    assert counts((32,32,128),(32,))['C']==1024
    print('16KiB ceiling: [0,1000) FW, [1000,2000) A, [2000,3000) B, [3000,4000) C all full; no advertised scratch.')

def warm_control(path):
    """Independent read-only replay of owner, credit, and contested RR markers."""
    a={};r={}; cont={}; launch=None;complete=None
    for l in path.read_text().splitlines():
        x=l.split()
        if not x: continue
        if x[0]=='START': launch=int(x[1])
        if x[0]=='COMP': complete=int(x[1])
        if x[0]=='A':
            t=int(x[1]); assert t not in a; a[t]=(x[2],int(x[3]),int(x[4],16))
        if x[0]=='R':
            t=int(x[1]); assert t not in r; r[t]=(x[2],int(x[3]))
        if x[0]=='P0':
            t=int(x[1]); assert t not in cont; cont[t]=x[2]
    assert launch is not None;turn=False
    for t,(own,wr,addr) in sorted(a.items()):
        assert r[t+1]==(own,1-wr)
        assert not(own=='C' and a.get(t-1,('',))[0]=='C')
        if t in cont: assert launch<=t and own==cont[t]==('D' if turn else 'C')
        turn=own=='C'
    assert len(a)==len(r)
    print('ARCHIVE OBSERVED cold control only:',launch,complete,len(a),
          'exclusive grants/next-edge owners, RR contests',dict(collections.Counter(cont.values())))
    print('No observed CPU ready-mask was reused to produce alternate calendars.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--overlap-archive',type=Path);p.add_argument('--control-log',type=Path)
    p.add_argument('--model-plans',action='store_true'); args=p.parse_args()
    if args.overlap_archive: audit(args.overlap_archive)
    if args.control_log: warm_control(args.control_log)
    if args.model_plans: exhaustive()
