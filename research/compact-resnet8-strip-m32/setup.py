from pathlib import Path as P
from collections import Counter
from itertools import product
import json,struct,hashlib,os
assert __debug__
REF=P(os.environ['BASE']); WDIR=REF/'work'
CUT=P(__file__).resolve().parent
A,C,B,T,Q=0x1c00,0x2000,0x2800,0x3000,0x3800
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda p:P(p).read_bytes()
U=lambda b:int.from_bytes(b,'little')
S=lambda b:b-256 if b>127 else b
I=lambda n:n.to_bytes(4,'little')
image=lambda f:b''.join(I(int(w,16)) for w in D(f).splitlines())
CHECK=0x29873398
ARM={'M16-D1':2,'M16-CPU':3,'M32-D1':4,'M32-CPU':5}
EXPECTED={'A':'14570d644435489eabec034ac139418031fe543da1acfc376a5b60a693dbcbe0',
'C':'2603c842469ff2fabc10184d4e5a56f66d0d93069746b33ca49ee9552be9b595',
'Q':'72402ad474744c5bb67c87d6631169594b19f4b5103247b2a7a190e717ecbcc2'}
def scan(f):
 for row in P(f).read_text().splitlines():
  h,n=row.split()
  assert H(D(n))==h,n
def oracle(mem):
 x=mem[0x1000:A];w=D(WDIR/'weights.ohwi');b=struct.unpack('<16i',D(WDIR/'bias.i32'))
 p=struct.unpack_from('<48i',mem,0x3400)
 s=json.loads((REF/'summary.json').read_text())
 assert H(x)==s['golden']['chelsea']['input'] and H(w)==s['weight_ohwi_sha256']
 assert all(p[j]==b[j]+128*sum(map(S,w[27*j:27*j+27])) for j in range(16))
 for j in range(16):
  fil=w[j*27:j*27+27]+b'\0'
  assert mem[B+j:B+448:16]==fil and mem[T+28*j:T+28*j+28]==fil
 ga,gc,gq=bytearray(),bytearray(),bytearray()
 for y,z in product((15,16),range(8,24)):
  px=bytes(x[(rr*32+cc)*3+ch] for rr,cc,ch in product(range(y-1,y+2),range(z-1,z+2),range(3)))
  ga+=px+b'\0'
  for j in range(16):
   wc=w[27*j:27*j+27]
   c=sum(S(pix)*S(wb) for pix,wb in zip(px,wc))
   v=b[j]+sum((S(pix)+128)*S(wb) for pix,wb in zip(px,wc))
   assert c+p[j]==v
   gc+=struct.pack('<i',c)
   mul,sh=p[16+j],-p[32+j]
   assert 0<mul<2**31 and 7<=sh<=11
   high=(max(0,v)*mul+2**30)>>31
   gq.append((min(255,(high+(1<<(sh-1)))>>sh)-128)%256)
 lib=D(WDIR/'chelsea-cpp.i8')
 assert H(lib)==s['golden']['chelsea']['full']
 assert gq==b''.join(lib[(y*32+8)*16:(y*32+24)*16] for y in (15,16))
 h=0
 for b in gq:h=(33*h+b)&0xffffffff
 assert h==CHECK and {k:H(v) for k,v in zip('ACQ',[ga,gc,gq])}==EXPECTED
 return bytes(ga),bytes(gc),bytes(gq)
def firmware():
 b=D('firmware.bin');sha=H(b)
 assert sha=='eabf47f67aaa4ac56a7058124aa17619f99aeb48de1792ece5231b6d46f4fe7c' and H(D('firmware.elf'))=='2f73d58024d6c92415ca5bc927e8032d487b71feff9416dc0223cbc496e62032'
 n={r.split()[2]:int(r.split()[0],16) for r in P('firmware.nm').read_text().splitlines()}
 assert len(b)==n['__bss_start']==0x880 and n['__bss_end']==0x8d0 and n['__user_stack']==0xd00
 assert struct.unpack_from('<14I',b,n['main.desc'])==(16,16,28,A,B,C,8192,32,16,28,A,B,C,8192)
 symbols={k:n['strip_'+k] for k in ('begin','pack','compute','post','consume','commit','end')}
 assert len(set(symbols.values()))==7 and all(U(b[pc:pc+2])==1 for pc in symbols.values())
 dots=[pc for pc in range(n['cpu8'],n['quantize8'],2) if U(b[pc:pc+4])&0xfe00707f==0x08004033]
 assert dots==[0x73c,0x740,0x744,0x748]
 mh=[pc for pc in range(n['quantize8'],n['consume8'],2) if U(b[pc:pc+4])&0xfe00707f==0x02001033]
 ml=[pc for pc in range(n['quantize8'],n['consume8'],2) if U(b[pc:pc+4])&0xfe00707f==0x02000033]
 assert len(mh)==len(ml)==1
 return b,n,symbols,dots,mh[0],ml[0]
def setup():
 assert H(D(REF/'summary.json'))=='4a66a8cd5e1054c30ae4af8947b9b9673761d8b320b16d300adc9f6f8a932a14'
 assert H(D('tile.c'))=='b9c6f6723a371d49123e89d33bf4b3198eed9eaaa23f619bc83f37301830195c'
 # C32 ends exactly at W; all descriptor buffers aligned. M=32 still obeys bounds.
 assert A%8==C%8==B%8==0 and A+32*28<=C and C+32*64==B and B+448<=0x3000
 b,_,symbols,dot,mh,ml=firmware()
 old=image(REF/'chelsea-gemm.hex')
 assert len(old)==16384 and H(old)=='40558762f56e0dbf7bdbc2192a8b6d5707b551be2ea5e21f25ea822848ee015d'
 assert old[Q:Q+512]==bytes([165])*512
 oracle(old)
 for k,mode in ARM.items():
  mem=bytearray(old);mem[:0xf80]=b'\xa5'*0xf80;mem[:len(b)]=b
  assert mem[0xf80:0x1000]==bytes(128)
  mem[0xf8c]=mode
  dst=P(k+'.hex')
  blob=''.join('%08x\n'%x for x in struct.unpack('<4096I',mem)).encode()
  if dst.exists():assert D(dst)==blob
  else:
   with dst.open('xb') as f:f.write(blob)
  assert image(k+'.hex')==mem
 print('PASS four frozen mode images same preload and ELF',symbols,dot,mh,ml)
if __name__=='__main__':setup()
