# Independent arbitrary-precision recurrence and ordinary multiplication, no RTL simulator/transcription.
from random import Random
rng=Random(20261)
n=0
saw_carry=0
for v,m in ((v,2147483647) for v in range(206543)):
 s=v
 for j in range(18):
  lo=s&1
  assert lo==((v>>j)&1)
  pre=s+lo*(m<<18)
  assert pre < 1<<50
  saw_carry+=(pre>>49)&1
  s=pre//2
  assert s==(v>>(j+1)) + (m*(v & ((1<<(j+1))-1)) << (17-j))
 assert s==v*m
 n+=1
for i in range(65536):
 v=rng.randrange(206543);m=rng.randrange(1,1<<31);s=v
 for j in range(18):
  s=(s+(s%2)*(m<<18))//2
 assert s==v*m
 n+=1
assert saw_carry>0
print(f"HOST_PASS n={n} seen_upper_carry={saw_carry}")
