"""Prepare the locked one-row Chelsea slice in a scratch workspace."""
from pathlib import Path as P
from hashlib import sha256
import struct,json
assert __debug__
def H(b): return sha256(b).hexdigest()
def readhex(f):return b''.join(int(x,16).to_bytes(4,'little') for x in f.read_bytes().splitlines())
import os
ref=P(os.environ['BASE'])
cut=P(__file__).resolve().parent
A,B,C,Q=0x1c00,0x2800,0x2000,0x3800
summary=json.loads((ref/'summary.json').read_text())
def oracle(m,ram):
 # Independent scalar convolution with signed NHWC and OHWI, no GEMM code or DSP helper.
 u=lambda x:x-256 if x>127 else x
 w=(ref/'work/weights.ohwi').read_bytes()
 assert H(w)==summary['weight_ohwi_sha256'] and len(w)==432
 bias=struct.unpack('<16i',(ref/'work/bias.i32').read_bytes())
 par=struct.unpack_from('<48i',ram,0x3400)
 for j in range(16):
  assert par[j]==bias[j]+128*sum(map(u,w[27*j:27*j+27]))
  for k in range(28):
   assert ram[B+k*16+j]==ram[0x3000+j*28+k]==(w[27*j+k] if k<27 else 0)
 x=ram[0x1000:A]
 assert H(x)==summary['golden']['chelsea']['input']
 cols=bytearray()
 raw=bytearray()
 q=bytearray()
 for left in range(7,7+m):
  patch=bytes(x[(r*32+c)*3+ch] for r in (14,15,16) for c in range(left,left+3) for ch in range(3))
  cols+=patch+b'\x00'
  for j in range(16):
   weights=w[27*j:27*j+27]
   # Express centered accumulation directly, independently of the postprocess folded correction.
   s=sum(u(v)*u(t) for v,t in zip(patch,weights))
   z=bias[j]+sum((128+u(v))*u(t) for v,t in zip(patch,weights))
   assert z==s+par[j] and abs(s)<=27*128*128
   raw+=struct.pack('<i',s)
   shift=-par[32+j]; assert 7<=shift<=11 and 0<par[16+j]<2**31
   hi=(max(0,z)*par[16+j]+2**30)//2**31
   y=(hi+(1<<(shift-1)))//(1<<shift)
   q.append((min(255,y)-128)%256)
 h=0
 for v in q:h=(h*33+v)%2**32
 for key,tag,b in (('A','A.i8',cols),('C','raw.i32',raw),('Q','Q.i8',q)):
  prior=(ref/'work'/('chelsea-'+tag)).read_bytes()
  assert H(prior)==summary['golden']['chelsea'][key] and prior[:len(b)]==b
 full=(ref/'work/chelsea-cpp.i8').read_bytes()
 at=16*(15*32+8)
 assert H(full)==summary['golden']['chelsea']['full'] and full[at:at+m*16]==q
 assert [len(x) for x in (cols,raw,q)]==[28*m,64*m,16*m]
 return {A:bytes(cols),C:bytes(raw),Q:bytes(q)},h
def verify(m):
 d=P(f'.')
 prog=(d/'firmware.bin').read_bytes()
 assert H(prog)=='b0a3b812412ff7f8f169aa5ba05e3dc69f8b45861f15bfb536256baf9ed5e608'
 assert H((d/'firmware.elf').read_bytes())=='113a4d83e703bcc406817a408975d0a11053eb2c55ec8568418953cfb16f58db'
 s=(ref/'tile.c').read_text()
 assert m==1 and H((d/'tile.c').read_bytes())=='4669da2c4b626af0ee389b68c617ad5f16b5591f67813ed2a47dbc5c3b118eec'
 sym={row.split()[2]:int(row.split()[0],16) for row in (d/'firmware.nm').read_text().splitlines()}
 assert sym['__bss_start']==len(prog) and sym['__bss_end']<0xb00 and sym['__user_stack']==0xd00
 assert struct.unpack_from('<7I',prog,sym['main.desc'])==(m,16,28,A,B,C,8192)
 dots=0x60c; mulh=0x664
 for loc,op in [(pc,0x08004033) for pc in range(dots,dots+8,4)]+[(mulh,0x02001033),(mulh+4,0x02000033)]:
  assert struct.unpack_from('<I',prog,loc)[0]&0xfe00707f==op
 return prog,sym,dots,mulh
def pre():
 assert H((ref/'summary.json').read_bytes())=='4a66a8cd5e1054c30ae4af8947b9b9673761d8b320b16d300adc9f6f8a932a14'
 assert H((ref/'tile.c').read_bytes())=='517dbada6b6d73fcea171ce7d0542f5a0b02cc87a64302514af24dc9a35f0dca'
 old=readhex(ref/'chelsea-gemm.hex')
 assert H(old)==summary['boots']['chelsea-gemm']['ram_initial_sha256'] and len(old)==16384
 for m in [1]:
  prog,sym,dot,mulh=verify(m)
  mem=bytearray(old)
  mem[:0xf80]=b'\xa5'*0xf80;mem[:len(prog)]=prog
  assert mem[0xf80:0x1000]==bytes(128)
  assert all(mem[addr:addr+n]==b'\xa5'*n for addr,n in [(A,448),(C,1024),(Q,256)])
  gold,h=oracle(m,mem)
  print('M',m,'bytes',len(prog),hex(h),{hex(k):H(v) for k,v in gold.items()})
  for name,v in [('gemm',0),('cpu',1)]:
   mem[0xf8c]=v
   blob=''.join('%08x\n'%x for x in struct.unpack('<4096I',mem)).encode()
   target=P(name+'.hex')
   if target.exists(): assert target.read_bytes()==blob
   else:
    with target.open('xb') as fo: fo.write(blob)
   assert readhex(P(f'{name}.hex'))==mem
   print(m,name,'ram',H(mem))
if __name__=='__main__':pre()
