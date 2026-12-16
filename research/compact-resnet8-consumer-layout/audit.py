from control import *
import json
for f,s in PINS.items():assert H(D(f))==s,f
ctx={'__name__':'sealed_setup','__file__':str(R/'setup.py')}
exec(compile(D(R/'setup.py'),'<sealed oracle and helpers>','exec'),ctx)
region=(R/'audit.py').read_text()
region=region[region.index('def calc('):region.index('def observation_sha(')]
def change(old,new):
 global region
 assert region.count(old)==1,old
 region=region.replace(old,new)
change("init=image(key+'.hex');mem=bytearray(init)","init=image(arm_dir/(key+'.hex'));mem=bytearray(init)")
change("st[hi]==st[lo]==16*m","st[hi]==16*m and st[lo]==0")
change(" return dict(M=m,ip=ip,"," snapshots.append((epochs, bytes(mem), wb))\n return dict(M=m,ip=ip,")
exec(compile(region,'<sealed strip checker with controlled one-MULH transform>','exec'),ctx)

base=image(E/'new/M16-D1.hex')
sy,imgs=splice(base)
syms={k:sy['strip_'+k] for k in ('begin','pack','compute','post','consume','commit','end')}
results={};norms={};arith={}
for key,target in EXPECT.items():
 arm=P(key);assert not D(arm/'M16-D1.stderr')
 initial=image(arm/'M16-D1.hex');assert initial==imgs[key]
 b=initial[:0x94a];n=sy
 mh=[i for i in range(sy['quantize8'],0x820,2) if U(b[i:i+4])&0xfe00707f==0x02001033]
 ml=[i for i in range(sy['quantize8'],0x820,2) if U(b[i:i+4])&0xfe00707f==0x02000033]
 assert mh==[0x7ea] and ml==[]
 stuff=(b,n,syms,[0x746,0x74a,0x74e,0x752],0x7ea,-1)
 ctx.update(firmware=lambda:stuff,arm_dir=arm,snapshots=[])
 raw=D(arm/'M16-D1.log')
 got=ctx['calc']('M16-D1',raw.decode().splitlines())
 eps,mem,wb=ctx['snapshots'][0]
 assert mem[:0x87c]==initial[:0x87c] and mem[0x900:0x94a]==initial[0x900:0x94a] and mem[0x2800:0x3400]==base[0x2800:0x3400]
 seq=[(t,pc) for t,pc in wb if 0x820<=pc<0x848]
 assert all(target<=pc<target+26 for t,pc in seq) and not any(0x848<=p<0xb00 for _,p in wb)
 off=[0]+[4,8,12,14,16,18]*128+[22,24]
 assert [pc-target for t,pc in seq]==off*4
 phase=[];norm=[];nr=[];calls=[];hist=Counter();wrmap=dict(wb)
 for ep in eps:
  at=[ep[k] for k in ('pack','compute','post','consume','commit')]
  q0=0x3800+16*ep['offs']
  qr=[(t,a,mask) for t,w,a,mask,_ in ep['p0'] if at[3]<=t<at[4] and not w and q0<=a<q0+256]
  assert [(a,mask,wrmap[t+1]) for t,a,mask in qr]==[(q0+4*(i//4),0,target+4) for i in range(256)]
  phase.append([b-a for a,b in zip(at,at[1:])])
  for lo,hi in zip(at[:3],at[1:4]):
   norm.append(([(t-lo,pc) for t,pc in wb if lo<t<=hi],[(t-lo,w,a,k,z if w else 0) for t,w,a,k,z in ep['p0'] if lo<t<=hi]))
  launch=ep['launch']
  for name in ('req','ret','abx','apb'):nr.append([(t-launch,*v) for t,*v in ep[name]])
  ix0=[i for i,(t,pc) in enumerate(wb) if at[3]<=t<at[4] and pc==target]
  assert len(ix0)==2
  for i in ix0:
   j=i+len(off)-1
   assert wb[i-2][1]==0x654 and wb[i-1][1]==0x658 and wb[j][1]==target+24 and wb[j+1][1]==0x65c
   assert [pc-target for _,pc in wb[i:j+1]]==off
   calls.append((wb[i][0]-wb[i-1][0],wb[j][0]-wb[i][0],wb[j+1][0]-wb[j][0]))
   lub=[t for t,pc in wb[i:j+1] if pc==target+4]
   hist.update(y-x for x,y in zip(lub,lub[1:]))
 norms[key]=norm,nr
 results[key]=dict(target=hex(target),caller_JALR=hex(U(b[0x658:0x65c])),summary=got,calls=calls,lbu_dt=hist,phase_by_group=phase,observations_sha256=H(('\n'.join(sorted(r for r in raw.decode().splitlines() if not r.startswith('- ')))+'\n').encode()))
 arith[key]=mem[0x3800:0x3a00]
assert arith['pc820']==arith['pc82e']
p=results['pc820']['summary'];q=results['pc82e']['summary']
old=json.loads(D(EP/'results.json'))['results']['old/D1']['sum']['consume']
new=json.loads(D(EP/'results.json'))['results']['new/D1']['sum']['consume']
diff=q['sum']['consume']-p['sum']['consume']
got=dict(prior_original_mixed_change_consumer_delta=old-new,controlled_consumer_delta=diff,controlled_full_window_delta=q['total']-p['total'],nonconsumer_normalized_exact=norms['pc820']==norms['pc82e'],results=results)
assert json.loads(json.dumps(got))==json.loads(D(CUT/'results.json'))
print('PASS: same-oracle two-boot layout control, declared PC/call/deltas and no unrelated timing differences')
