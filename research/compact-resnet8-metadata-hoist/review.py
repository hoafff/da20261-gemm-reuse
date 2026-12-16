#!/usr/bin/env python3
"""Offline checks against exact published strip oracle/E1 observer; no boots."""
from collections import Counter
from pathlib import Path as P
from itertools import groupby
from functools import reduce
import os,sys,json,struct
from prepare import *
S=P(os.environ['STRIP_CUT']).resolve()
x=lock(S/'setup.py','09892e0cbdcf3577ca1c13edbdcc80b043fdde435494ecdf5bcf8b4877106549').decode()
t=lock(S/'audit.py','c8590ce9ffd5715784044662eb4e0172b1edb605a97a00f9aee97d856d032439').decode()
ctx={'__name__':'closed_reference','__file__':str(S/'setup.py')}
exec(compile(x,'<published strip disjoint gold/tflite check>','exec'),ctx)
src=t[t.index('def calc('):t.index('def observation_sha(')]
def splice(a,b):
 global src
 assert src.count(a)==1,a
 src=src.replace(a,b)
splice("init=image(key+'.hex');mem=bytearray(init)","init=image(gdir/(key+'.hex'));mem=bytearray(init)")
splice("==list(range(C,C+64*m,4))","==C_order()")
splice("[q0+4*(i//4) for i in range(16*m)]","list(range(q0,q0+16*m,4))")
splice("st[hi]==st[lo]==16*m","sum(st[i] for i in hi)==16*m and not lo")
splice(" return dict(M=m,ip=ip,"," snapshots.append((epochs, bytes(mem), wb, ga, gc, gq))\n return dict(M=m,ip=ip,")
exec(compile(src,'<valid independent sign and downstream port checks with frozen hoist order>','exec'),ctx)
a,b=checks()
pinned=json.loads(P(__file__).with_name('results.json').read_bytes())
def group_addr(g):
 return [0x2000+4*(r*16+j) for r in range(16) for j in range(g,g+4)]
ch_order=[a for g in range(0,16,4) for a in group_addr(g)]
def req_order(hoist, job):
 q=0x3800+256*job
 if not hoist:
  return [(w,p) for i in range(256)
   for w,p in ([(0,0x2000+4*i)]+[(0,k+4*(i&15)) for k in (0x3400,0x3440,0x3480)]+
               ([(1,q+(i&~3))] if i%4==3 else []))]
 return [(0,0xf8c)] + [(w,p) for g in range(0,16,4)
  for w,p in ([(0,k+4*j) for k in (0x3400,0x3440,0x3480) for j in range(g,g+4)]+
              [(w,p) for r in range(16) for w,p in
               [(0,0x2000+4*(r*16+j)) for j in range(g,g+4)]+[(1,q+r*16+g)]])]
