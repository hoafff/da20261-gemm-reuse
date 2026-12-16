#!/usr/bin/env python3
"""Audit the frozen byte/word strip, no simulator invocation."""
from pathlib import Path as P
from hashlib import sha256
from collections import Counter
import json,re,struct,os
assert __debug__
H=lambda b:sha256(b).hexdigest()
R=P(os.environ['STRIP_CUT']).resolve()
RQ=P(os.environ['REQUANT_CUT']).resolve()
oldsetup=(R/'setup.py').read_text()
oldcalc=(R/'audit.py').read_text()
assert H(oldsetup.encode())=='09892e0cbdcf3577ca1c13edbdcc80b043fdde435494ecdf5bcf8b4877106549'
assert H(oldcalc.encode())=='c8590ce9ffd5715784044662eb4e0172b1edb605a97a00f9aee97d856d032439'
ctx={'__name__':'original_strip','__file__':str(R/'setup.py')}
exec(compile(oldsetup,'<reference signed A/C and TFLite Q helpers>','exec'),ctx)
region=oldcalc[oldcalc.index('def calc('):oldcalc.index('def observation_sha(')]
def replace(old,new):
 global region
 assert region.count(old)==1,(old,region.count(old))
 region=region.replace(old,new)
replace("init=image(key+'.hex');mem=bytearray(init)","init=image(arm_dir/(key+'.hex'));mem=bytearray(init)")
replace("[q0+4*(i//4) for i in range(16*m)]",
        "([q0+4*(i//4) for i in range(16*m)] if variant=='byte' else list(range(q0,q0+16*m,4)))")
replace("assert [st[i] for i in dots]==[0 if ip else 28*m]*4 and st[hi]==st[lo]==16*m",
        "assert [st[i] for i in dots]==[0 if ip else 28*m]*4 and st[hi]==16*m and not lo")
replace(" return dict(M=m,ip=ip,"," snapshots.append((epochs, bytes(mem), wb, ga, gc, gq))\n return dict(M=m,ip=ip,")
exec(compile(region,'<signed/ownership/replay checker with word- or byte-order read contract>','exec'),ctx)
baseline=RQ/'results.json'
assert H(baseline.read_bytes())=='d20a273af59ccad97d516cfca44db67f8e93b106679dfb093f0777248d927a67'
rq=json.loads(baseline.read_bytes())
def decode(d):
 b=(d/'firmware.bin').read_bytes()
 n={n:int(t,16) for t,_,n in (ln.split() for ln in (d/'firmware.nm').read_text().splitlines())}
 marks={k:n['strip_'+k] for k in ['begin','pack','compute','post','consume','commit','end']}
 assert n['quantize8']==0x7a4 and n['consume8']==0x9c0
 assert n['main.desc']==0xa40 and n['__bss_start']==0xa78 and n['__bss_end']==0xac8
 ops={}
 for l in (d/'firmware.dump').read_text().splitlines():
  mm=re.match(r'\s*([a-f0-9]+):\s+([a-f0-9]{4}(?:[a-f0-9]{4})?)\s+(.+)',l)
  if mm:
   pc,w,m=mm.groups();pc=int(pc,16);c=bytes.fromhex(w)[::-1]
   assert pc not in ops and b[pc:pc+len(c)]==c
   ops[pc]=(int(w,16),m.split()[0],m)
 assert all(ops[p][0]==1 for p in marks.values())
 dots=[p for p,(w,_,_) in ops.items() if n['cpu8']<=p<n['quantize8'] and w&0xfe00707f==0x08004033]
 hi=[p for p,(w,_,_) in ops.items() if n['quantize8']<=p<n['consume8'] and w&0xfe00707f==0x02001033]
 lo=[p for p,(w,_,_) in ops.items() if n['quantize8']<=p<n['consume8'] and w&0xfe00707f==0x02000033]
 assert len(dots)==4 and len(hi)==1 and not lo
 return (b,n,marks,dots,hi[0],lo),ops
