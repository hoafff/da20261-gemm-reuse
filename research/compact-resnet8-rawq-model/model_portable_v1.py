from collections import deque, Counter
from pathlib import Path
import hashlib,json,struct,os
R=Path(os.environ['QPACK_RUN'])
QP=Path(os.environ['QPACK_CUT'])
PUB=QP/'results.json'
RAW=(R/'packed/M16-D1.log').read_bytes()
H=lambda b:hashlib.sha256(b).hexdigest()
assert H(PUB.read_bytes())=='86da9c53db123a7100cf0128a845701b666b6855d54a774814da08d1418e6387'
assert H(('\n'.join(sorted(r for r in RAW.decode().splitlines() if not r.startswith('- ')))+'\n').encode())=='3a6fad8bf5fa957cdaa0d4fcfb6a18b98524001baf776ed33b77f65a0ddb0ba2'
W=Path(os.environ['BASE'])/'work'
assert H((W/'chelsea-cpp.i8').read_bytes())=='6e8e88da52601334ead7aab055104d3de496d4383864a5a3c2617571b4cdd853'
BF=bytes().join(int(x,16).to_bytes(4,'little') for x in (R/'packed/M16-D1.hex').read_bytes().splitlines())
assert len(BF)==16384 and H(BF)=='190f4f85bf6f85dd13ca94cfce9299eb2882c9936aee1e796d61748c04ef22a4'
A,B,C,P,Q=0x1c00,0x2800,0x2000,0x3400,0x3800
ID,CLR,LA,LB,ISS,RET,PK,WAIT,FIN=0,1,2,3,6,7,8,9,10
U=lambda b:int.from_bytes(b,'little')
U32=lambda n:n&0xffffffff
sg=lambda x:x-256 if x>=128 else x
class Port:
 def __init__(self):
  self.debt=None;self.held=None;self.turn='CPU';self.halt=False
 def step(self,t,want=None,cpu=None,ready=True,err=False,fatal=False,reset=False):
  if reset:
   self.__init__();return None,None,None,None
  old=self.debt
  assert old is None or old[2]==t-1
  assert not (old and old[0]=='D' and self.held)
  assert not err or old and old[0]=='D'
  chosen=want if (not self.halt and not err and self.held is None) else None
  offer=self.held or chosen
  cpu_ok=cpu is not None and (old is None or old[0]!='CPU')
  choose_d=ready and offer is not None and (not cpu_ok or self.turn=='D')
  choose_c=cpu_ok and not choose_d
  self.held=offer if offer is not None and not choose_d else None
  self.debt=('D',offer,t) if choose_d else (('CPU',cpu,t) if choose_c else None)
  if choose_d:self.turn='CPU'
  if choose_c:self.turn='D'
  self.halt=self.halt or err or fatal
  return old,chosen,offer if choose_d else None,cpu if choose_c else None
def short_checks():
 port=Port();w=lambda i:('C',0,i,C+4*i,0)
 old,chosen,accept,cpu=port.step(0,w(0),cpu=('CPU',0,0,0xa7c,0));assert chosen==w(0) and accept is None and port.held==w(0) and cpu
 assert port.step(1,w(1),ready=False,fatal=True)[2] is None and port.held==w(0) and port.halt
 assert port.step(2,w(1))[1:3]==(None,w(0))
 old,chosen,accept,_=port.step(3,w(1));assert old[1]==w(0) and not accept and not port.debt and not port.held
 port=Port();assert port.step(0,w(0))[2]==w(0)
 old,chosen,accept,_=port.step(1,w(1));assert old[1]==w(0) and accept==w(1)
 old,chosen,accept,_=port.step(2,w(2),err=True);assert old[1]==w(1) and not chosen and not accept and port.halt
 assert port.step(3,w(3),reset=True)==(None,None,None,None) and not port.debt and not port.held