def analyze(tag,fw,backend,trace_path):
 h=tag=='hoist'; op=fw['op']; n=fw['n']
 ctx.update(gdir=P(tag),C_order=lambda:ch_order if h else list(range(0x2000,0x2400,4)),
            firmware=lambda:(fw['b'],n,MARKS,fw['dots'],fw['hi'],[]),snapshots=[])
 raw=P(trace_path).read_bytes()
 lines=raw.decode().splitlines()
 captured=[t for t in lines if not t.startswith('- ')]
 assert H(('\n'.join(captured)+'\n').encode())==pinned['arms'][tag+'/'+backend]['observation_sha_ordered']
 r=ctx['calc']('M16-'+backend,lines)
 ep,mem,wb,ga,gc,gq=ctx['snapshots'][0]
 assert r['ip']==(backend=='D1')
 wd=dict(wb)
 next_retired={t:pc1 for (t,pc),(t1,pc1) in zip(wb,wb[1:])}
 assert all(pc in op and pc not in (n['trap_entry'], n['fw_trap']) for _,pc in wb)
 assert all(next_retired[t]==0x7a4 for t,pc in wb if pc==0x63c)
 intervals={}; norm={}; counts=Counter()
 for j,e in enumerate(ep):
  lenQ=256;q0=0x3800+j*lenQ
  pk,cp,post,con,commit=(e[k] for k in ('pack','compute','post','consume','commit'))
  qb=[ev for ev in e['p0'] if q0<=ev[2]<q0+lenQ]
  assert len(qb)==128
  p0=[z for z in e['p0'] if post<z[0]<con]
  qsw=[z for z in qb if z[1]]
  qlw=[z for z in qb if not z[1]]
  assert len(qsw)==len(qlw)==64 and all(post<t<con and wd[t+1]==fw['store'] and m==15 for t,w,p,m,d in qsw)
  assert [(p,m) for t,w,p,m,d in qlw]==[(p,0) for p in range(q0,q0+lenQ,4)]
  assert all(con<t<commit and wd[t+1]==0x9c4 for t,w,p,m,d in qlw)
  assert [z for z in e['p0'] if con<z[0]<commit]==qlw
  assert qb==qsw+qlw and not any(0x3800<=p<0x3a00 and not(q0<=p<q0+lenQ) for t,w,p,m,d in e['p0'])
  numeric=gq[lenQ*j:lenQ*(j+1)]
  assert all(struct.pack('<I',d)==numeric[p-q0:p-q0+4] for t,w,p,m,d in qsw)
  # No true Q consumer, IRQ, or second client observes intermediate order.
  call=[t for t,p in wb if post<t<con and p==0x63c]
  ret=[t for t,p in wb if post<t<con and p==fw['ret']]
  assert len(call)==len(ret)==2 and post<call[0]<ret[0]<call[1]<ret[1]<con
  assert all(next_retired[t]==0x640 for t in ret)
  assert all(call[0]<t<ret[0] or not h and call[1]<t<ret[1] for t,*_ in qsw)
  assert not any(call[1]<t<ret[1] and 0x1000<=p<0x3a00 for t,w,p,m,d in p0) if h else True
  hcall=[t for t,p in wb if con<t<commit and p==0x658]
  assert len(hcall)==2 and all(next_retired[t]==0x9c0 for t in hcall)
  nonstack=[(w,p) for t,w,p,m,d in p0 if not 0xb00<=p<0xd00]
  assert nonstack==req_order(h,j),(tag,j,len(nonstack),len(req_order(h,j)))
  st=[z for z in p0 if 0xb00<=z[2]<0xd00]
  assert all((w,m) in ((0,0),(1,15)) and op[wd[t+1]][1]==('sw' if w else 'lw') and '(sp)' in op[wd[t+1]][2] for t,w,p,m,d in st)
  savepc=(set(range(0x7a6,0x7c0,2))|set(range(0x94a,0x964,2))) if h else {0x7a6,0x83a}
  stc=Counter(('save_' if wd[t+1] in savepc else 'other_frame_')+('writes' if w else 'reads') for t,w,p,m,d in st)
  nP=sum(0x3400<=p<0x34c0 and not w for w,p in nonstack)
  nC=sum(0x2000<=p<0x2400 and not w for w,p in nonstack)
  nmode=sum(p==0xf8c and not w for w,p in nonstack)
  assert (nP,nC,nmode)==((48 if h else 768),256,(1 if h else 0))
  assert sum(1 for t,p in wb if post<t<con and p in fw['hi'])==256
  cts=Counter(dict(metadata=nP,raw_C_reads=nC,mode_reads=nmode,Q_writes=64,Q_reads=64,quant_P0=len(p0)))
  cts.update(stc);counts.update(cts)
  intervals[j]=dict(markers=[pk,cp,post,con,commit],calls=call,returns=ret,
                    retire_per_call=[sum(l<t<=rr for t,p in wb) for l,rr in zip(call,ret)],
                    quant_wb=sum(post<t<=con for t,p in wb),**cts)
  def phase(l,u):
   p0=[(t-l,w,p,m,d if w else 0) for t,w,p,m,d in e['p0'] if l<t<=u]
   return p0,[(t-l,p) for t,p in wb if l<t<=u]
  if backend=='D1':
   l=e['launch']
   io=tuple(tuple((t-l,*z) for t,*z in e[k]) for k in ('req','ret','apb','abx'))+(tuple(t-l for t in e['ack']),)
  else:
   assert not any(e[k] for k in ('req','ret','apb','abx','ack'))
   io=()
  qwb=[(t-post,pc) for t,pc in wb if post<t<=con]
  # Compare same variant across backends: frame addresses/masks/ticks, not saved-register values.
  qpc=[(t-post,w,p,m,z if w and q0<=p<q0+lenQ else 0) for t,w,p,m,z in p0]
  norm[j]=(phase(pk,cp),phase(cp,post),phase(con,commit),io,(qwb,qpc))
 assert counts['metadata']==(96 if h else 1536) and counts['raw_C_reads']==512 and counts['Q_writes']==counts['Q_reads']==128
 h33=reduce(lambda s,v:(33*s+v)&0xffffffff,mem[0x3800:0x3a00],0)
 assert h33==0x29873398 and mem[0x3800:0x3a00]==gq
 return dict(**r,quant_and_Q_P0=dict(counts),detail=intervals),norm,mem

def run(cases):
 obs={}
 for group,backend in cases:
  fw=a if group=='base' else b; p=P(group); name='M16-'+backend
  lock(p/(name+'.hex'),HEX[group,backend])
  assert not (p/(name+'.stderr')).read_bytes()
  r,n,m=analyze(group,fw,backend,p/(name+'.log'))
  baseline=pinned['arms'][group+'/'+backend]['summary']
  for k,x in baseline.items():
   assert json.loads(json.dumps(r[k]))==x,(group,backend,k)
  obs[group,backend]=(r,n,m)
 return obs

if __name__=='__main__':
 if sys.argv[1:]==['--cpu-base-only']:
  run([('base','CPU')]); print('PASS historical 59,028-cycle CPU control')
 else:
  assert not sys.argv[1:]
  both=[(v,k) for k in ('D1','CPU') for v in ('base','hoist')]
  z=run(both)
  for k in ('D1','CPU'):
   ra,na,ma=z['base',k]; rb,nb,mb=z['hoist',k]
   assert ma[0xf80:]==mb[0xf80:]
   assert ra['total']-rb['total']==10534 and ra['sum']['quant']-rb['sum']['quant']==10534
   assert all(na[i][:4]==nb[i][:4] for i in na)
  for v in ('base','hoist'):
   cpu,nc,_=z[v,'CPU']; d1,nd,_=z[v,'D1']
   assert cpu['total']-d1['total']==18378
   assert cpu['quant_and_Q_P0']==d1['quant_and_Q_P0']
   assert all(nc[i][2]==nd[i][2] and nc[i][4]==nd[i][4] for i in nc)
   x=unpack((P(v)/'M16-CPU.hex').read_bytes()); y=unpack((P(v)/'M16-D1.hex').read_bytes())
   assert [i for i,(p,q) in enumerate(zip(x,y)) if p!=q]==[0xf8c]
  print('PASS all four ordered observations, signed C before reuse, Q write/read/order/hash, guards, actual phase timings and matched CPU/D1')