bc,bo=decode(P('byte'));pc,po=decode(P('packed'))
assert bc[1]==pc[1] and bc[0][:0x7a4]==pc[0][:0x7a4] and bc[0][0xa30:]==pc[0][0xa30:]
out={}; obs={}
for v,(x,ops) in [('byte',(bc,bo)),('packed',(pc,po))]:
 d=P(v)
 ctx.update(variant=v,arm_dir=d,firmware=lambda:x)
 isword=v=='packed'
 sb=0x82e if isword else 0x814
 lb=0x9c4
 assert ops[sb][1]==('sw' if isword else 'sb') and ops[lb][1]==('lw' if isword else 'lbu')
 n=x[1]
 for a in ('CPU','D1'):
  name=f'M16-{a}'; raw=(d/(name+'.log')).read_bytes()
  assert not (d/(name+'.stderr')).read_bytes()
  lines=raw.decode().splitlines()
  ctx['snapshots']=[]
  r=ctx['calc'](name,lines)
  if v=='byte':
   b=rq['results']['new/'+a]
   for k in ('sum','total','epochs','checksum','begin','end','exit','wb'):
    assert r[k]==b[k],(k,r[k],b[k])
  es,rmem,wb,ga,gc,gq=ctx['snapshots'][0]
  wd={t:op for t,op in wb};st=Counter(p for t,p in wb)
  assert all(p in ops for p in wd.values())
  assert st[x[4]]==512 and st[sb]==st[lb]==(128 if isword else 512)
  cooked=bytearray()
  normal={};io={}
  tracked=[]
  def port(e,l,h):
   z=[(t-l,w,a,m,d if w else 0) for t,w,a,m,d in e['p0'] if l<t<=h]
   return z,[(t-l,op) for t,op in wb if l<t<=h]
  for number,e in enumerate(es):
   a0=0x3800+number*256
   last=a0+256
   pack,compute,post,con,commit=[e[k] for k in ('pack','compute','post','consume','commit')]
   qsb=[(t,w,a,m,data) for t,w,a,m,data in e['p0'] if a0<=a<last and w]
   qlb=[(t,w,a,m,data) for t,w,a,m,data in e['p0'] if a0<=a<last and not w]
   assert max(t for t,*z in qsb)<min(t for t,*z in qlb)
   assert all(post<t<con and wd[t+1]==sb for t,*z in qsb)
   assert all(con<t<commit and wd[t+1]==lb for t,*z in qlb)
   assert [p for t,w,p,m,v0 in qlb]==([a0+4*(i//4) for i in range(256)] if not isword else list(range(a0,last,4)))
   if isword:
    assert [(p,m) for t,w,p,m,v0 in qsb]==[(p,15) for p in range(a0,last,4)]
    cooks=b''.join(struct.pack('<I',data) for t,w,a,m,data in qsb)
   else:
    assert [(p,m) for t,w,p,m,v0 in qsb]==[(a0+4*(i//4),1<<(i%4)) for i in range(256)]
    cooks=bytes(data>>(8*(i%4))&255 for i,(t,w,a,m,data) in enumerate(qsb))
   assert cooks==gq[256*number:256*(number+1)] and cooks==rmem[a0:last]
   cooked.extend(cooks)
   # 4 × 256 identical raw C and per-channel parameters in the same order and no extra SRAM in consumer.
   pinputs=[(p,w,m) for t,w,p,m,z in e['p0'] if post<t<=con and p>=0x1000 and p<0x3800]
   assert pinputs==[(p,0,0) for s in range(2) for i in range(128) for p in [0x2000+512*s+4*i,0x3400+4*(i&15),0x3440+4*(i&15),0x3480+4*(i&15)]]
   spills=[(t,w,a,m,z) for t,w,a,m,z in e['p0'] if post<t<=con and a<0x1000]
   if isword:
    assert len(spills)==4 and [wd[t+1] for t,*_ in spills]==[0x7a6,0x83a,0x7a6,0x83a]
    assert [(w,m) for t,w,a,m,z in spills]==[(1,15),(0,0)]*2
    assert all(0xb00<=a<=0xd00 for t,w,a,m,z in spills)
   else:assert not spills
   ticks=[t for t,p in wb if con<t<commit and p==lb]
   step=32 if isword else 128
   load_intervals=[b-a for j in range(2) for a,b in zip(ticks[j*step:(j+1)*step],ticks[j*step+1:(j+1)*step])]
   br=0x836 if isword else 0x81a
   qends=[t for t,p in wb if post<t<con and p==br]
   qv=[b-a for j in range(2) for a,b in zip(qends[j*128:(j+1)*128],qends[j*128+1:(j+1)*128])]
   phaseq=[(t,w,a,m,z) for t,w,a,m,z in e['p0'] if post<t<=con]
   phaseh=[(t,w,a,m,z) for t,w,a,m,z in e['p0'] if con<t<=commit]
   assert phaseh==qlb and len(phaseq)==1024+len(qsb)+len(spills)
   normal[number]=(port(e,pack,compute),port(e,compute,post))
   if name.endswith('D1'):
    l=e['launch']
    io[number]=tuple(tuple((t-l,*z) for t,*z in e[key]) for key in ('req','ret','apb','abx'))+(tuple(k-l for k in e['ack']),)
   tracked.append(dict(markers=[pack,compute,post,con,commit],quant_cpu_read=sum(1-w for t,w,a,m,z in phaseq),quant_cpu_write=sum(w for t,w,a,m,z in phaseq),
      consumer_cpu_read=len(phaseh),stack_reads=sum(1-w for t,w,a,m,z in spills),stack_writes=sum(w for t,w,a,m,z in spills),
      q_stores=len(qsb),q_loads=len(qlb),quant_wb=sum(post<t<=con for t,p in wb),consume_wb=sum(con<t<=commit for t,p in wb),
      q_loop_WB_gap=dict(Counter(qv)),read_loop_WB_gap=dict(Counter(load_intervals))))
  h=lambda data:__import__('functools').reduce(lambda s,b:(33*s+b)&0xffffffff,data,0)
  assert cooked==gq and h(cooked)==0x29873398
  assert cooked[0]!=cooked[1] or any(x!=y for x,y in zip(cooked,cooked[1:]))
  mutant=bytearray(cooked);mutant[5]^=1;assert h(mutant)!=h(cooked)
  j=next(i for i,r0 in enumerate(cooked[:-1]) if r0!=cooked[i+1])
  mutant=bytearray(cooked);mutant[j],mutant[j+1]=mutant[j+1],mutant[j];assert h(mutant)!=h(cooked)
  normalized=H(('\n'.join(sorted(x for x in lines if not x.startswith('- ')))+'\n').encode())
  r.update(observations_sha256=normalized,segments_detail=tracked,WB_arithmetic_mulh=512,WB_arithmetic_mul=0,
           Q_store_PC=hex(sb),Q_load_PC=hex(lb),Q_bytes=H(cooked),same_word_RV32=isword)
  out[(v,a)]=r
  obs[(v,a)]=(rmem,normal,io)
for a in ('CPU','D1'):
 x,y=obs[('byte',a)],obs[('packed',a)]
 assert x[0][0xf80:]==y[0][0xf80:] and x[1:]==y[1:]
 b,p=out[('byte',a)],out[('packed',a)]
 assert b['inter_group_and_tail']==p['inter_group_and_tail'] and b['sum']['pack']==p['sum']['pack'] and b['sum']['compute']==p['sum']['compute']
 assert b['total']-p['total']==2904
 assert b['sum']['quant']-p['sum']['quant']==2136 and b['sum']['consume']-p['sum']['consume']==768
 assert sum(q['quant_cpu_read']+q['quant_cpu_write']+q['consumer_cpu_read'] for q in b['segments_detail'])==3072
 assert sum(q['quant_cpu_read']+q['quant_cpu_write']+q['consumer_cpu_read'] for q in p['segments_detail'])==2312
result=dict(prereg='d7e62435e4e1bdd570017d2ebd829c96f0dd0c736a6d80bcddd9da578b802305',
            scope='Four nominal M16 strip boots with matched epilogue entry/caller addresses; read-only replay',
            results={'/'.join(k):v for k,v in out.items()})
assert json.loads(json.dumps(result))==json.loads(P(__file__).with_name('results.json').read_text()),'Trace or measurement drifted'
print('PASS signed model, Q byte/word widths and values, 4,096 RAM words, guards, phase/dma/APB and normalized observations')
