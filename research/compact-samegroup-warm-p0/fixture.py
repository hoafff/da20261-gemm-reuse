#!/usr/bin/env python3
"""Create one nominal RV32I image for all four raw-SoC C/D comparisons."""
from pathlib import Path
import struct,sys
OLD=(8,32,64,0x1000,0x2000,0x3000,0x2ffc,0x3400)
FRESH=(7,16,73,0x1800,0x2800,0x3800,0x37fc,0x39c0)
COOKIE=0x3ff0
scratch=0x3c00
def firmware():
    words=[]; asm=[]; marks={}; fixes=[]
    def emit(w,s):asm.append((len(words)*4,s));words.append(w)
    def mark(l):assert l not in marks;marks[l]=4*len(words)
    def it(op,d,f,a,x,s):
        assert -2048<=x<2048
        emit((x&0xfff)<<20|a<<15|f<<12|d<<7|op,s)
    def li(d,x):
        if -2048<=x<2048:it(0x13,d,0,0,x,f'li x{d},{x}');return
        y=(x+0x800)&~0xfff
        emit(y|d<<7|0x37,f'lui x{d},0x{y>>12:x}')
        if (x-y):it(0x13,d,0,d,x-y,f'addi x{d},x{d},{x-y}')
    def sw(d,a,x):
        assert -2048<=x<2048
        emit((x&0xfe0)<<20|d<<20|a<<15|2<<12|(x&31)<<7|0x23,f'sw x{d},{x}(x{a})')
    def lw(d,a,x):
        it(3,d,2,a,x,f'lw x{d},{x}(x{a})')
    def bf(reg,neq,label):
        fixes.append((len(words),reg,neq,label));emit(0,f'b{"ne" if neq else "eq"} x{reg},x0,{label}')
    li(1,0x40001000);li(2,0x4000);li(14,0x1000);li(15,1)
    lw(5,2,COOKIE-0x4000)
    bf(5,True,'fresh')
    sw(15,2,COOKIE-0x4000)
    for label,sh in [('old',OLD),('fresh',FRESH)]:
        mark(label)
        m,n,k,a,b,c,pre,post=sh
        for i,x in enumerate((m,n,k,a,b,c)):
            li(5,x);sw(5,1,0x20+4*i)
        sw(15,1,0x18)
        mark(label+'_poll')
        for i in range(8):
            lw(5,2,scratch-0x4000+4*i)
        lw(5,1,0x1c)
        it(0x13,5,7,5,2,'andi x5,x5,2')
        bf(5,False,label+'_poll')
        lw(5,1,0x3c)   # committed count (passively checked)
        lw(5,1,0x40)   # pending before W1C
        sw(15,1,0x40)
        li(8,0);li(6,c);li(7,m*n)
        li(10,pre);lw(5,10,0)
        mark(label+'_read')
        lw(5,6,0)
        emit(5<<20|8<<15|4<<12|8<<7|0x33,'xor x8,x8,x5')
        it(0x13,6,0,6,4,'addi x6,x6,4')
        it(0x13,7,0,7,-1,'addi x7,x7,-1')
        bf(7,True,label+'_read')
        li(10,post);lw(5,10,0)
        sw(8,14,-4);sw(0,14,-8)
        emit(0x6f,'jal x0,0')
    for i,reg,neq,label in fixes:
        x=marks[label]-4*i
        assert -4096<=x<4096 and not x%2
        words[i]=(x&0x1000)<<19|(x&0x7e0)<<20|(x&30)<<7|(x&0x800)>>4|reg<<15|int(neq)<<12|0x63
    assert 4*len(words)<0xd00
    return struct.pack('<'+'I'*len(words),*words),''.join(f'{p:04x} {w:08x} {s}\n' for (p,s),w in zip(asm,words,strict=True))
def make():
    data=bytearray(16384);rom,lst=firmware();data[:len(rom)]=rom
    spans=[(0,0x1000,'firmware'),(scratch,scratch+256,'ordinary scratch'),(COOKIE,COOKIE+4,'cookie')]
    for arm,(m,n,k,a,b,c,pre,post) in enumerate((OLD,FRESH)):
        for addr,size,name in ((a,m*k,'A'),(b,k*n,'B'),(c,m*n*4,'C'),(pre,4,'guard0'),(post,4,'guard1')):
            assert addr%4==0
            spans.append((addr,addr+(size+3)//4*4,f'{arm}/{name}'))
        data[a:a+m*k]=bytes((29*i+17*(i//k)+61*arm+19)%256 for i in range(m*k))
        data[b:b+k*n]=bytes((53*i+31*(i//n)+29*arm+77)%256 for i in range(k*n))
        data[c:c+4*m*n]=b'\xcc'*(4*m*n)
        for j,x in enumerate((pre,post)):struct.pack_into('<I',data,x,0x31a40079+(arm<<16)+(j<<8))
    for j in range(64):struct.pack_into('<I',data,scratch+4*j,(0xa25003bc+j*0x91e4aa)&0xffffffff)
    spans.sort()
    assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:])) and spans[-1][1]<=len(data)
    return bytes(data),lst,spans
if __name__=='__main__':
    out=Path(sys.argv[1]);out.mkdir()
    data,lst,spans=make()
    (out/'firmware.bin').write_bytes(data)
    (out/'firmware.hex').write_text(''.join(f'{i:08x}\n' for i, in struct.iter_unpack('<I',data)))
    (out/'listing.txt').write_text(lst)
    print('regions',spans)
