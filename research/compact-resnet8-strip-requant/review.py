#!/usr/bin/env python3
"""Compare existing M16 strip old/new proofs, never invoke simulator."""
from pathlib import Path as P
from hashlib import sha256
from collections import Counter
import json,re,struct,os
assert __debug__
def H(x):return sha256(x).hexdigest()
R=P(os.environ['STRIP_CUT']).resolve()
oldsetup=(R/'setup.py').read_text()
oldcalc=(R/'audit.py').read_text()
assert H(oldsetup.encode())=='09892e0cbdcf3577ca1c13edbdcc80b043fdde435494ecdf5bcf8b4877106549'
assert H(oldcalc.encode())=='c8590ce9ffd5715784044662eb4e0172b1edb605a97a00f9aee97d856d032439'
baseline=(R/'results.json').read_bytes()
assert H(baseline)=='92a093f9e50e70240f030af84860e5133fd5e50dbaa01fbeb5d48a9dabda218d'
baseline=json.loads(baseline)
ctx={'__name__':'sealed_strip_setup','__file__':str(R/'setup.py')}
exec(compile(oldsetup,'<original sealed signed solver and RAM helpers>','exec'),ctx)
region=oldcalc[oldcalc.index('def calc('):oldcalc.index('def observation_sha(')]
def replace(old,new):
 global region
 assert region.count(old)==1,old
 region=region.replace(old,new)
replace("init=image(key+'.hex');mem=bytearray(init)","init=image(arm_dir/(key+'.hex'));mem=bytearray(init)")
replace("assert [st[i] for i in dots]==[0 if ip else 28*m]*4 and st[hi]==st[lo]==16*m",
        "assert [st[i] for i in dots]==[0 if ip else 28*m]*4 and sum(st[pc] for pc in hi)==16*m and sum(st[pc] for pc in lo)==(16*m if variant=='old' else 0)")
replace(" return dict(M=m,ip=ip,"," snapshots.append((epochs, bytes(mem), wb))\n return dict(M=m,ip=ip,")
exec(compile(region,'<original sealed strip protocol audit allowing new multiplication count>','exec'),ctx)
def info(d):
 b=(d/'firmware.bin').read_bytes()
 names={n:int(pc,16) for pc,_,n in (l.split() for l in (d/'firmware.nm').read_text().splitlines())}
 marks={k:names['strip_'+k] for k in ['begin','pack','compute','post','consume','commit','end']}
 for pc in marks.values():assert b[pc:pc+2]==b'\1\0'
 ops={}
 for l in (d/'firmware.dump').read_text().splitlines():
  m=re.match(r'\s*([a-f0-9]+):\s+([a-f0-9]{4}(?:[a-f0-9]{4})?)\s+(.+)',l)
  if m:
   p,w,op=m.groups();p=int(p,16);a=bytes.fromhex(w)[::-1]
   assert a==b[p:p+len(a)] and p not in ops
   ops[p]=(int(w,16),op)
 dots=[p for p,(w,_) in ops.items() if names['cpu8']<=p<names['quantize8'] and w&0xfe00707f==0x08004033]
 mul=lambda fn:[p for p,(w,_) in ops.items() if names['quantize8']<=p<names['consume8'] and w&0xfe00707f==fn]
 return (b,names,marks,dots,mul(0x02001033),mul(0x02000033)),ops
