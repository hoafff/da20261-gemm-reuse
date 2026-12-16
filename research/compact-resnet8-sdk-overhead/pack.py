#!/usr/bin/env python3
from hashlib import sha256
from pathlib import Path as P
import struct
assert __debug__
H=lambda b:sha256(b).hexdigest()
def unpackhex(path):
    words=path.read_bytes().splitlines()
    assert len(words)==4096 and all(len(w)==8 for w in words)
    return struct.pack('<4096I',*(int(w,16) for w in words))
pins={}
for row in P(__file__).with_name('receipts.txt').read_text().splitlines():
    fields=row.split()
    if len(fields)==2 and len(fields[0])==64: pins[fields[1]]=fields[0]
for n in ('N4','N8'):
    d0=P('old')/n; d1=P('new')/n
    for d in (d0,d1):
        for name in ('firmware.elf','firmware.bin'):
            f=d/name
            assert H(f.read_bytes())==pins[f.as_posix()], f
    p0=(d0/'firmware.bin').read_bytes(); p1=(d1/'firmware.bin').read_bytes()
    assert len(p0)==0x6f8 and len(p1)==0x71c
    prev=unpackhex(d0/'gemm.hex')
    assert H(prev)==pins[f'old/{n}/gemm.raw']
    assert prev[:len(p0)]==p0 and prev[len(p0):0xf80]==b'\xa5'*(0xf80-len(p0))
    assert prev[0xf80:0x1000]==bytes(128)
    mem=p1+prev[len(p1):]
    assert len(mem)==16384 and mem[0xf80:]==prev[0xf80:]
    assert H(mem)==pins[f'new/{n}/gemm.raw']
    dst=d1/'gemm.hex'
    with dst.open('x') as fo:
        fo.writelines(f'{word:08x}\n' for word in struct.unpack('<4096I',mem))
    assert unpackhex(dst)==mem
