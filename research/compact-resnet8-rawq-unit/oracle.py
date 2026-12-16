"""Generate 2,048 deterministic signed scalar vectors with an independent integer oracle."""
from pathlib import Path
import random,struct,hashlib
assert __debug__
import sys
if len(sys.argv)!=2:
    raise SystemExit('usage: python3 -B oracle.py QUANT_I32')
prm=Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(prm).hexdigest()=='bc791c390570be8e683754dad244fdb1e731e802ccdbd26fe04dade85278becd'
M,SH=struct.unpack('<16i',prm[:64]),struct.unpack('<16i',prm[64:])
assert len(prm)==128
def ref(c,co,m,sh):
 v=max(0,c+co);s=-sh
 assert 0<=v<=206542 and 0<m<2**31 and 7<=s<=11
 p=v*m
 r=(p+2**30)//2**31
 y=(r+2**(s-1))//2**s
 return (min(y,255)-128)&255
assert ref(6382,0,1464338136,-9)==137
vals=[(6382,0,1464338136,-9),(-2**31,-2**31,1,-7),(206542,0,2**31-1,-7),(0,0,1,-11)]
vals.extend((v,0,1164674270,-7) for v in (59828,59829,60064,60065,60300,60301,159619))
vals.extend([(2**31-1,-2**31,2**31-1,-11),(2**31-1,206542-(2**31-1),2**31-1,-7),
             (-2**31,2**31-1,1,-8),(1,-1,1,-7),(-1,2,2**31-1,-11)])
rng=random.Random(20261)
while len(vals)<2048:
 v=rng.choice([0,1,206542,rng.randrange(206543),rng.randrange(-2**31,0)])
 c=rng.randint(max(-2**31,v-(2**31-1)),min(2**31-1,v+2**31))
 co=v-c
 i=len(vals)%16
 m,s=(M[i],SH[i]) if i%2 else (rng.choice([1,2**31-1,rng.randrange(1,2**31)]),-rng.randint(7,11))
 vals.append((c,co,m,s))
with Path('vectors.hex').open('x') as f:
 for row in vals:
  f.write(''.join(f'{x&0xffffffff:08x}' for x in row)+f'{ref(*row):02x}\n')
checks=0
for m,sh in zip(M,SH):
 for v in range(206543):
  t=(v*m)>>30;s=-sh
  q=(min(255,(t+1+(1<<s))>>(s+1))-128)&255
  assert q==ref(v,0,m,sh)
  checks+=1
print('HOST_ARITH_POINTS',checks,'PINNED_TUPLES',len(M),'RTL_STIMULUS_VECTORS',len(vals))
print('quant.i32 sha256',hashlib.sha256(prm).hexdigest(),'vectors sha256',hashlib.sha256(Path('vectors.hex').read_bytes()).hexdigest())
assert hashlib.sha256(Path("vectors.hex").read_bytes()).hexdigest()=="87fea3355899034c1d10187f6323ec00caa448c8a659c93db3a1b884372b79e7"
