"""Offline review of the frozen three-arm Conv0 M1 experiment. Never launches RTL."""
from prep import *
from collections import Counter, defaultdict
U=lambda x:int.from_bytes(x,'little')
assert __debug__
# Original sealed replay transition checker, parameterized for static FW layout.
def signed(x,n):return x-(1<<n) if (x>>(n-1))&1 else x
def check_pc(wb,ip,bin,sym):
 # Validate sequential transitions, branch target/fallthrough, PC-relative jumps, calls and returns.
 assert wb[0]==(4,0) and wb[-1][1]==0x52e
 assert all(t1<t2 for (t1,_),(t2,_) in zip(wb,wb[1:]))
 calls=[]; stack=[]; modes=Counter()
 for i,((t,pc),(t1,p1)) in enumerate(zip(wb,wb[1:])):
  assert 0<=pc<sym['main.desc'] and not pc%2
  w=U(bin[pc:pc+4]); size=4 if w&3==3 else 2
  op=w&127; d=(w>>7)&31; rs=(w>>15)&31
  nxt={pc+size}; m='linear'
  if size==4 and op==0x63:
   imm=(((w>>31)<<12)|(((w>>7)&1)<<11)|(((w>>25)&63)<<5)|(((w>>8)&15)<<1))
   nxt.add(pc+signed(imm,13));m='branch'
  elif size==4 and op==0x6f:
   imm=(((w>>31)<<20)|(((w>>12)&255)<<12)|(((w>>20)&1)<<11)|(((w>>21)&1023)<<1))
   assert d==0
   nxt={pc+signed(imm,21)};m='jump'
  elif size==2 and w&3==1 and (w>>13)&7 in (6,7):
   imm=(((w>>12)&1)<<8)|(((w>>10)&3)<<3)|(((w>>5)&3)<<6)|(((w>>3)&3)<<1)|(((w>>2)&1)<<5)
   nxt.add(pc+signed(imm,9));m='branch'
  elif size==2 and w&3==1 and (w>>13)&7 in (1,5):
   imm=(((w>>12)&1)<<11)|(((w>>11)&1)<<4)|(((w>>9)&3)<<8)|(((w>>8)&1)<<10)|(((w>>7)&1)<<6)|(((w>>6)&1)<<7)|(((w>>3)&7)<<1)|(((w>>2)&1)<<5)
   assert (w>>13)&7==5
   nxt={pc+signed(imm,12)};m='jump'
  elif (size==2 and w&0xffff==0x8082) or w==0x8067:
   nxt={stack.pop()};m='return'
  elif size==4 and op==0x67:
   assert i and wb[i-1][1]==pc-4 and d in [0,1]
   prev=U(bin[pc-4:pc])
   assert prev&127==0x17 and (prev>>7)&31==rs
   target=(pc-4+signed(prev&0xfffff000,32)+signed(w>>20,12))&0xfffffffe
   nxt={target}
   if d:
    calls.append((pc,target));stack.append(pc+4);m='call'
   else:
    assert (pc,target)==(sym['store_at_text_boundary']-4,0x518);m='tail'
  assert p1 in nxt,('bad_pc',t,hex(pc),hex(p1),m,nxt)
  modes[m]+=1
 assert stack==[0x48]
 assert [x for x in calls if 0x53c<=x[0]<0x5a2]==[(0x55e,0x5a2),(0x592,0x28c) if ip else (0x56c,sym['cpu']),(0x578,sym['quantize'])]
 return modes

