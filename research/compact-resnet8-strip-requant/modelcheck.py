from pathlib import Path as P
from hashlib import sha256
from itertools import product
import struct,os
H=lambda x:sha256(x).hexdigest()
D=lambda p:P(p).read_bytes()
U=lambda d:int.from_bytes(d,"little")
S=lambda d:d-256 if d>127 else d
m=b"".join(int(w,16).to_bytes(4,"little") for w in D("old/M16-D1.hex").splitlines())
assert H(m)=="d32daf77a9a35c3b2a2eb53fe93bb73c4279bd3e9ba5562392baff2829170040"
r=P(os.environ["BASE"])
p=struct.unpack_from("<48i",m,0x3400)
qcpp=(r/"work/chelsea-cpp.i8").read_bytes()
w=(r/"work/weights.ohwi").read_bytes()
assert H(w)=="7ee025cc54d18358e9f72883ec53e81c0d9aa557797b160d0ec22b2b894dfb7b"
bb=struct.unpack("<16i",(r/"work/bias.i32").read_bytes())
bounds=[];cart=[]
for j in range(16):
 z=[S(c) for c in w[j*27:j*27+27]]
 assert [S(m[0x2800+i*16+j]) for i in range(28)]==z+[0]
 assert m[0x3000+28*j:0x3000+28*j+28]==w[27*j:27*j+27]+b"\0"
 assert p[j]==bb[j]+128*sum(z)
 lo=sum(min(-128*x,127*x) for x in z)
 hi=sum(max(-128*x,127*x) for x in z)
 a=max(0,hi+p[j])
 assert -(1<<31)<=lo+p[j] and hi+p[j]<(1<<31)
 assert 0<=4*a<(1<<31) and 0<p[16+j]<(1<<31) and -p[32+j] in range(7,12)
 M=p[16+j];s=-p[32+j]
 t=(a*M)>>30
 assert t+1+(1<<s)<(1<<32)
 bounds.append(a)
 cart.append((j,lo+p[j],hi+p[j],a,M,s,t+1+(1<<s)))
checks=0;actual=[];h=0
for y,x in product([15,16],range(8,24)):
 xdata=[S(m[0x1000+3*(r*32+c)+ch]) for r,c,ch in product(range(y-1,y+2),range(x-1,x+2),range(3))]
 for j in range(16):
  v=sum(a*S(b) for a,b in zip(xdata,w[27*j:27*j+27]))+p[j]
  M,s=p[16+j],-p[32+j]
  vr=max(0,v); t=(vr*M)>>30
  a=(((vr*M+(1<<30))>>31)+(1<<(s-1)))>>s
  b=(t+1+(1<<s))>>(s+1)
  neg=(t+(1<<s))>>(s+1)
  val=(min(a,255)-128)&255
  assert a==b and val==qcpp[(y*32+x)*16+j]
  h=(33*h+val)&0xffffffff
  actual.append((y,x,j,v,vr,a,b,neg))
assert h==0x29873398 and len(actual)==512
print("all model channel constraints",cart)
print("max v",max(bounds),"max shift sum",max(a[-1] for a in cart))
print("actual min/max v before ReLU",min(r[3] for r in actual),max(r[3] for r in actual))
print("actual max pre-clamp",max(r[5] for r in actual), "gte255",sum(r[5]>=255 for r in actual),"zeros",sum(r[4]==0 for r in actual))
print("mutant wrong in strip",[r for r in actual if min(r[6],255)!=min(r[7],255)])
print("hash",hex(h))
