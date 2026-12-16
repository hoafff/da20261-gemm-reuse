from setup import *


def calc(key, lines):
 mode=ARM[key];m=8<<(mode>>1);ng=32//m;ip=not(mode&1)
 b,n,syms,dots,hi,lo=firmware()
 pc_to_phase={value:k for k,value in syms.items()}
 init=image(key+'.hex');mem=bytearray(init)
 old=image(REF/'chelsea-gemm.hex')
 assert mem[0x1000:]==old[0x1000:] and mem[:len(b)]==b and mem[0xf8c]==mode
 assert mem[len(b):0xf80]==bytes([165])*(0xf80-len(b)) and mem[0xf80:0x1000]==bytes([0])*12+bytes([mode])+bytes([0])*115
 ga,gc,gq=oracle(mem)
 phases_expected=['begin']+['pack','compute','post','consume','commit']*ng+['end']
 markers=[]; ends=[]; wb=[]; epochs=[]; ram={}; rst=[]; sp=[]; seen_p0=set(); profile=[]; payload=[]; exits=[]; pending=None
 last=0; active=False; e=None
 for line in lines:
  head,*v=line.split()
  if head=='-':continue
  if head=='PROFILE':profile.append(int(v[0]));continue
  if head=='RESET':rst.append(tuple(map(int,v)));continue
  if head=='RAM':
   a,x=map(lambda x:int(x,16),v);assert a not in ram and not a%4 and 0<=a<0x4000
   ram[a]=x;continue
  t=int(v[0]);assert t>=last;last=t
  if head=='END_R8':ends.append(t);continue
  if head=='WB':
   pc=int(v[1],16);wb.append((t,pc))
   if pc in pc_to_phase:
    ph=pc_to_phase[pc]
    assert len(markers)<len(phases_expected) and ph==phases_expected[len(markers)], (ph,markers[-3:])
    markers.append(ph)
    if ph=='begin':begin=t
    elif ph=='end':end=t
    elif ph=='pack':
     e=dict(pack=t,idx=len(epochs)+1,offs=len(epochs)*m,p0=[],apb=[],req=[],ret=[],ack=[],abx=[],wrret=[],writes=Counter())
     epochs.append(e)
    else:
     assert e and ph not in e
     e[ph]=t
     off=e['offs']
     if ph=='compute':
      assert mem[A:A+28*m]==ga[28*off:28*(off+m)] and all(e['writes'][a]==1 for a in range(A,A+28*m))
     if ph=='post':
      assert mem[C:C+64*m]==gc[64*off:64*(off+m)] and all(e['writes'][a]==1 for a in range(C,C+64*m))
      assert (not active) and (not ip or (e['launch']<e['desc']<e['done']<t and pending is None))
     if ph=='consume':
      assert mem[Q+16*off:Q+16*(off+m)]==gq[16*off:16*(off+m)]
      assert all(e['writes'][a]==1 for a in range(Q+16*off,Q+16*(off+m)))
     if ph=='commit':assert not active and pending is None and mem[Q:Q+16*(off+m)]==gq[:16*(off+m)]
   continue
  if head=='SP':sp.append(int(v[1],16));continue
  if head in ('LAUNCH','DESC','ACK','DONE'):
   assert ip and e and int(v[1])==e['idx'] and 'compute' in e and 'post' not in e
   if head=='LAUNCH':assert not active and pending is None and not e['req'] and 'launch' not in e;active=True;e['launch']=t
   if head=='DESC':
    assert active and 'desc' not in e and t==e['launch']+1 and v[2:]==[str(m),'16','28','00001c00','00002800','00002000']
    e['desc']=t
   if head=='ACK':
    assert active and (pending is None or pending[:2]==(t,0)) and len(e['wrret'])==64*(len(e['ack'])+1) and t==e['wrret'][-1]
    e['ack'].append(t)
   if head=='DONE':assert active and pending is None and len(e['ack'])==m//4;active=False;e['done']=t
   continue
  if head=='ABX':
   assert ip and e and 'compute' in e and 'post' not in e and len(v)==14
   e['abx'].append(tuple(map(int,v)));continue
  if head=='APB':
   assert ip and e and 'compute' in e and 'post' not in e and v[3]=='0' and v[1] in ('0','1')
   e['apb'].append((t,int(v[1]),int(v[2],16)-0x40001000));continue
  if head=='RET':
   assert ip and e and e['idx']==int(v[1]) and pending is not None and active
   t0,wr,a,x=pending;pending=None
   assert t==t0+1 and int(v[2])==wr and int(v[3],16)==a
   val=int(v[4],16)
   if wr:e['wrret'].append(t)
   else:assert val==x
   e['ret'].append((t,wr,a,val));continue
  assert head in ('CPU','REQ'),head
  dma=head=='REQ';wr=int(v[-4]);a,mask,x=[int(z,16) for z in v[-3:]]
  assert a%4==0 and 0<=a<0x4000 and t not in seen_p0
  seen_p0.add(t)
  assert (wr==0 and mask==0) or (wr==1 and 0<mask<=15)
  if dma:
   assert ip and active and pending is None and e and e['idx']==int(v[1]) and 'desc' in e
   pending=t,wr,a,U(mem[a:a+4])
   e['req'].append((t,wr,a,mask,x))
   if wr:
    assert C<=a<C+64*m and mask==15 and x==U(gc[64*e['offs']+a-C:64*e['offs']+a-C+4])
    i=(a-C)//4;assert (i//16//8)*2+(i%16//8)==len(e['ack'])
   else:assert A<=a<A+28*m or B<=a<B+448
  elif e:
   e['p0'].append((t,wr,a,mask,x))
   if ip and active:assert not any(q<=a<q+k for q,k in ((A,28*m),(C,64*m),(B,448)))
  if not wr:continue
  if a>=0x1000:
   assert e and 'commit' not in e
   off=e['offs']
   if A<=a<A+28*m:assert not dma and 'compute' not in e
   elif C<=a<C+64*m:assert dma==ip and 'compute' in e and 'post' not in e
   else:assert not dma and Q+16*off<=a<Q+16*(off+m) and 'post' in e and 'consume' not in e
  else:
   assert not dma and (n['__bss_start']<=a<n['__bss_end'] or 0xb00<=a<0xd00 or a in (0xffc,0xff8)), (t,hex(a),mask)
  for j in range(4):
   if mask>>j&1:
    mem[a+j]=x>>(8*j)&255
    if a>=0x1000:e['writes'][a+j]+=1
  if a==0xffc:payload.append((t,mask,x))
  if a==0xff8:exits.append((t,mask,x))
 assert markers==phases_expected and len(epochs)==ng
 assert profile==[1] and rst==[(6000+12000*i,int(i>=4),int(i>=6),min(i+1,4)) for i in range(7)]
 assert len(ends)==1 and exits==[(ends[0],15,0)] and len(payload)==1 and payload[0][1:]==(15,CHECK)
 assert epochs[-1]['commit']<payload[0][0]<end<ends[0] and begin<=epochs[0]['pack']
 assert len(ram)==4096 and all(U(mem[i:i+4])==ram[i] for i in range(0,0x4000,4))
 assert not active and pending is None and mem[Q:Q+512]==gq
 assert mem[B:B+448]==old[B:B+448] and mem[B:B+4]==old[B:B+4]
 assert all(t<u for (t,_),(u,_) in zip(wb,wb[1:])) and min(sp)>=0xb00 and sp[:2]==[0x1000,0xd00]
 aggregate=Counter(); stats=[]
 for ep in epochs:
  off=ep['offs']; q0=Q+16*off
  p0=ep['p0']
  pack,comp,post,cns,commit=[ep[k] for k in ('pack','compute','post','consume','commit')]
  times=[pack,comp,post,cns,commit]
  assert all(i<j for i,j in zip(times,times[1:]))
  assert ep['writes']==Counter(a for r,k in [(A,28*m),(C,64*m),(q0,16*m)] for a in range(r,r+k))
  assert [a for t,w,a,*_ in p0 if post<=t<cns and not w and C<=a<C+64*m]==list(range(C,C+64*m,4))
  assert [a for t,w,a,*_ in p0 if cns<=t<commit and not w and q0<=a<q0+16*m]==[q0+4*(i//4) for i in range(16*m)]
  st=Counter(pc for t,pc in wb if pack<=t<commit)
  assert [st[i] for i in dots]==[0 if ip else 28*m]*4 and st[hi]==st[lo]==16*m
  z=dict(pack=comp-pack,compute=post-comp,quant=cns-post,consume=commit-cns,dot4=sum(st[i] for i in dots))
  if ip:
   req=ep['req'];ret=ep['ret']; ack=ep['ack']
   assert len(req)==len(ret)==37*m and len(ack)==m//4 and ack==ep['wrret'][63::64]
   ac=Counter((w,a) for _,w,a,_,_ in req)
   assert ac==Counter([(0,a) for a in range(A,A+28*m,4)]+[(0,a) for a in range(B,B+448,4)]*(m//8)+[(1,a) for a in range(C,C+64*m,4)])
   ap=ep['apb'];assert [(t,w,a) for t,w,a in ap if (w,a)==(1,24)]==[(ep['launch'],1,24)]
   assert [w*256+a for t,w,a in ap if (w,a)!=(0,28)]==[0,4,8,12,16,20,64,0x144,0x120,0x124,0x128,0x12c,0x130,0x134,0x138,0x118,0x40,0x3c,0x140,0x40]
   ax=ep['abx']; assert [r[0] for r in ax]==list(range(ep['launch'],ep['done']+1))
   assert sum(row[10] for row in ax)==m//8*2*7*16
   launch,done=ep['launch'],ep['done']
   z.update(setup=launch-comp,launch_done=done-launch,after_done=post-done,status_reads=len(ap)-20,fixed_apb=20,dma_A=7*m,dma_B=14*m,dma_C=16*m,ack=len(ack))
  else:assert not (ep['req'] or ep['ret'] or ep['ack'] or ep['abx'] or ep['apb'])
  stats.append(z);aggregate.update(z)
 return dict(M=m,ip=ip,begin=begin,end=end,total=end-begin,inter_group_and_tail=end-begin-sum(aggregate[x] for x in ('pack','compute','quant','consume')),checksum=hex(CHECK),epochs=stats,sum=dict(aggregate),initial_sha256=H(init),final_sha256=H(mem),q_sha256=H(mem[Q:Q+512]),low_sp=hex(min(sp)),exit=ends[0],wb=len(wb))

def observation_sha(lines):
 # Sort the complete non-footer line multiset; temporal order is checked separately.
 return H(('\n'.join(sorted(r for r in lines if not r.startswith('- ')))+'\n').encode())

def report():
 ims={k:image(k+'.hex') for k in ARM}
 assert len({m[:0xf8c]+m[0xf8d:] for m in ims.values()})==1
 got={}
 for k in ARM:
  assert not D(k+'.stderr')
  raw=D(k+'.log')
  lines=raw.decode().splitlines()
  g=calc(k,lines)
  g['observations_sha256']=observation_sha(lines)
  # Trace-only negative controls without launching another simulation.
  for prefix in ['RAM 3800 ','WB ',*(('ACK ','RET ') if g['ip'] else ())]:
   ix=next(i for i,r in enumerate(lines) if r.startswith(prefix) and (prefix!='WB ' or r.endswith('000005f2')))
   if prefix.startswith('RAM'):alt=lines[:ix]+[lines[ix][:-1]+format(int(lines[ix][-1],16)^1,'x')]+lines[ix+1:]
   else:alt=lines[:ix]+lines[ix+1:]
   try:calc(k,alt)
   except (AssertionError,KeyError):pass
   else:raise AssertionError('Negative undetected '+prefix)
  got[k]=g
 assert {r['q_sha256'] for r in got.values()}=={EXPECTED['Q']}
 for m in (16,32):
  a,b=(got[f'M{m}-{x}'] for x in ('CPU','D1'))
  for k in ('pack','quant','consume'):assert a['sum'][k]==b['sum'][k],(m,k,a['sum'][k],b['sum'][k])
 assert json.loads(json.dumps(got))==json.loads(D(CUT/'results.json'))
 print('PASS: four sealed M16/M32 references, oracle, SRAM boundary, consumer, DMA epochs and offline controls')

if __name__=='__main__':report()