allout={}; allobs={}
for v in ('old','new'):
 d=P(v);x,ops=info(d)
 b,n,syms,dots,hi,lo=x
 ctx.update(variant=v,arm_dir=d,firmware=lambda:x)
 assert dots==[0x746,0x74a,0x74e,0x752] and len(hi)==1 and len(lo)==(1 if v=='old' else 0)
 quant=[(pc,ins) for pc,(w,ins) in ops.items() if n['quantize8']<=pc<n['consume8']]
 sb=[pc for pc,i in quant if i.startswith('sb\t')];assert len(sb)==1
 lh=[pc for pc,(w,i) in ops.items() if n['consume8']<=pc<n['store_at_text_boundary'] and i.startswith('lbu\t')];assert len(lh)==1
 q_end=[pc for pc,i in quant if i.startswith('bne\t')];assert len(q_end)==1
 for a in ('CPU','D1'):
  name=f'M16-{a}'; assert (d/(name+'.stderr')).read_bytes()==b''
  raw=(d/(name+'.log')).read_bytes()
  lines=raw.decode().splitlines()
  sem=H(('\n'.join(sorted(l for l in lines if not l.startswith('- ')))+'\n').encode())
  if v=='old':
   assert sem==baseline[name]['observations_sha256']
  ctx['snapshots']=[]
  r=ctx['calc'](name,lines)
  if v=='old':
   for k in r:assert r[k]==baseline[name][k],(k,r[k],baseline[name][k])
  ep,mem,wb=ctx['snapshots'][0]
  wbmap=dict(wb)
  assert len(wbmap)==len(wb) and all(pc in ops for _,pc in wb)
  jobs=[]; same={}; prev={}
  for e in ep:
   pack,compute,post,consume,commit=[e[k] for k in ('pack','compute','post','consume','commit')]
   qbase=0x3800+16*e['offs']
   qs=[(t,w,a,mask,v) for t,w,a,mask,v in e['p0'] if qbase<=a<qbase+256 and w]
   qr=[(t,w,a,mask,v) for t,w,a,mask,v in e['p0'] if qbase<=a<qbase+256 and not w]
   assert len(qs)==len(qr)==256 and max(t for t,*_ in qs)<min(t for t,*_ in qr)
   assert [(a,mask,wbmap[t+1]) for t,w,a,mask,v in qs]==[(qbase+4*(i//4),1<<(i%4),sb[0]) for i in range(256)]
   assert [(a,mask,wbmap[t+1]) for t,w,a,mask,v in qr]==[(qbase+4*(i//4),0,lh[0]) for i in range(256)]
   qin=[(t,pc) for t,pc in wb if post<t<=consume and n['quantize8']<=pc<n['consume8']]
   qi=[t for t,pc in qin if pc==q_end[0]]
   qspan=[]
   for t,pc in qin:
    if pc==n['quantize8']:
     begin=t
    if pc==0x7b6:
     qstart=t
     qspan.append(qstart)
   qq=[b-a for base in range(2) for a,b in zip([qspan[base]]+qi[128*base:128*(base+1)],qi[128*base:128*(base+1)])]
   assert len(qq)==256
   lb=[t for t,pc in wb if consume<t<=commit and pc==lh[0]]
   hb=[b-a for j in range(2) for a,b in zip(lb[j*128:(j+1)*128],lb[j*128+1:(j+1)*128])]
   assert len(qspan)==2 and len(hb)==254
   counts=lambda x,y:sum(x<t<=y for t,p in wb)
   jobs.append(dict(markers=[pack,compute,post,consume,commit],requant_inner_dt=dict(Counter(qq)),
                    consumer_inner_LBU_dt=dict(Counter(hb)),
                    wb_quant=counts(post,consume),wb_consume=counts(consume,commit)))
   same[len(jobs)]=(
    tuple([(t-l,pc) for t,pc in wb if l<t<=h] for l,h in [(pack,compute),(post,consume),(consume,commit)]),
    tuple([(t-l,w,q,m,z if w else 0) for t,w,q,m,z in e['p0'] if l<t<=h] for l,h in [(pack,compute),(post,consume),(consume,commit)]))
   if a=='D1':
    l=e['launch']
    prev[len(jobs)]=(tuple((t-l,*v) for t,*v in e['req']),tuple((t-l,*v) for t,*v in e['ret']),
                   tuple((t-l,*v) for t,*v in e['apb']),tuple((t-l,*v) for t,*v in e['abx']),
                   tuple(t-l for t in e['ack']))
  allobs[(v,a)]=(mem,same,prev)
  r.update(D1_hardware_nominal=(a=='D1'),WB_arithmetic_mulh=512,WB_arithmetic_mul=512 if v=='old' else 0,
           SB_PC=hex(sb[0]),LBU_PC=hex(lh[0]),requant_mulh_pc=[hex(p) for p in hi],
           requant_mul_pc=[hex(p) for p in lo],binary_bytes=len(b),BSS_range=[hex(n['__bss_start']),hex(n['__bss_end'])],
           observations=jobs,observations_sha256=sem)
  allout[f'{v}/{a}']=r
for v in ('old','new'):
 a,b=allobs[(v,'CPU')],allobs[(v,'D1')]
 for i in (1,2):
  # Pack entry can include stack traffic specific to path. Requant and consumer
  # must align separately, with dedicated phase-local WB/P0 comparison.
  for axis in (0,1):
   for phase in (1,2):
    assert a[1][i][axis][phase]==b[1][i][axis][phase]
assert allobs[('old','D1')][2]==allobs[('new','D1')][2]
for a in ('CPU','D1'):
 x,y=allobs[('old',a)],allobs[('new',a)]
 assert x[0][0xf80:]==y[0][0xf80:]
 for i in (1,2):
  assert x[1][i][0][0]==y[1][i][0][0] and x[1][i][1][0]==y[1][i][1][0]
 o,n=allout['old/'+a],allout['new/'+a]
 for k in ('pack','compute','dot4'):
  assert o['sum'][k]==n['sum'][k]
 assert o['inter_group_and_tail']==n['inter_group_and_tail']
 assert o['sum']['quant']-n['sum']['quant']==4096 and o['sum']['consume']-n['sum']['consume']==1028
 assert o['total']-n['total']==5124
f0,_=info(P('old'));f1,_=info(P('new'))
so,sn=f0[1],f1[1]
o=f0[0][so['consume8']:so['store_at_text_boundary']]
n=f1[0][sn['consume8']:sn['store_at_text_boundary']]
assert o==n and len(o)==26
output=dict(scope='4 M16 strip Chelsea old/new CPU/D1, same tile/consumer/ABI. No simulation in this audit.',
   consume8_same_machine_code=True,consume8_PC=[hex(so['consume8']),hex(sn['consume8'])],
   consume8_sha256=H(o),results=allout)
assert json.loads(json.dumps(output))==json.loads(P(__file__).with_name('results.json').read_text()),'Timing or functional replay differs'
print('PASS four M16 strip requant A/B traces, exact source-aware oracle and normalized observations')
