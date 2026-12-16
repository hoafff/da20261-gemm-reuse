#!/usr/bin/env python3
from pathlib import Path as P
import hashlib,struct
assert __debug__
H=lambda b:hashlib.sha256(b).hexdigest()
pins={}
for line in P(__file__).with_name('receipts.txt').read_text().splitlines():
    xs=line.split()
    if len(xs)==2 and len(xs[0])==64: pins[xs[1]]=xs[0]
for v in ('old','new'):
    for n in ('firmware.bin','firmware.elf','firmware.nm','firmware.dump'):
        f=P(v)/n; assert H(f.read_bytes())==pins[f.as_posix()]
p,q=P('old/firmware.bin').read_bytes(),P('new/firmware.bin').read_bytes()
assert len(p)==0x888 and len(q)==0x87c
images={}
for a,mode in (('CPU',3),('D1',2)):
    n=f'M16-{a}.hex'
    text=(P('old')/n).read_bytes()
    assert H(text)==pins[f'old/{n}']
    mem=struct.pack('<4096I',*(int(w,16) for w in text.splitlines()))
    assert mem[:len(p)]==p and mem[0xf8c]==mode
    assert mem[len(p):0xf80]==b'\xa5'*(0xf80-len(p))
    new=q+b'\xa5'*(0xf80-len(q))+mem[0xf80:]
    assert len(new)==16384 and new[0xf80:]==mem[0xf80:]
    images[a]=new
    hextext=''.join(f'{w:08x}\n' for w in struct.unpack('<4096I',new)).encode()
    assert H(hextext)==pins[f'new/{n}']
    with (P('new')/n).open('xb') as fo: fo.write(hextext)
assert [i for i,(a,b) in enumerate(zip(images['CPU'],images['D1'])) if a!=b]==[0xf8c]
