from pathlib import Path as P
from hashlib import sha256
from collections import Counter
import struct,os
assert __debug__
E=P(os.environ['EPI_RUN'])
R=P(os.environ['STRIP_CUT'])
CUT=P(__file__).resolve().parent
EP=P(os.environ['EPI_CUT'])
H=lambda x:sha256(x).hexdigest()
D=lambda f:P(f).read_bytes()
U=lambda b:int.from_bytes(b,'little')
I=lambda n:n.to_bytes(4,'little')
image=lambda f:b''.join(I(int(w,16)) for w in D(f).splitlines())
EXPECT={'pc820':0x820,'pc82e':0x82e}
PINS={
 EP/'results.json':'d20a273af59ccad97d516cfca44db67f8e93b106679dfb093f0777248d927a67',
 E/'new/firmware.bin':'dc565b65075eed1bfb9e34fa1f306914fbff28d8796d3c68b300c285871c6582',
 E/'old/firmware.bin':'c23b7661828e4cba618f83593c409fe8cc10b8248d13e8ffb68d827b29d540c9',
 E/'new/firmware.elf':'8bbda75aac900e78266be550b7f0fd9011e7ed3b3c49f3c2b24265e53adb0d25',
 E/'new/firmware.nm':'19b3a0cefb4731e18c716b67e54a1f4e35e89028a65936aa9e15fd71e2bc2129',
 E/'new/firmware.dump':'62d39c548b62c2f394e210962f689e56b1c18b98422a6f269c4db353ede4d744',
 E/'new/M16-D1.hex':'f3ea588f26c0e5abd2d044d29912bc399f5d0baa76f2d2c1cf42fab69f61be1f',
 R/'setup.py':'09892e0cbdcf3577ca1c13edbdcc80b043fdde435494ecdf5bcf8b4877106549',
 R/'audit.py':'c8590ce9ffd5715784044662eb4e0172b1edb605a97a00f9aee97d856d032439',
}
def signed(n,k):return n-(1<<k) if n>>(k-1) else n
def splice(orig):
 b=D(E/'new/firmware.bin');old=D(E/'old/firmware.bin')
 sy={name:int(pc,16) for pc,_,name in (line.split() for line in (E/'new/firmware.nm').read_text().splitlines())}
 c=b[0x820:0x83a];stub=b[0x83a:0x844];desc=b[0x844:0x87c]
 assert H(c)=='09152918892bc3e690ab8a55ef83ca493e32961da4234d90ba9d49281cf369a5' and c==old[0x82e:0x848]
 assert [U(c[a:a+n]) for a,n in [(0,4),(4,4),(8,4),(12,2),(14,2),(16,2),(18,4),(22,2),(24,2)]]==[0x08050613,0x00054683,0x00559713,0x95ba,0x0505,0x95b6,0xfec519e3,0x852e,0x8082]
 assert U(b[0x654:0x658])==0x97 and U(b[0x658:0x65c])==0x1cc080e7 and U(old[0x658:0x65c])==0x1da080e7
 assert U(b[0x590:0x594])==0x1537 and U(b[0x594:0x598])==0x84450513
 assert b[0x81e:0x820]==b'\x82\x80' and sy['__bss_start']==0x87c and sy['__bss_end']==0x8cc
 assert 0x848<=0x860 and sy['main.desc']==0x844
 assert 0x900>=sy['__bss_end'] and 0x900+len(desc)<=0x940 and 0x940+len(stub)<0xb00
 assert struct.unpack('<14I',desc)==(8,16,28,0x1c00,0x2800,0x2000,8192,16,16,28,0x1c00,0x2800,0x2000,8192)
 assert orig[:len(b)]==b and len(orig)==0x4000 and orig[0xf8c]==2
 assert orig[0x900:0x94a]==b'\xa5'*0x4a
 common=bytearray(orig)
 common[0x594:0x598]=I(0x90050513)
 common[0x900:0x938]=desc
 common[0x940:0x94a]=stub
 common[0x820:0x848]=b'\x01\x00'*20
 assert 0x1000+signed(U(common[0x594:0x598])>>20,12)==0x900 and common[0x900+28:0x938]==desc[28:]
 assert {(i) for i,(x,y) in enumerate(zip(orig,common)) if x!=y} <= set(range(0x594,0x598))|set(range(0x820,0x848))|set(range(0x900,0x938))|set(range(0x940,0x94a))
 out={}
 for k,t in EXPECT.items():
  m=bytearray(common)
  jalr=((t-0x654)<<20)|0x080e7
  m[0x658:0x65c]=I(jalr);m[t:t+26]=c
  assert 0x654+signed(jalr>>20,12)==t and jalr&0xfffff==0x080e7
  assert m[0x654:0x658]==orig[0x654:0x658] and m[0x65c:0x820]==orig[0x65c:0x820] and m[0xf80:]==orig[0xf80:]
  assert m[0x900:0x938]==desc and m[0x940:0x94a]==stub and m[t:t+26]==c
  out[k]=bytes(m)
 assert {i for i,(x,y) in enumerate(zip(*out.values())) if x!=y}<=set(range(0x658,0x65c))|set(range(0x820,0x848))
 return sy,out
def setup():
 for f,s in PINS.items():assert H(D(f))==s,f
 sy,imgs=splice(image(E/'new/M16-D1.hex'))
 ctx={'__name__':'sealed_setup','__file__':str(R/'setup.py')}
 exec(compile(D(R/'setup.py'),'<sealed oracle>','exec'),ctx)
 for k,m in imgs.items():
  ga,gc,gq=ctx['oracle'](m)
  assert len(ga)==896 and len(gc)==2048 and len(gq)==512 and m[0x3800:0x3a00]==b'\xa5'*512
  dst=P(k+'/M16-D1.hex')
  hx=''.join('%08x\n'%w for w in struct.unpack('<4096I',m)).encode()
  if dst.exists():assert D(dst)==hx
  else:
   with dst.open('xb') as f:f.write(hx)
  assert image(k+'/M16-D1.hex')==m
  print(k,hex(EXPECT[k]),'RAM SHA',H(m),'oracle SHA A/C/Q',*[H(x) for x in (ga,gc,gq)])
if __name__=='__main__':setup()
