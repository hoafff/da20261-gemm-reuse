#!/usr/bin/env python3
"""Independent scalar mathematical oracle and physical P0 owner/return ledger."""
import hashlib,itertools,json,operator,sys
from collections import Counter
from functools import reduce
from pathlib import Path
OLD=(8,32,64,0x1000,0x2000,0x3000,0x2ffc,0x3400)
FRESH=(7,16,73,0x1800,0x2800,0x3800,0x37fc,0x39c0)
TAGS=set('RST_EDGE RELEASE A R START APB P0 CAND ACK COMP FINISH CUT'.split())
def must(ok,s):
    if not ok:raise ValueError(s)
def sha(data):return hashlib.sha256(data).hexdigest()
def sx(u):return u if u<128 else u-256
def word(image,a):return int.from_bytes(image[a:a+4],'little')
def coalesce(a):return [x for x,_ in itertools.groupby(q&~3 for q in a)]
def oracle(sh,image):
    m,n,k,a,b,c,pre,post=sh
    vals={c+4*(r*n+col):sum(sx(image[a+r*k+t])*sx(image[b+t*n+col]) for t in range(k))&0xffffffff
          for r in range(m) for col in range(n)}
    ins=[];panels=[]
    for i in range(0,m,8):
        rm=min(m-i,8)
        for j in range(0,n,8):
            rn=min(n-j,8)
            for chunk in range(0,k,64):
                kend=min(k,chunk+64)
                if j==0 or rm*k>512:
                    ins+=coalesce(a+r*k+t for r in range(i,i+rm) for t in range(chunk,kend))
                ins+=coalesce(b+t*n+col for t in range(chunk,kend) for col in range(j,j+rn))
            panels.append([c+4*(r*n+col) for r in range(i,i+rm) for col in range(j,j+rn)])
    return vals,ins,panels
def lines(p):
    s=p.read_text().splitlines()
    must(not any('%Error' in x or '%Fatal' in x for x in s),'error markers '+p.name)
    return [x for x in s if x.split() and x.split()[0] in TAGS]
def cycle(s):
    q=s.split()
    return int(q[2] if q[0]=='RELEASE' else q[1])
def epoch(sh,img):
    vals,ins,panels=oracle(sh,img)
    return dict(shape=sh,vals=vals,exp_inputs=ins,panels=panels,arp=[],inp=[],c_accept=[],c_ret=[],acks=[],
                responses=Counter(),scratch=[],cpu_reads=[],cookie=[],mail=[],contests=Counter(),started=False,
                completed=False,done_ack=0,status_ok=0,panel_csr=[],pending=[],candidates=[],cut_debt=None)