def audit(m,arm,lines):
 ip=arm!='CPU';d=P(f'.')
 prog,sym,dots,mulh=verify(m)
 gem,cp=[readhex(d/(x+'.hex')) for x in ('gemm','cpu')]
 assert len(gem)==len(cp)==16384 and [i for i in range(16384) if gem[i]!=cp[i]]==[0xf8c] and gem[0xf8c]==0 and cp[0xf8c]==1
 assert gem[:len(prog)]==prog and gem[0x1000:]==readhex(ref/'chelsea-gemm.hex')[0x1000:]
 assert gem[len(prog):0xf80]==b'\xa5'*(0xf80-len(prog)) and gem[0xf80:0x1000]==bytes(128)
 buf,check=oracle(m,gem)
 mem=bytearray(gem if ip else cp)
 start=H(mem)
 wb=[];sp=[];rst=[];ram={};apb=[];marks=[];req=[];ret=[];pending=None;acks=[];la=[];desc=[];done=[];cpuops=[];abx=[];mode=[];ends=[];output=[];exits=[];wrret=[];writes=Counter();p0=set();last=0
 for s in lines:
  fields=s.split();tag=fields[0];q=fields[1:]
  if tag=='-':continue
  if tag=='PROFILE':mode.append(int(q[0]));continue
  if tag=='RESET':rst.append(list(map(int,q)));continue
  if tag=='RAM':
   a,v=[int(x,16) for x in q]; assert a%4==0 and 0<=a<16384 and a not in ram
   ram[a]=v;continue
  t=int(q[0]);assert t>=last;last=t
  if tag=='END_R8':ends.append(t)
  elif tag=='WB':wb.append((t,int(q[1],16)))
  elif tag=='SP':sp.append(int(q[1],16))
  elif tag=='ABX':
   assert ip and len(q)==14
   abx.append(tuple(map(int,q)))
  elif tag=='APB':
   assert ip and q[3]=='0' and q[1] in ('0','1') and 0x40001000<=int(q[2],16)<=0x40001044
   apb.append((t,int(q[1]),int(q[2],16)-0x40001000))
  elif tag in ('LAUNCH','ACK','DONE','DESC'):
   assert ip and q[1]=='1' and len(marks)==2 and not done
   if tag=='LAUNCH':la.append(t)
   if tag=='DESC':
    assert la==[t-1] and q[2:]==[str(m),'16','28','00001c00','00002800','00002000']
    desc.append(t)
   if tag=='ACK':
    assert len(wrret)==8*m*(1+len(acks)) and t==wrret[-1]
    acks.append(t)
   if tag=='DONE':
    assert len(acks)==2 and not pending and len(wrret)==16*m
    done.append(t)
  elif tag=='RET':
   assert ip and pending is not None
   t0,w,a,val=pending;pending=None
   assert (t,q[1],int(q[2]),int(q[3],16))==(t0+1,'1',w,a)
   if not w: assert int(q[4],16)==val
   else: wrret.append(t)
   ret.append((t,w,a,int(q[4],16)))
  elif tag in ('REQ','CPU'):
   assert t not in p0; p0.add(t)
   w=int(q[-4]);a,mask,v=[int(x,16) for x in q[-3:]]
   assert a%4==0 and 0<=a<16384 and w in (0,1)
   assert (not w and mask==0) or (w and mask in (1,2,4,8,15))
   if tag=='REQ':
    assert ip and q[1]=='1' and len(desc)==1 and not done and pending is None
    pending=(t,w,a,U(mem[a:a+4]))
    req.append((t,w,a,mask,v))
    if w:
     assert C<=a<C+64*m and mask==15 and v==U(buf[C][a-C:a-C+4])
     assert (a-C)//4%16//8==len(acks)
    else: assert A<=a<A+28*m or B<=a<B+448
   else:
    cpuops.append((t,w,a,mask,v))
    if w:
     assert (sym['__bss_start']<=a<sym['__bss_end'] or sp[-1]<=a<0xd00 or a in (0xf90,0xff8,0xffc)
       or (A<=a<A+28*m and len(marks)==1) or (not ip and C<=a<C+64*m and len(marks)==2)
       or (Q<=a<Q+16*m and len(marks)==3)),('write',hex(a),t)
   if w:
    for j in range(4):
     if mask&(1<<j):
      mem[a+j]=v>>(8*j)&255
      if a>=0x1000:writes[a+j]+=1
    if a==0xf90:
     assert mask==15 and v==len(marks)+1 and 1<=v<=4
     marks.append(t)
     if v>1:
      base=[A,C,Q][v-2];want=buf[base]
      assert mem[base:base+len(want)]==want and all(writes[k]==1 for k in range(base,base+len(want)))
    if a==0xffc:output.append((t,mask,v))
    if a==0xff8:exits.append((t,mask,v))
  else:raise AssertionError(tag)
 assert mode==[int(arm!='D0')]
 assert rst==[[6000+12000*i,int(i>=4),int(i>=6),min(i+1,4)] for i in range(7)]
 assert len(ends)==1 and exits==[(ends[0],15,0)] and len(marks)==4
 assert output==[(marks[3]-5,15,check)] and not pending
 assert len(ram)==4096 and all(U(mem[k:k+4])==ram[k] for k in range(0,16384,4))
 assert writes==Counter(j for base,g in buf.items() for j in range(base,base+len(g)))
 for base,g in buf.items():assert mem[base:base+len(g)]==g
 assert sp[:2]==[0x1000,0xd00] and all(0xb00<=v<=0xd00 for v in sp[1:])
 assert [dict(wb)[tick+1] for tick in marks]==[0x558,0x564,0x572,0x57e]
 stats=check_pc(wb,ip,prog,sym);sites=Counter(pc for tick,pc in wb)
 assert [sites[pc] for pc in range(dots,dots+8,4)]==[0 if ip else 56]*2
 assert sites[mulh]==sites[mulh+4]==16*m
 stages=[]
 for t0,t1 in zip(marks,marks[1:]):
  tr=Counter(x[1] for x in cpuops if t0<x[0]<=t1)
  stages.append(dict(ticks=t1-t0,valid_wb=sum(t0<t<=t1 for t,_ in wb),cpu_p0_read=tr[0],cpu_p0_write=tr[1]))
 if ip:
  assert len(la)==len(done)==len(desc)==1 and len(req)==len(ret)==23*m+112
  assert acks==wrret[8*m-1::8*m] and len(acks)==2
  assert Counter(a for _,w,a,_,_ in req)==Counter([*range(A,A+28*m,4),*range(B,B+448,4),*range(C,C+64*m,4)])
  assert [(t,w,a) for t,w,a in apb if w and a==0x18]==[(la[0],1,0x18)]
  assert [w*0x100+a for t,w,a in apb if (w,a)!=(0,0x1c)]==[0,4,8,12,16,20,64,0x144,0x120,0x124,0x128,0x12c,0x130,0x134,0x138,0x118,0x40,0x3c,0x140,0x40]
  assert [x[0] for x in abx]==list(range(la[0],done[0]+1))
 else:assert not(la or done or desc or acks or req or ret or apb or abx or wrret)
 states=Counter();events=Counter();per=defaultdict(Counter)
 for tick,st,p,c,k,re,we,rv,bw,isu,com,ab,inp,rb in abx:
  assert 0<=st<=10 and p in (0,1) and c==0 and k in range(0,28,4)
  assert all(x in (0,1) for x in (re,we,rv,bw,isu,com,ab,inp,rb))
  assert ab==(arm=='D1' and st==3) and not (re and we)
  assert (not re or st==(3 if arm=='D1' else 5)) and (not we or st==2) and (not bw or st==3)
  states[st]+=1
  update=dict(read_A=re,write_A=we,return_A=rv,write_B=bw,read_A_and_write_B=re*bw,return_A_and_write_B=rv*bw,issue=isu,commit=com,native=inp,B_native=inp*rb)
  events.update(update);per[p,k].update(update)
 if ip:
  assert events['native']==m*7+112 and events['B_native']==112 and events['write_A']==m*7
  for p in range(2):
   for k in range(0,28,4):
    g=per[p,k]
    assert g['read_A']==g['return_A']==m and g['write_B']==8 and g['issue']==g['commit']==4*((m+1)//2)
 polls=sum((w,a)==(0,0x1c) for _,w,a in apb)
 metrics=dict(total=marks[-1]-marks[0],marks=marks,phases=stages,exit_tick=ends[0],exit=exits[0][-1],checksum=hex(check),launch=la,done=done,launch_to_done=(done[0]-la[0] if ip else None),ack=acks,
  dot4=sum(sites[pc] for pc in range(dots,dots+8,4)),mulh=sites[mulh],mul=sites[mulh+4],apb_status=polls,apb_total=len(apb),wb=len(wb),pc_stats=stats,low_sp=hex(min(sp)),states=states,events=events,
  dma_A=sum(A<=q[2]<A+28*m for q in req),dma_B=sum(B<=q[2]<B+448 for q in req),dma_C=len(wrret),dma_ret=len(ret),ram_initial=start,ram_final=H(mem),golden={hex(b):H(v) for b,v in buf.items()})
 norm=lambda lo,hi:[(x[0]-lo,*x[1:]) for x in wb+cpuops if lo<x[0]<=hi]
 return metrics,(norm(*marks[:2]),norm(*marks[2:])),([q[1:] for q in req],[q[1:] for q in ret],bytes(mem))
def main():
 out={}
 for m in (1,):
  rows={};phases={};buses={}
  for arm in ('CPU','D0','D1'):
   base=P(f'{arm}')
   assert not base.with_suffix('.stderr').read_bytes()
   raw=base.with_suffix('.log').read_bytes()
   lines=raw.decode().splitlines()
   r,phases[arm],buses[arm]=audit(m,arm,lines)
   # Omit the path-dependent simulator footer and sort bank-dump rows by address.
   observations=[line for line in lines if not line.startswith(('- ','RAM '))]
   ramlines=sorted(line for line in lines if line.startswith('RAM '))
   r['observations_sha256']=H(('\n'.join(observations+ramlines)+'\n').encode())
   # Offline trace-only sensitivity: drop WB, flip a Q byte, delete one ACK and disturb one read response.
   mods={'dropWB':'WB 144 ','flipQ':'CPU ','ram':'RAM 3800 '}
   if arm!='CPU':mods.update(missingAck='ACK ',badRET='RET ')
   for mod,prefix in mods.items():
    l=lines[:]
    j=next(i for i,w in enumerate(l) if w.startswith(prefix) and (mod!='flipQ' or ' 1 00003800 1 ' in w))
    if mod in ('dropWB','missingAck'):l.pop(j)
    else:l[j]=l[j][:-1]+format(int(l[j][-1],16)^1,'x')
    try:audit(m,arm,l)
    except AssertionError:pass
    else:raise AssertionError('undetected '+mod)
   r['rejected_trace_mutants']=list(mods)
   rows[arm]=r
  assert phases['D0']==phases['D1'] and buses['D0']==buses['D1']
  s0,s1=(rows[i]['states'] for i in ['D0','D1'])
  assert {st:s0[st]-s1[st] for st in s0.keys()|s1.keys() if s0[st]!=s1[st]}=={4:14,5:28}
  for key in ['D0','D1']:
   r=rows[key];r['setup_2_to_launch']=r['launch'][0]-r['marks'][1];r['done_to_3']=r['marks'][2]-r['done'][0]
  assert [k['ticks'] for k in rows['CPU']['phases'][::2]]==[k['ticks'] for k in rows['D1']['phases'][::2]]
  out['M'+str(m)]=rows
 expected=json.loads((cut/'results.json').read_text())
 assert json.loads(json.dumps(out))==expected,'M1 replay differs from the three-boot reference'
 print('PASS: three logs, A/C/Q, full RAM and guards, DMA, WB, markers, trace negatives and normalized observations')
if __name__=='__main__':main()
