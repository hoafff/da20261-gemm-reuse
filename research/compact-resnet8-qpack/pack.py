#!/usr/bin/env python3
from pathlib import Path as P
from hashlib import sha256
import os,struct
assert __debug__
H=lambda x:sha256(x).hexdigest()
PINS={}
for ln in P(__file__).with_name('receipts.txt').read_text().splitlines():
    f=ln.split()
    if len(f)==2 and len(f[0])==64: PINS[f[1]]=f[0]
src=P(os.environ['SBASE'])
for v in ('byte','packed'):
    d=P(v); images={}
    for fn in ('firmware.bin','firmware.elf','firmware.nm','firmware.dump','tile.c'):
        p=d/fn; assert H(p.read_bytes())==PINS[p.as_posix()],p
    code=(d/'firmware.bin').read_bytes()
    assert len(code)==0xa78
    for a,mode in (('CPU',3),('D1',2)):
        n=f'M16-{a}.hex'
        txt=(src/n).read_bytes()
        assert H(txt)==PINS['strip-fixture/'+n]
        words=txt.splitlines()
        assert len(words)==4096 and all(len(x)==8 for x in words)
        x=struct.pack('<4096I',*(int(w,16) for w in words))
        assert x[0xf8c]==mode and x[0x3800:0x3a04]==b'\xa5'*516
        y=code+b'\xa5'*(0xf80-len(code))+x[0xf80:]
        assert len(y)==16384 and y[0xf80:]==x[0xf80:]
        images[a]=y
        data=''.join(f'{p:08x}\n' for p in struct.unpack('<4096I',y)).encode()
        assert H(data)==PINS[f'{v}/{n}']
        with (d/n).open('xb') as f: f.write(data)
    assert [i for i,(x,y) in enumerate(zip(images['CPU'],images['D1'])) if x!=y]==[0xf8c]
