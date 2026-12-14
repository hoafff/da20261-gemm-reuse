"""Independent small arithmetic, pack, keep, signed K4 and interval anchors."""
import itertools
import random
from oracle import expected, cases
from units_model import groups
from verify import analytical_counts
from full.run_full import MS,NS,KS
from run import require

mem=bytearray(16384)
for x,y,answer in [(128,128,2097152),(128,127,-2080768),(0,255,0),(255,255,128)]:
    mem[4096:4224]=bytes([x])*128
    mem[8192:8320]=bytes([y])*128
    _,_,outputs=expected(mem,1,1,128)
    require(outputs==[(0,answer&0xffffffff,1)],"signed INT8/INT32 endpoint")
    dots=list(groups(mem,1,1,128))
    require(len(dots)==32 and all(p==((answer//32)&0x3ffff) for _,p in dots),
            "K4 partial sums or padding")

mem=bytearray(16384)
mem[4096:4099]=bytes((1,0x80,2))
mem[8192:8195]=bytes((3,0xff,5))
_,frames,outputs=expected(mem,1,1,3)
require(frames==[(0x028001,7,0),(0x05ff03,7,1)] and outputs==[(0,141,1)],
        "little endian tail, grant, or output")
mem=bytearray(random.Random(73).randbytes(16384))
masks=set()
for m,n,k in cases():
    a,b,f,w,p=analytical_counts(m,n,k)
    reads,frames,outputs=expected(mem,m,n,k)
    require((a+b,f,w,p)==(len(reads),len(frames),len(outputs),sum(x[2] for x in outputs)),
            "smoke traffic")
    masks.update(mask for _,mask,_ in frames)
    require(sum(data for _,_,data in frames)==w and
            all(data < 1<<(8*mask.bit_count()) for data,mask,_ in frames),"invalid tail bytes")
require(masks=={1,3,7,15},"missing keep class")
require([analytical_counts(15,32,k)[:2] for k in (73,74)]==[(770,1168),(1168,1184)],
        "cross-strip word-count anchor")
counts=[analytical_counts(*s) for s in itertools.product(MS,NS,KS)]
require([sum(x[c] for x in counts)*4 for c in range(5)]==
        [773516,1070976,1751052,286000,6336],"full campaign budget")
print("ORACLE_TEST_PASS signed=4 keep=4 shapes=352 interval_model=independent")