def verify(p,img,warm):
    raw=lines(p);hist=[epoch(OLD,img)];st=hist[0];mem=bytearray(img);debt=None;anchor=None;cut=None
    last_open={};p0={};finished=False;resets=[];rel=[]
    for log in raw:
        typ,*q=log.split()
        t=cycle(log)
        if typ=='RST_EDGE':
            must(debt is None,'no debts during reset samples')
            resets.append((t,int(q[1]),int(q[2])))
        elif typ=='RELEASE':
            rel.append((q[0],t,int(q[2].split('=')[1])))
        elif typ=='START':
            must(not st['started'] and not st['completed'] and debt is None,'single unencumbered launch')
            a,b,c=map(lambda x:int(x,16),q[1:4]);m,n,k=map(int,q[4:])
            must((m,n,k,a,b,c)==st['shape'][:6],('wrong descriptors',q))
            must(st['cookie']==[len(hist)-1],'real CPU cookie read before launch')
            st['started']=True;st['start_edge']=t
        elif typ=='A':
            ow,w,addr,v,mask=q[1],int(q[2]),*map(lambda x:int(x,16),q[3:])
            must(debt is None and t not in last_open and addr%4==0 and mask==(15 if w else 0),'exclusive selected P0 acceptance')
            last_open[t]=(ow,w,addr)
            data=0 if w else word(mem,addr)
            debt=(t,ow,w,addr,data)
            if ow=='D':
                must(st['started'] and not st['completed'],'DMA only within launched epoch')
                if w:
                    r=len(st['c_accept']);cx=list(itertools.chain.from_iterable(st['panels']))
                    must(r<len(cx) and cx[r]==addr and v==st['vals'][addr],('signed C data or physical address',addr,v))
                    st['c_accept'].append(addr)
                else:
                    r=len(st['arp'])
                    must(r<len(st['exp_inputs']) and st['exp_inputs'][r]==addr,('ordered exact DMA operand acceptance',addr,r))
                    st['arp'].append(addr)
            else:
                must(ow=='C','known owner')
                if w:
                    if addr==0x3ff0:
                        must(len(hist)==1 and not st['started'] and v==1 and st['cookie']==[0],'exact cookie initialization')
                    else:
                        must(st['completed'] and st['done_ack']==1 and addr in (0xffc,0xff8),'mailbox only after post-completion')
                        expected=0 if addr==0xff8 else reduce(operator.xor,st['vals'].values(),0)
                        must(v==expected,'mailbox corresponds to actual XOR C')
                        st['mail'].append((addr,v))
                elif addr==0x3ff0:
                    must(not st['started'],'cookie precedes start')
                elif 0x3c00<=addr<0x3d00:
                    must(st['started'],'ordinary scratch loads after launch')
                else:
                    must(st['completed'] and st['done_ack']==1 and (addr in st['shape'][6:] or addr in st['vals']),('CPU result/guard after unlock',addr))
            if w:
                mem[addr:addr+4]=v.to_bytes(4,'little')
        elif typ=='R':
            own,read,value=q[1],int(q[2]),int(q[3],16)
            must(debt is not None and (t-1,own,1-read,value)==debt[:3]+debt[4:],('old P0 return owner/value',t,debt,own,read,value))
            _,_,wr,a,_=debt;debt=None
            st['responses'][own+('W' if wr else 'R')]+=1
            if own=='D':
                if wr:st['c_ret'].append(a)
                else:st['inp'].append(a)
            elif not wr:
                if a==0x3ff0:st['cookie'].append(value)
                elif 0x3c00<=a<0x3d00:st['scratch'].append(a)
                else:st['cpu_reads'].append(a)
        elif typ=='P0':
            ow,cpu,dma=q[1],int(q[2],16),int(q[3],16)
            must(t in last_open and last_open[t][0]==ow and 0x3c00<=cpu<0x3d00,'contention winner physical')
            must(last_open[t][2]==(cpu if ow=='C' else dma),'contention accepted winner exact addr')
            st['contests'][ow]+=1;p0[t]=ow
        elif typ=='CAND':
            a,panel,kb,re,rv=int(q[1],16),*map(int,q[2:])
            must(st is hist[0] and st['started'] and not st['completed'] and st['acks'] and len(st['acks'])==1 and
                 panel==1 and kb%4==0 and re+rv>0 and last_open.get(t)==('D',0,a) and
                 0x2000<=a<0x2800 and any(kk<t and v=='C' for kk,v in p0.items()),
                 'real matched warm acceptance + prior DMA wait')
            st['candidates'].append((t,a,panel,kb,re,rv))
        elif typ=='ACK':
            j=int(q[1])
            must(st['started'] and not st['completed'] and j==len(st['acks']) and j<len(st['panels']),'ordered ACK index')
            must(st['c_ret']==list(itertools.chain.from_iterable(st['panels'][:j+1])),'ACK after exact retired C prefix')
            st['acks'].append(t)
        elif typ=='COMP':
            must(st['started'] and not st['completed'] and int(q[1])==len(st['acks'])==len(st['panels']),'one qualified completion')
            must(st['inp']==st['arp']==st['exp_inputs'] and st['c_ret']==st['c_accept']==list(itertools.chain.from_iterable(st['panels'])),'completed all DMA objects')
            must(debt is None or debt[1]=='C','no DMA debt at commit; a new ordinary CPU read is allowed')
            st['completed']=True;st['complete_edge']=t
        elif typ=='APB':
            wr,a,v=int(q[1]),int(q[2],16),int(q[3],16)
            if a==0x1c and not wr:
                must((v&4)==0,'never error polling')
                if v&2:
                    must(st['completed'] and v&1==0,'success only after completion and unlock')
                    st['status_ok']+=1
            if a==0x3c and not wr:st['panel_csr'].append(v)
            if a==0x40:
                if not wr:st['pending'].append(v)
                else:
                    must(st['completed'] and v==1 and st['pending']==[1],'firmware normal ACK of DONE')
                    st['done_ack']+=1
        elif typ=='CUT':
            must(warm and len(hist)==1 and st['started'] and not st['completed'] and st['candidates'][0][0]==t,
                 'exact first preregistered cut at old active candidate')
            must(q[1:]==['1','1','1'] and debt==(t,'D',0,st['candidates'][0][1],word(mem,st['candidates'][0][1])),
                 'physically accepted but unretired prior DMA read at reset')
            st['cut_debt']=debt;debt=None;cut=t
            hist.append(epoch(FRESH,img));st=hist[-1]
        elif typ=='FINISH':
            must(st['completed'] and debt is None and q[1]==f'cut={int(warm)}','exact terminal')
            finished=True
    must(finished and (cut is not None)==warm,'both terminal and specified cut')
    must(hist[0]['contests']['C']>0 and hist[0]['contests']['D']>0 and hist[0]['scratch'],'CPU/DMA contention and real scratch completion')
    must(st['status_ok']==st['done_ack']==1 and st['pending']==[1] and len(st['panel_csr'])==1,'success/IRQ pending/ACK chain')
    csr=st['panel_csr'][0]
    must((csr&31)==((csr>>8)&31)==len(st['panels']),'APB total/committed count')
    lo,hi=st['shape'][6:]
    must(st['cpu_reads']==[lo,*sorted(st['vals']),hi],'all ordered C and pre/post guard returns')
    must([addr for addr,_ in st['mail']]==[0xffc,0xff8],'one result and one exit store')
    if warm:
        a=hist[0];must(len(a['acks'])==1 and len(a['arp'])==len(a['inp'])+1 and
                            a['arp'][:-1]==a['inp'] and not a['cpu_reads'] and a['c_ret']==a['c_accept'],'aborted epoch exact accounting')
        must(rel[1]==('warm',cut+4,(cut+4)*12000+1000),'reset duration and time')
    for kind,u,time in rel:
        # clock's rising edges t arrive at (12*t−6)ns and release is at (12*u+1)ns.
        must(time==12000*u+1000,'exact deassert timing from common clock')
        must([e for e in resets if u-3<=e[0]<=u+2]==[
          (u-3,0,0),(u-2,0,0),(u-1,0,0),(u,0,0),(u+1,1,0),(u+2,1,1)],
          'four sampled reset-low edges, then two synchronized release samples')
    def rep(x):
        m,n,k,a,b,c,pre,post=x['shape']
        return dict(shape=[m,n,k],start=x['start_edge'],complete=x.get('complete_edge'),retired_a=sum(a<=i<a+((m*k+3)//4*4) for i in x['inp']),
             retired_b=sum(b<=i<b+((n*k+3)//4*4) for i in x['inp']),accepted_reads=len(x['arp']),retired_c=len(x['c_ret']),
             accepted_c=len(x['c_accept']),acks=x['acks'],c_readback_count=max(0,len(x['cpu_reads'])-2),guard_readback_count=min(2,len(x['cpu_reads'])),
             p0_contest_wins=x['contests'],cpu_scratch_returns=len(x['scratch']),response_counts=x['responses'],
             mailbox={f'{a:04x}':f'{v:08x}' for a,v in x['mail']},first_candidate=x['candidates'][0] if x['candidates'] else None,
             discarded_debt=list(x['cut_debt'][:4]) if x['cut_debt'] else None)
    return raw,dict(epochs=[rep(x) for x in hist],sha256=sha(('\n'.join(raw)+'\n').encode()),reset_samples=resets,release=rel,cut=cut)
if __name__=='__main__':
    base=Path(sys.argv[1]);img=Path(sys.argv[2]).read_bytes()
    must(sha(img)=='fc90513809d5db6141351f015d4245456718980f95e37467d862924e58ac27f6','exact shared image')
    old=[verify(base/x/'control.log',img,False) for x in ('C','D')]
    must(old[0]==old[1],'C/D independent no-reset control traces differ')
    control=old[0][1]
    cand=control['epochs'][0]['first_candidate']
    must(cand is not None,'no suitable candidate; do not run cut')
    e=cand[0]
    pref=[x for x in old[0][0] if cycle(x)<=e]
    result=dict(control=control,witness=cand, control_through_cut_sha256=sha(('\n'.join(pref)+'\n').encode()))
    if len(sys.argv)==4:
        must(sys.argv[3]=='--include-warm','flag')
        tests=[verify(base/x/'warm.log',img,True) for x in ('C','D')]
        must(tests[0]==tests[1],'C/D warm absolute observed traces differ')
        warm=tests[0];wpre=[x for x in warm[0] if cycle(x)<=e and not x.startswith('CUT ')]
        must(warm[1]['cut']==e and wpre==pref,'warm marker at frozen control edge and exact fully matched prefix')
        result['warm']=warm[1]
    print(json.dumps(result,indent=2,sort_keys=True))
