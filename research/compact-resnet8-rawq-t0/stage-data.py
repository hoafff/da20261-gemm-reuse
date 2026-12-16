"""Only prepare T0 image and signed numerical oracle from authorized inputs."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import struct
import sys

pkg=Path(__file__).resolve().parent
hoist,overlay,work,out=map(lambda s:Path(s).resolve(),sys.argv[1:])
assert not sys.flags.optimize and not out.exists()
assert all(p not in out.parents and out not in (p,*p.parents) for p in (pkg,hoist,overlay,work))
def h(b):return sha256(b).hexdigest()
def checked(p,d):
    b=p.read_bytes()
    assert h(b)==d,(p.name,h(b),d)
    return b
def put(n,b):
    p=out/n
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(b)
def pins(n):return {p:d for d,p in (r.split() for r in (pkg/n).read_text().splitlines())}
measure=pins("DATA_SHA256SUMS")
def keep(n,b):
    assert h(b)==measure[n],(n,h(b),measure[n])
    put(n,b)
A=checked(hoist/"firmware.bin","7559ebaba1951793a44b3deead36de9588e8a7675bb474f9598d310bbdad8528")
checked(hoist/"firmware.elf","0c28ecd48d713c1b9ea827db5a111c03fc4ab636596f7d915cee3647c2633a39")
op=pins("OVERLAY_SHA256SUMS")
for n in ("overlay.o","overlay.elf","overlay.nm","overlay.bin","B.elf","B-reextracted.bin","fit.json"):
    checked(overlay/n,op[n])
B=checked(overlay/"B.bin",op["B.bin"])
Ahex=checked(hoist/"M16-D1.hex",measure["A/image.hex"])
Aimg=b"".join(int(x,16).to_bytes(4,"little") for x in Ahex.splitlines())
assert h(Aimg)=="2df07f217f735ca48525d302d86dd820541c96381c91ce1aa92aed21abb2290d"
assert len(Aimg)==16384 and len(A)==len(B)==0xa78 and Aimg[:len(A)]==A and Aimg[0xf8c]==2
assert A[0x9c0:]==B[0x9c0:] and A[0x62e:0x682]==B[0x62e:0x682] and A[0x654:0x65c]==B[0x654:0x65c]
for pc in (0x580,0x5dc,0x5fc,0x62e,0x64c,0x666,0x680):
    assert A[pc:pc+2]==B[pc:pc+2]==b"\x01\x00"
index=[i for i,(a,b) in enumerate(zip(A,B,strict=True)) if a!=b]
assert len(index)==644 and all(i in (0xa0,0xa1,0xa2,0xa3,0x604,0x605,0x60a,0x60b,0x60c,0x60d) or 0x6fc<=i<0x9b0 for i in index)
assert Aimg[0x2000:0x2400]==b"\xa5"*1024 and Aimg[0x3800:0x3a00]==b"\xa5"*512
Bimg=B+Aimg[len(A):]
assert h(Bimg)=="8bab5f18b4d9863566af69015fe76011daa4f3ac68465838af92e29260cca450"
keep("A/image.hex",Ahex)
keep("B/image.hex","".join(f"{x:08x}\n" for (x,) in struct.iter_unpack("<I",Bimg)).encode())

X=checked(work/"chelsea-input.i8","ce7b01a92eb7a09e15107126b3ddf70c8b6bfb50ec67cdd252c9378f5e1afb1f")
W=checked(work/"weights.ohwi","7ee025cc54d18358e9f72883ec53e81c0d9aa557797b160d0ec22b2b894dfb7b")
bias=struct.unpack("<16i",checked(work/"bias.i32","c256e75426d68dc3d48a266c42f8da378818dd2aceb9a30adba5baf84896fd98"))
P=checked(work/"corr.i32","fc043d4349277a6a5990d54726f3ef3049acf6341261b34bd4ce3b233dc15219")+checked(
    work/"quant.i32","bc791c390570be8e683754dad244fdb1e731e802ccdbd26fe04dade85278becd")
Qcpp=checked(work/"chelsea-cpp.i8","6e8e88da52601334ead7aab055104d3de496d4383864a5a3c2617571b4cdd853")
assert Aimg[0x1000:0x1c00]==X and Aimg[0x3400:0x34c0]==P
pr=struct.unpack("<48i",P)
def s8(x):return (x^128)-128
Aout=bytearray();Cout=bytearray();Qout=bytearray()
for j in range(16):
    row=W[27*j:27*(j+1)]+b"\x00"
    assert Aimg[0x2800+j:0x29c0:16]==row and Aimg[0x3000+j*28:0x3000+(j+1)*28]==row
    assert pr[j]==bias[j]+128*sum(map(s8,row))
for y,x in product((15,16),range(8,24)):
    px=bytes(X[(r*32+c)*3+k] for r,c,k in product(range(y-1,y+2),range(x-1,x+2),range(3)))
    Aout+=px+b"\x00"
    for j in range(16):
        pairs=list(zip(map(s8,px),map(s8,W[27*j:27*(j+1)]),strict=True))
        c=sum(a*b for a,b in pairs)
        z=bias[j]+sum((a+128)*b for a,b in pairs)
        assert z==c+pr[j]
        mult,shift=pr[16+j],-pr[32+j]
        assert 0<mult<2**31 and 7<=shift<=11
        hi=(max(0,z)*mult+(1<<30))>>31
        q=(min(255,(hi+(1<<(shift-1)))>>shift)-128)&255
        Qout.append(q)
        Cout+=struct.pack("<i",c)
assert Qout==b"".join(Qcpp[(y*32+8)*16:(y*32+24)*16] for y in (15,16))
for tag,buf in zip("ACQ",(Aout,Cout,Qout),strict=True):
    keep(f"oracle-{tag}.hex",buf.hex().encode()+b"\n")
for n in ("audit.py","compare.py","A-reference.json","results.json"):
    put(n,(pkg/n).read_bytes())
assert all(h((out/n).read_bytes())==d for n,d in measure.items())
print("T0 data-only stage: exact two images and three signed oracle outputs; no hardware inputs")