def pre(idx):
 y=15+idx;aa=[]
 for x in range(8,24):aa.extend([BF[0x1000+3*(32*(y+r)+(x+s))+u] for r in (-1,0,1) for s in (-1,0,1) for u in range(3)]+[0])
 aa=bytes(aa);w=BF[B:B+448];p=struct.unpack_from('<48i',BF,P)
 cs=[];qq=[]
 for i in range(16):
  for j in range(16):
   c=sum(sg(aa[i*28+k])*sg(w[k*16+j]) for k in range(28));cs.append(c)
   v=max(c+p[j],0);s=-p[32+j];m=p[16+j]
   assert v<=206542 and 0<m<2**31 and 7<=s<=11
   qq.append((min(255,((((v<<2)*m)>>32)+1+(1<<s))>>(s+1))-128)&255)
 q=bytes(qq)
 lib=(W/'chelsea-cpp.i8').read_bytes();assert q==lib[(y*32+8)*16:(y*32+24)*16]
 return aa,cs,q
def tagpos(p,q):return ((p//2)*8+q//8)*16+(p%2)*8+q%8
def frames():
 res=[]
 for p in range(4):
  if p%2==0:res.append(('A',p,[A+28*((p//2)*8+i)+4*k for i in range(8) for k in range(7)]))
  res.append(('B',p,[B+16*k+8*(p%2)+4*i for k in range(28) for i in range(2)]))
 return res
def parse(idx):
 start=[int(x.split()[1]) for x in RAW.decode().splitlines() if x.startswith('LAUNCH ')][idx]
 g={k:[] for k in ('REQ','RET','ACK','ABX','CPU','DONE')}
 for line in RAW.decode().splitlines():
  k,*v=line.split()
  if k not in g:continue
  t=int(v[0])-start
  if not 0<=t<=1913:continue
  if k in ('REQ','RET'):
   assert int(v[1])==idx+1;wr=int(v[2]);adr=int(v[3],16); val=int(v[-1],16)
   g[k].append((t,'C' if wr else 'A' if A<=adr<A+448 else 'B',adr,val))
  elif k=='CPU':g[k].append((t,int(v[2],16)))
  elif k=='ABX':g[k].append((t,*map(int,v[1:])))
  else:g[k].append(t)
 return g

def trial(idx,ii=0,deny=(),fault=None,reset_at=None):
 a,cs,q=pre(idx);mem=bytearray(BF);mem[A:A+448]=a;qq=Q+idx*256
 port=Port();cpu_done=False
 st=ID;panel=3 if idx else 0;k4=6 if idx else 0;rstate='OFF';fs=frames();fi=0;ri=0;rnwait=False
 accepted=written=0;inq=deque();outq=deque();abfirst=None
 ico=0;due=deque();pk_q=0;nat=0;rc=0;rawslot=None;rawpending=False
 md_panel=0;md=[];md_pending=False;meta=False;work=None;parts=[];qslot=None;qpending=False;qret=0
 g={k:[] for k in ('REQ','RET','ACK','ABX','CPU','DONE')};max_used=Counter()
 for t in range(22000):
  p,gb=panel,k4;ins=st==ISS;bs=st==LB
  crd=bs and abfirst is not None and 1<=t-abfirst<=8
  crv=bs and abfirst is not None and 2<=t-abfirst<=9
  pop=bool(inq and st in (LA,LB))
  ir=st in (LA,LB) and accepted<(56 if st==LA else 8) and (len(inq)<2 or pop)
  emit=rstate=='EMIT' and ir
  role,rpanel,words=fs[fi] if fi<len(fs) else (None,None,[])
  rwant=(rstate=='GATHER' and not rnwait) or (emit and ri<len(words) and not rnwait)
  rt=(role,rpanel,ri,words[ri],0) if rwant else None
  cw=rawslot if rawslot and not rawpending else None
  qw=qslot if qslot and not qpending else None
  if ii and meta and md_panel<4 and len(md)<24 and not md_pending:
   mcol=8*(md_panel%2);z=len(md);pt=('P',md_panel,z,P+64*(z//8)+4*(mcol+z%8),0)
  else:pt=None
  # Work can hand over on its completion edge. One Q slot, no speculative
  # overwrite when the fourth byte is blocked. At most one scalar token live.
  q_will_return=port.debt and port.debt[0]=='D' and port.debt[1][0]=='Q'
  retire_lane=bool(work and work[0]<=t and (len(parts)<3 or qslot is None or q_will_return))
  sideready=not ii or (meta and len(md)==24 and md_panel==nat//64 and (work is None or retire_lane))
  of=bool(outq and rawslot is None and nat//64==rc//64 and sideready)
  pf=st==PK and (len(outq)<8 or of)
  cmt=bool(due and due[0][0]==t)
  previous=port.debt[1] if port.debt and port.debt[0]=='D' else None
  inject_bad=bool(previous and fault and previous[0]==fault and qret>=1)
  if t==reset_at:
   prior=bytes(mem);assert port.step(t,reset=True)==(None,None,None,None) and bytes(mem)==prior and not port.debt and not port.held
   return dict(status='RESET-invalid',Q_committed=qret,rawC_committed=rc,no_publish=True,requests=len(g['REQ']))
  old,chosen,acc,cpu=port.step(t,cw or qw or pt or rt,cpu=('CPU',0,0,0xa7c,0) if t>=8 and not cpu_done else None,ready=t not in deny,err=inject_bad)
  if inject_bad:
   assert old and old[1]==previous and not chosen and not acc and port.halt and not port.held and not port.debt
   assert port.step(t+1,cw or qw or pt or rt)[2] is None
   return dict(status='FATAL-invalid',request_kind=fault,Q_committed=qret,rawC_committed=rc,no_publish=True,requests=len(g['REQ']))
  ret=old[1] if old and old[0]=='D' else None
  g['ABX'].append((t,st,p,0,4*gb,int(crd),int(st==LA and pop),int(crv),int(st==LB and pop),int(ins),int(cmt),int(bs),int(emit),int(role=='B')))
  if cpu:g['CPU'].append((t,cpu[3]));cpu_done=True
  if chosen:
   kind,h,k,ad,val=chosen
   if kind in 'AB':rnwait=True
   if kind=='C':assert not rawpending;rawpending=True
   if kind=='P':assert not md_pending;md_pending=True
   if kind=='Q':assert not qpending;qpending=True
  if acc:
   kind,h,k,ad,val=acc
   if ret and ret[0] in 'ABP' and kind in 'CQ':assert ret[3]!=ad
   assert ad%4==0 and ad>=0x1000 and ad+4<=0x4000
   if kind in 'CQ':mem[ad:ad+4]=U32(val).to_bytes(4,'little')
   g['REQ'].append((t,kind,ad,U32(val) if kind in 'CQ' else 0))
  if ret:
   kind,h,k,ad,val=ret
   g['RET'].append((t,kind,ad,U(mem[ad:ad+4]) if kind not in 'CQ' else 0))
   if kind in 'AB':assert rstate=='GATHER' and rnwait and h==rpanel and k==ri;rnwait=False
   if kind=='C':
    assert rawslot==ret and rawpending and rc==h*64+k
    rawslot=None;rawpending=False;rc+=1
    if rc%64==0:g['ACK'].append(t)
   if kind=='P':
    assert md_pending and md_panel==h and len(md)==k
    md_pending=False;md.append(int.from_bytes(mem[ad:ad+4],'little',signed=True))
   if kind=='Q':
    assert qslot==ret and qpending and qret==h*16+k
    qslot=None;qpending=False;qret+=1
    if qret%16==0:
     assert not work and not parts and len(md)==24
     md_panel+=1;md=[];meta=False
  if retire_lane:
   _,hp,qi,pos=work;work=None
   assert hp==md_panel and len(parts)==qi%4
   if not parts:q_ad=qq+pos
   z=pos%8;co,m,s=md[z],md[8+z],-md[16+z]
   v=max(0,cs[pos]+co)
   assert 0<=v<=206542 and 0<m<2**31 and 7<=s<=11
   qv=(min(255,((((v<<2)*m)>>32)+1+(1<<s))>>(s+1))-128)&255
   assert qv==q[pos]
   parts.append(qv)
   if len(parts)==4:
    assert not qslot and q_ad%4==0
    qslot=('Q',hp,qi//4,q_ad,U(bytes(parts)));parts=[]
  if emit:accepted+=1
  if pop:written+=1;inq.popleft()
  if emit:inq.append(True)
  if rstate=='CREDIT' and ir:rstate='GATHER'
  elif ret and ret[0] in 'AB':rstate='EMIT';ri+=1
  elif emit:
   if ri==len(words):fi+=1;ri=0;rstate='END' if fi==len(fs) else 'CREDIT'
   else:rstate='GATHER'
  if t==1:rstate='CREDIT'
  if cmt:_,di=due.popleft()
  if ins:due.append((t+2,ico));ico+=1
  if of:
   h,k=outq.popleft();assert nat==64*h+k
   pos=tagpos(h,k);rawslot=('C',h,k,C+4*pos,U32(cs[pos]));nat+=1
   if ii:assert not work;work=(t+ii,h,k,pos)
  if pf:outq.append((p,pk_q));pk_q+=1
  assert len(inq)<=2 and len(outq)<=8 and len(parts)<=3 and (not rawpending or rawslot) and (not qpending or qslot)
  for label,v in [('in',len(inq)),('out',len(outq)),('raw',bool(rawslot)),('Q',bool(qslot)),('pack_partial',len(parts)),('mul',bool(work)),('table',len(md)),('debt',bool(port.debt)),('held',bool(port.held))]:
   max_used[label]=max(max_used[label],v)
  if t==1:st=CLR;panel=k4=0
  elif st==CLR:
   if p%2==0:st=LA
   else:st=LB;abfirst=t+1
  elif st==LA and written==56:assert accepted==56;accepted=written=0;st=LB;abfirst=t+1
  elif bs and written==8 and t-abfirst>=9:
   assert accepted==8 and not inq;accepted=written=0;ico=0;st=ISS
  elif ins and ico==16:st=RET
  elif st==RET and cmt and di==15:
   if k4<6:k4+=1;st=LB;abfirst=t+1
   else:st=PK;pk_q=0
  elif st==PK and pk_q==64:
   if p==3:st=WAIT
   else:st=CLR;panel+=1;k4=0
  elif st==WAIT and nat==256:st=FIN
  elif st==FIN:st=ID
  if ii and md_panel<4 and not meta and (panel>=md_panel and t>=1):
   assert not md;meta=True
  if rc==256 and st==ID and rstate=='END' and (not ii or qret==64) and not any((port.debt,port.held,rawslot,qslot,work,parts,inq,outq)):
   g['DONE'].append(t);break
 else:raise AssertionError(('timeout',ii,st,rstate,nat,rc,qret,len(md)))
 assert bytes(mem[C:C+1024])==struct.pack('<256i',*cs)
 if ii:assert bytes(mem[qq:qq+256])==q
 return g,mem,max_used

def admitted(m,n,k,a,b,c,p,q):
 if (m,n,k)!=(16,16,28):return False
 areas=[(a,m*k),(b,k*n),(c,m*n*4),(p,n*12),(q,m*n)]
 return all(start%8==0 and 0x1000<=start and start+nbyte<=0x4000 for start,nbyte in areas) and all(x+u<=y or y+v<=x for i,(x,u) in enumerate(areas) for y,v in areas[i+1:])
def exhaust_port(N=6):
 from itertools import product
 w=lambda i:('Q',0,i,Q+4*i,i^0xff)
 hist={((None,None,'CPU',False),())}
 states={(None,None,'CPU',False)};trans=0
 for t in range(N):
  new=set()
  for debt,held,turn,stop in states:
   old=(debt[0],debt[1],t-1) if debt else None
   for offer,cpu,ready,bad,stopnow,rst in product((None,w(t*2),w(t*2+1)),(None,('CPU',0,t,0xa7c,0)),(False,True),(False,True),(False,True),(False,True)):
    if bad and (not old or old[0]!='D'):continue
    x=Port();x.debt=old;x.held=held;x.turn=turn;x.halt=stop
    actual,chosen,d,c=x.step(t,offer,cpu,ready,bad,stopnow,rst)
    trans+=1
    assert not(d and c)
    if rst:assert all(v is None for v in (actual,chosen,d,c,x.debt,x.held)) and not x.halt
    else:
     assert actual==old
     if held:
      assert chosen is None and (d==held or x.held==held)
     if d:assert d==(held or chosen) and (x.debt[0],x.debt[1],x.debt[2])==('D',d,t)
     assert not (x.debt and x.debt[0]=='D' and x.held)
     assert not (bad and chosen)
     if stop:assert chosen is None
     if bad:assert x.halt and not d
    new.add((x.debt[:2] if x.debt else None,x.held,x.turn,x.halt))
  states=new
 return trans
assert admitted(16,16,28,A,B,C,P,Q)
for x in ((1,16,28,A,B,C,P,Q),(16,6,28,A,B,C,P,Q),(16,16,27,A,B,C,P,Q),(16,16,28,A,B,C,P,C),(16,16,28,A,B,C,P,0x3f08)):
 assert not admitted(*x),x
print('bounded arbiter transitions',exhaust_port())
for deny in ({6},{9,10,11},{500,501,502},{900+i for i in range(19)},{1912,1913,1914,1915,1916,1917,1918,1919}):
 g,m,q=trial(0,3,deny=deny)
 assert len(g['REQ'])==752 and len(g['RET'])==752 and len(g['ACK'])==4
 assert [(t+1,k,x) for t,k,x,_ in g['REQ']]==[(t,k,x) for t,k,x,_ in g['RET']]
 print('held stress',min(deny),max(deny),'DONE',g['DONE'][0],q)
for kind in ('A','B','C','P','Q'):
 result=trial(0,3,fault=kind)
 print('fault probe',kind,result if isinstance(result,dict) else 'no eligible fault after any Q; excluded')
 if kind!='A' or isinstance(result,dict):assert isinstance(result,dict) and result['status']=='FATAL-invalid' and result['no_publish']
for t in (8,480,1000,1917):
 s=trial(0,3,reset_at=t);assert s['status']=='RESET-invalid' and s['no_publish']
 print('reset probe',t,s)

short_checks()
for idx in (0,1):
 g,mem,_=trial(idx);assert g==parse(idx)
def firstpoll(d):return 18+7*max(0,(d+1-18+6)//7)
def tail(d):return firstpoll(d)-d+101
assert tail(1913)==103 and 7958+608+2*(1913+tail(1913))+25084+2874+94==40650
for ii in (1,3,8,16,24,32,40,48,64):
 jobs=[];checksum=0
 for ix in (0,1):
  g,mem,mx=trial(ix,ii)
  sol=g['DONE'][0];jobs.append((sol,tail(sol)))
  counts=Counter(k for _,k,*_ in g['REQ']);assert counts==Counter(A=112,B=224,C=256,P=96,Q=64)
  req,ret=g['REQ'],g['RET'];assert [(t+1,k,a) for t,k,a,_ in req]==[(t,k,a) for t,k,a,_ in ret]
  assert len(g['ACK'])==4 and g['ACK']==[t for j,(t,k,a,_) in enumerate([v for v in ret if v[1]=='C'],1) if j%64==0]
  assert sorted(a for _,k,a,_ in req if k=='Q')==list(range(Q+ix*256,Q+(ix+1)*256,4))
  assert max(t for t,k,a,_ in ret if k=='Q')==sol
  touched={x for _,k,a,_ in req if k in 'CQ' for x in range(a,a+4)}|set(range(A,A+448))
  assert all(x in touched or z==BF[x] for x,z in enumerate(mem))
  port=Port()
  for j in range(64):
   ti=j*22;ad=Q+ix*256+4*j
   assert port.step(ti,cpu=('CPU',0,j,ad,0))[3]
   o=port.step(ti+1)[0];assert o and o[0]=='CPU' and o[1][3]==ad
   for v in mem[ad:ad+4]:checksum=(33*checksum+v)&0xffffffff
 assert checksum==0x29873398
 dur=7958+608+sum(a+b for a,b in jobs)+2874+94
 print(f'II {ii}: DONE+tail {jobs}, ticks {dur}, +200={dur+200}, vs D1 {(40650-dur)/40650:.3%}, vs CPU {(59028-dur)/59028:.3%}')
