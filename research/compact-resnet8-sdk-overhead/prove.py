from hashlib import sha256
from pathlib import Path as P
from itertools import product
import json
assert __debug__
orig=P('old/job-identified.c').read_text()
assert sha256(orig.encode()).hexdigest()=='a4898fdd29d3313f5a8cdb3259c7155a92cf8c7b2f8fc3b31863cbfe36b807fe'
rep=(
 ('unsigned a=(mul_i32(d->m,d->k)+3u)&~3u, b=(mul_i32(d->k,d->n)+3u)&~3u;',
  'unsigned a=((d->m==1 ? d->k : (unsigned)mul_i32(d->m,d->k))+3u)&~3u, b=(mul_i32(d->k,d->n)+3u)&~3u;'),
 ('unsigned c=4u*mul_i32(d->m,d->n);',
  'unsigned c=4u*(d->m==1 ? d->n : (unsigned)mul_i32(d->m,d->n));'),
 ('expected_panels=mul_i32((d->m+7)>>3,(d->n+7)>>3);',
  'expected_panels=d->m==1 ? ((d->n+7)>>3) : (unsigned)mul_i32((d->m+7)>>3,(d->n+7)>>3);'),
)
cand=orig
for x,y in rep:
 assert cand.count(x)==1 and y not in cand
 cand=cand.replace(x,y)
undo=cand
for x,y in rep:
 assert undo.count(y)==1
 undo=undo.replace(y,x)
assert undo==orig
assert orig.index('if (!d->m ||')<orig.index(rep[0][0])<orig.index('if (!fits(d->a,a)')
assert orig.index('if (!preflight(d)) return GEMM_INVALID_ARGUMENT;')<orig.index(rep[2][0])
dim_count=Counter=dict(M1=0,other=0)
bounds=[0]*4
for m,n,k in product(range(1,33),range(1,33),range(1,129)):
 old=((m*k+3)&~3,(k*n+3)&~3,4*(m*n),((m+7)>>3)*((n+7)>>3))
 new=(((k if m==1 else m*k)+3)&~3,(k*n+3)&~3,4*(n if m==1 else m*n),((n+7)>>3) if m==1 else ((m+7)>>3)*((n+7)>>3))
 assert old==new
 assert 0<m*k<=4096 and 0<n*k<=4096 and 0<m*n<=1024
 assert all(0<v<=4096 for v in old[:3]) and 0<old[3]<=16
 # All accepted aligned bases <= (__ram_end-bytes) remain accepted with the same
 # bounds. Then base+bytes <= __ram_end (0x4000), so none of these sums wrap.
 if m==1:dim_count['M1']+=1
 else:dim_count['other']+=1
 bounds=[max(a,b) for a,b in zip(bounds,old)]
assert dim_count==dict(M1=4096,other=126976)
assert P('new/job-identified.c').read_text()==cand
print(json.dumps(dict(sha_old=sha256(orig.encode()).hexdigest(),sha_candidate=sha256(cand.encode()).hexdigest(),
   checked=dim_count,upper_A_B_C_and_panels=bounds,scope='Value equivalence for valid dimensions; WD and prior invalid guards unchanged; no device/runtime proof from this arithmetic check.'),indent=2))
