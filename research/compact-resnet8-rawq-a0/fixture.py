from pathlib import Path
import json
N=16
Cbase=0x2000
Pbase=0x3400
Qbase=0x3800
co=[((c*7)%13)-6 for c in range(N)]
mul=[1038090240+13127157*c for c in range(N)]
shift=[-7-c%5 for c in range(N)]
co[0]=0;mul[0]=1464338136;shift[0]=-9
co[1]=0;mul[1]=2147483647;shift[1]=-7
def cv(r,c):
 if (r,c)==(0,0):return 6382
 if (r,c)==(0,1):return 130000
 return (r*73+c*37)%513-193
def quant(r,c):
 x=max(cv(r,c)+co[c],0);s=-shift[c]
 assert 0<=x<=206542
 prod=x*mul[c]
 first=(prod+2**30)//(2**31);second=(first+2**(s-1))//2**s
 return (min(second,255)-128)%256
cv_trace=[];q_trace=[];p_trace=[]
for p in range(4):
 r0,c0=8*(p//2),8*(p%2)
 for k in range(64):
  r,c=r0+k//8,c0+k%8
  cv_trace.append(dict(addr=Cbase+4*(16*r+c),word=cv(r,c)&0xffffffff))
 for k in range(16):
  r,c=r0+k//2,c0+4*(k%2)
  q_trace.append(dict(addr=Qbase+16*r+c,word=sum(quant(r,c+l)<<8*l for l in range(4))))
 for field,vals in enumerate((co,mul,shift)):
  for j in range(8):
   p_trace.append(dict(addr=Pbase+64*field+4*(c0+j),word=vals[c0+j]&0xffffffff))
assert len({x['addr'] for x in cv_trace})==256 and len({x['addr'] for x in q_trace})==64
assert quant(0,0)==137 and quant(0,1)==127
for name,z in [('c',cv_trace),('q',q_trace),('p',p_trace)]:
 Path(name+'_addr.hex').write_text(''.join(f"{x['addr']:08x}\n" for x in z))
 Path(name+'_word.hex').write_text(''.join(f"{x['word']:08x}\n" for x in z))
Path('fixture.json').write_text(json.dumps({'C':cv_trace,'Q':q_trace,'P':p_trace},indent=2)+'\n')
