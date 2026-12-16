"""Single-row Conv0 channel prefixes; no simulator launch."""
from pathlib import Path as P
from hashlib import sha256
import struct,json,os
if not __debug__: raise SystemExit("Do not disable assertions")
def H(b): return sha256(b).hexdigest()
def readhex(f):return b''.join(int(x,16).to_bytes(4,'little') for x in f.read_bytes().splitlines())
ref=P(os.environ['BASE'])
cut=P(__file__).resolve().parent
X,A,C,B,T,F,Q=0x1000,0x1c00,0x2000,0x2800,0x3000,0x3400,0x3800
summary=json.loads((ref/'summary.json').read_text())
pins={
 4:('bc5f5cb68ff32c48039be58708fb2e9b3d2f8635b4e6fde25910f51543902a40',
 '468a3f7ce6149f533bc1b9006d5869ecb6e1606b6bac7fbd0de0caaef276ba95',
 'bd3fce8c27f7eb179414a879c26e31aa71520f39112f606cb459d192ef1909ad',0x60a),
 8:('e76c56c2866f94a25347a04c75656143408bbe5dfdc059fca607908ccd321388',
 '6f00966ef831f3acc998ab74a55ae143c874f0e61d353b673ab9f7495e0f7871',
 '8b75282d296b6c10df2181248a8df36f2c19195c427491dafb7c93b42f184b6f',0x60c)}
def verify(n):
 d=P(f'N{n}')
 h0,h1,h2,dots=pins[n]
 prog=(d/'firmware.bin').read_bytes()
 assert H(prog)==h2 and H((d/'firmware.elf').read_bytes())==h1 and H((d/'tile.c').read_bytes())==h0
 sym={row.split()[2]:int(row.split()[0],16) for row in (d/'firmware.nm').read_text().splitlines()}
 assert sym['__bss_start']==len(prog) and sym['__bss_end']<0xb00 and sym['__user_stack']==0xd00
 assert struct.unpack_from('<7I',prog,sym['main.desc'])==(1,n,28,A,B,C,8192)
 assert n in (4,8) and n%4==0 and all(x%8==0 for x in [A,B,C])
 assert X+3072==A and A+28<=C and C+4*n<=B and B+28*n<=T and T+28*n<=F and F+192<=Q and Q+n<=16384
 mulh=0x666
 for loc,op in [(pc,0x08004033) for pc in range(dots,dots+8,4)]+[(mulh,0x02001033),(mulh+4,0x02000033)]:
  assert struct.unpack_from('<I',prog,loc)[0]&0xfe00707f==op
 return prog,sym,dots,mulh
def image(n):
 old=readhex(ref/'chelsea-gemm.hex')
 assert H(old)==summary['boots']['chelsea-gemm']['ram_initial_sha256'] and len(old)==16384
 prog=verify(n)[0]
 mem=bytearray(b'\xa5'*16384)
 mem[:len(prog)]=prog
 mem[0xf80:X]=bytes(128)
 mem[X:A]=old[X:A]
 for k in range(28):
  mem[B+n*k:B+n*(k+1)]=old[B+16*k:B+16*k+n]
 mem[T:T+28*n]=old[T:T+28*n]
 for base in [F,F+64,F+128]:
  mem[base:base+4*n]=old[base:base+4*n]
 return mem
def oracle(n,ram):
 u=lambda x:x-256 if x>127 else x
 w=(ref/'work/weights.ohwi').read_bytes()
 assert H(w)==summary['weight_ohwi_sha256'] and len(w)==432
 bias=struct.unpack('<16i',(ref/'work/bias.i32').read_bytes())
 old=readhex(ref/'chelsea-gemm.hex')
 par=struct.unpack_from('<48i',ram,F)
 for j in range(n):
  assert par[j]==bias[j]+128*sum(map(u,w[27*j:27*j+27]))
  for k in range(28):
   assert ram[B+k*n+j]==ram[T+j*28+k]==(w[27*j+k] if k<27 else 0)
 for base in [F,F+64,F+128]:
  assert ram[base:base+4*n]==old[base:base+4*n] and ram[base+4*n:base+64]==b'\xa5'*(64-4*n)
 x=ram[X:A]
 assert H(x)==summary['golden']['chelsea']['input']
 patch=bytes(x[(r*32+c)*3+ch] for r in (14,15,16) for c in (7,8,9) for ch in range(3))
 cols=patch+b'\x00'
 raw=bytearray();q=bytearray()
 for j in range(n):
  weights=w[27*j:27*j+27]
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
 assert H(full)==summary['golden']['chelsea']['full'] and full[at:at+n]==q
 assert [len(x) for x in (cols,raw,q)]==[28,4*n,n]
 return {A:cols,C:bytes(raw),Q:bytes(q)},h
def check_inputs():
 assert H((ref/'summary.json').read_bytes())=='4a66a8cd5e1054c30ae4af8947b9b9673761d8b320b16d300adc9f6f8a932a14'
 assert H((ref/'tile.c').read_bytes())=='517dbada6b6d73fcea171ce7d0542f5a0b02cc87a64302514af24dc9a35f0dca'
 assert H((ref/'work/bias.i32').read_bytes())=='c256e75426d68dc3d48a266c42f8da378818dd2aceb9a30adba5baf84896fd98'
 assert H((cut/'PREREG.txt').read_bytes())=='a8a620a5ed3fd3bccbf70d198319db3b09975a6b22281b8d48c15418ebbbfd68'
def pre():
 check_inputs()
 for n in (4,8):
  mem=image(n)
  gold,h=oracle(n,mem)
  print(n,'C',struct.unpack(f'<{n}i',gold[C]),'Q',struct.unpack(f'<{n}b',gold[Q]),hex(h))
  for name,v in [('gemm',0),('cpu',1)]:
   mem[0xf8c]=v
   dst=P(f'N{n}/{name}.hex')
   with dst.open('x') as fo:fo.write(''.join('%08x\n'%x for x in struct.unpack('<4096I',mem)))
   assert readhex(dst)==mem
   print(n,name,'ram',H(mem))
if __name__=='__main__':pre()
