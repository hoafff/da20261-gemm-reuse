"""Native core fixture with independent signed K4 sums and context tags."""
import random
from oracle import signed, expected, cases

def groups(mem,m,n,k):
    p=0
    for row in range(0,m,8):
        for col in range(0,n,8):
            for t in range(0,k,4):
                for r in range(row,min(row+8,m),2):
                    for c in range(col,min(col+8,n),2):
                        ctx=4*((r-row)//2)+(c-col)//2
                        tag=(p<<12)|((t//64)<<10)|((t%64)<<4)|ctx
                        sums=[]
                        for i,j in [(r,c),(r,c+1),(r+1,c),(r+1,c+1)]:
                            partial=0
                            if i<m and j<n:
                                partial=sum(signed(mem[4096+i*k+x])*signed(mem[8192+x*n+j])
                                            for x in range(t,min(t+4,k)))
                            sums.append(partial&0x3ffff)
                        yield tag, sum(v<<(18*z) for z,v in enumerate(sums))
            p+=1

def unit_plan(out, seed):
    rng=random.Random(seed)
    shapes=cases()+[(1,1,128),(1,1,128)]
    words=contexts=0
    with out.open("x") as f:
        print(len(shapes),file=f)
        for index,(m,n,k) in enumerate(shapes):
            mem=bytearray(rng.randbytes(16384))
            if index>=len(shapes)-2:
                mem[4096:8192]=bytes([128])*4096
                mem[8192:12288]=bytes([127 if index==len(shapes)-1 else 128])*4096
            _,frames,results=expected(mem,m,n,k)
            dots=list(groups(mem,m,n,k))
            if index>=len(shapes)-2 and results[0][1]!=[2097152,(-2080768)&0xffffffff][index-len(shapes)]:
                raise ValueError("signed endpoint anchor")
            print(m,n,k,len(frames),len(results),len(dots),file=f)
            for data,keep,_ in frames:
                print(f"{data:x} {keep:x}",file=f)
            for _,value,_ in results:
                print(f"{value:x}",file=f)
            for tag,dot in dots:
                print(f"{tag:x} {dot:x}",file=f)
            words+=len(results)
            contexts+=len(dots)
    return len(shapes),words,contexts
