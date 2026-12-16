"""Exact A3a hardware fixture from the pinned public Conv0 prepared files."""
from pathlib import Path
import hashlib
import struct
import sys

work,out=map(Path,sys.argv[1:])
def chk(n,sha):
    b=(work/n).read_bytes()
    assert hashlib.sha256(b).hexdigest()==sha,n
    return b
X=chk("chelsea-input.i8","ce7b01a92eb7a09e15107126b3ddf70c8b6bfb50ec67cdd252c9378f5e1afb1f")
W=chk("weights.ohwi","7ee025cc54d18358e9f72883ec53e81c0d9aa557797b160d0ec22b2b894dfb7b")
bias=struct.unpack("<16i",chk("bias.i32","c256e75426d68dc3d48a266c42f8da378818dd2aceb9a30adba5baf84896fd98"))
P=chk("corr.i32","fc043d4349277a6a5990d54726f3ef3049acf6341261b34bd4ce3b233dc15219") + chk(
     "quant.i32","bc791c390570be8e683754dad244fdb1e731e802ccdbd26fe04dade85278becd")
Q_cpp=chk("chelsea-cpp.i8","6e8e88da52601334ead7aab055104d3de496d4383864a5a3c2617571b4cdd853")
assert len(X)==3072 and len(W)==432 and len(P)==192 and len(Q_cpp)==16384
param=struct.unpack("<48i",P)
A=bytearray()
for col in range(8,24):
    top=(14*32)+col-1
    for row in (0,32,64):
        A.extend(X[(top+row)*3:(top+row)*3+9])
    A.append(0)
B=bytes(W[j*27+k] for k in range(27) for j in range(16))+bytes(16)
assert len(A)==len(B)==448 and not any(A[27::28]) and not any(B[432:])
s8=lambda b: (b^128)-128
def rounded(v,s):
    q,r=divmod(v,1<<s)
    return q+(r>=(1<<(s-1)))
C=[]
Q=[]
for i in range(16):
    ar=list(map(s8,A[28*i:28*(i+1)]))
    for j in range(16):
        bc=list(map(s8,B[j::16]))
        c=sum(a*b for a,b in zip(ar,bc,strict=True))
        z=c+param[j]
        assert z==bias[j]+sum((a+128)*b for a,b in zip(ar,bc,strict=True))
        assert param[j]==bias[j]+128*sum(bc)
        m,s=param[16+j],-param[32+j]
        v=max(z,0)
        assert 0<=v<=206542 and 0<m<2**31 and 7<=s<=11
        qb=(min(rounded(rounded(v*m,31),s),255)-128)&255
        C.append(c)
        Q.append(qb)
C=struct.pack("<256i",*C)
Q=bytes(Q)
assert Q==Q_cpp[(15*32+8)*16:(15*32+24)*16]
a0,b0,c0,p0,q0=0x1c00,0x2800,0x2000,0x3400,0x3800
u32=lambda b:struct.unpack("<I",b)[0]
conv={k:[] for k in ("c","p","q")}
ab=[]
a_only=[]
b_only=[]
for panel in range(4):
    r0=8*(panel//2); j0=8*(panel%2)
    for i in range(r0,r0+8):
        for j in range(j0,j0+8):
            n=4*(16*i+j)
            conv["c"].append((c0+n,u32(C[n:n+4])))
        for j in (j0,j0+4):
            n=16*i+j
            conv["q"].append((q0+n,u32(Q[n:n+4])))
    for v in range(3):
        for j in range(j0,j0+8):
            n=4*(16*v+j)
            conv["p"].append((p0+n,u32(P[n:n+4])))
    if panel%2==0:
        words=list(range(a0+224*(panel//2),a0+224*(panel//2+1),4))
        a_only.extend(words); ab.extend(words)
    words=[b0+16*k+j0+j for k in range(28) for j in (0,4)]
    b_only.extend(words); ab.extend(words)
seed=bytearray(struct.pack("<I",0x31b00f5a)*4096)
for start,data in ((a0,A),(b0,B),(p0,P)):
    seed[start:start+len(data)]=data
final=bytearray(seed)
final[c0:c0+1024]=C
final[q0:q0+256]=Q
assert hashlib.sha256(bytes(seed)).hexdigest()=="402771f5b16aab3e126d507a78e8b540b1d5dffc5160ed7dc8e7e85ddf82a000"
assert hashlib.sha256(bytes(final)).hexdigest()=="4db4427d68e0ba4c324478e8307d60e30e1276abbecf80f3157e9b5c0fa88e97"
def emit(name,words):
    with (out/name).open("x") as f:
        f.writelines(f"{x:08x}\n" for x in words)
emit("seed.hex",struct.unpack("<4096I",seed))
emit("expected.hex",struct.unpack("<4096I",final))
for name,words in (("a_addr.hex",a_only),("b_addr.hex",b_only),("ab_addr.hex",ab)):
    emit(name,words)
for k,vec in conv.items():
    emit(k+"_addr.hex",(i for i,_ in vec))
    emit(k+"_word.hex",(w for _,w in vec))
