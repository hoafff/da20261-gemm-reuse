"""Read normalized bitmaps and build each 16 KiB cold-boot input image."""
import csv
import hashlib
import io
import re
import struct
import subprocess
from zipfile import ZipFile

def read_test(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()=="0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0"
    with ZipFile(path) as z:
        source=z.read("optdigits-orig.windep.Z")
        rows=list(csv.reader(io.StringIO(z.read("optdigits.tes").decode())))
    text=subprocess.run(["gzip","-dc"],input=source,check=True,capture_output=True).stdout.decode("ascii").splitlines()
    first=next(i for i,s in enumerate(text) if re.fullmatch("[01]{32}",s))
    assert "Writer-independent test file" in text[:first]
    body=[s.strip() for s in text[first:] if s.strip()]
    assert len(body)==33*len(rows) and len(rows)==1797
    images=[]
    for i,row in enumerate(rows):
        group=body[33*i:33*i+33]
        assert int(group[-1])==int(row[-1]) and all(re.fullmatch("[01]{32}",s) for s in group[:32])
        images.append(b"".join(int(s,2).to_bytes(4,"big") for s in group[:32]))
    return images, [list(map(int,r)) for r in rows]


def bytes_i8(mat):
    return bytes(x & 255 for row in mat for x in row)


def ints(vals):
    return struct.pack(f"<{len(vals)}i",*vals)


def ram_image(firmware, weights, transposed, q, raw, truth, start, m, cpu, negative, *, preload_transposed=False):
    ram=bytearray([0xa5])*16384
    ram[:4096]=firmware.ljust(4096,b"\0")
    struct.pack_into("<6I",ram,0xf80,m,0,0,cpu,0,0)
    def put(addr,data):
        ram[addr:addr+len(data)]=data
    put(0x1800,weights[0])
    put(0x3000,weights[1])
    put(0x3140,ints(q["b1"]))
    put(0x31c0,ints(q["b2"]))
    if cpu==1 or preload_transposed:
        put(0x3280,transposed[0])
    if cpu in (1,4) or preload_transposed:
        put(0x3a80,transposed[1])
    if negative:
        k=next(i for i,x in enumerate(truth[start][:-1]) if x>0)
        ram[0x1800+32*k] ^= 1
        if cpu==1 or preload_transposed:
            # The same W1[k,0] is at packed offset 0*64+k.
            ram[0x3280+k] ^= 1
    group=raw[start:start+m]
    pixels=b"".join(image[y:y+4] for y in range(0,128,4) for image in group)
    put(0x2000,pixels)
    assert len(ram)==16384
    return ram
