"""Compact oracle: dense coordinates -> bus addresses, stream frames, C.

No imports from the RTL or previous DV reference. Each frame is an ordered
byte list; successive bytes in one aligned word share one reader access.
"""
from pathlib import Path
import random
import re
import struct


def signed(x):
    return x if x < 128 else x - 256


def cases():
    rows = (Path(__file__).parent / "shapes.h").read_text().splitlines()
    return [tuple(map(int, re.fullmatch(r"SHAPE\((\d+),(\d+),(\d+)\)", r).groups())) for r in rows]


def expected(mem, m, n, k):
    if not (1<=m<=32 and 1<=n<=32 and 1<=k<=128 and m*n<768):
        raise ValueError("shape outside this guarded test map")
    reads, frames, outputs = [], [], []
    def frame(addrs):
        prev = None
        for addr in addrs:
            aligned = addr & ~3
            if aligned != prev:
                reads.append((aligned, int.from_bytes(mem[aligned:aligned+4], "little")))
                prev = aligned
        for j in range(0,len(addrs),4):
            lanes = bytes(mem[t] for t in addrs[j:j+4])
            frames.append((int.from_bytes(lanes, "little"), (1<<len(lanes))-1, 0))

    for r in range(0,m,8):
        rows = range(r,min(r+8,m))
        for c in range(0,n,8):
            cols = range(c,min(c+8,n))
            for z in range(0,k,64):
                depth = range(z,min(z+64,k))
                if c==0 or len(rows)*k>512:
                    frame([0x1000+i*k+t for i in rows for t in depth])
                frame([0x2000+t*n+j for t in depth for j in cols])
            # Only the last B beat in the panel grants outputs.
            data, mask, _ = frames[-1]
            frames[-1] = data, mask, len(rows)*len(cols)
            for i in rows:
                for j in cols:
                    value = sum(signed(mem[0x1000+i*k+t])*signed(mem[0x2000+t*n+j])
                                for t in range(k))
                    last = int(i==rows[-1] and j==cols[-1])
                    outputs.append((i*n+j,value & 0xffffffff,last))
    if sorted(i for i,_,_ in outputs) != list(range(m*n)):
        raise ValueError("incomplete or duplicate output coordinates")
    a_count = sum(addr<0x2000 for addr,_ in reads)
    if (m,n,k) in {(7,32,73),(7,32,74)} and a_count != {73:138,74:544}[k]:
        raise ValueError("independent 511/518-byte anchor mismatch")
    return reads, frames, outputs


def make(raw, out, seed):
    rng = random.Random(seed)
    code = b"".join(struct.pack("<I", int(w,16)) for w in raw.read_text().splitlines())
    if len(code)!=16384:
        raise ValueError("boot image length")
    mem = bytearray(code)
    mem[0x1000:0x3000] = rng.randbytes(8192)
    mem[0x1000:0x1004] = bytes([128,127,255,0])
    mem[0x2000:0x2004] = bytes([127,128,0,255])
    (out / "image.hex").write_text("".join(f"{w:08x}\n" for w, in struct.iter_unpack("<I",mem)))
    summary=[]
    with (out / "oracle.txt").open("w") as f:
        print(4*len(cases()),file=f)
        for m,n,k in cases():
            reads, words, outputs=expected(mem,m,n,k)
            for irq in (0,1,0,1):
                print(m,n,k,irq,len(reads),len(words),file=f)
                for group in (reads,words,outputs):
                    for record in group:
                        print(*(f"{v:x}" for v in record),file=f)
                summary.append((m,n,k,irq,len(reads),len(words),len(outputs),
                                sum(t for _,_,t in outputs)))
    return summary
