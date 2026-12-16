from pathlib import Path as P
from hashlib import sha256
H=lambda x:sha256(x).hexdigest()
l=P('original.ld').read_text()
assert H(l.encode())=='297522ea8ccd9d4ea6b38f9c14b6d9003ea1c4fb1ffd59bdc9f7141c6cfda5d5'
a='        KEEP(*(.init)) *(.text .text.*) KEEP(*(.boundary))\n        . = ALIGN(4); __guard_start = .; __guard_end = .;'
b='''        KEEP(*(.init)) *(.text .text.*)
        . = 0x7a4;
        KEEP(*(.qpack_quantize))
        . = 0x9c0;
        KEEP(*(.qpack_consume))
        . = 0xa30;
        KEEP(*(.boundary))
        . = 0xa40;
        __guard_start = .; __guard_end = .;'''
assert l.count(a)==1
P('locked.ld').write_text(l.replace(a,b))
s=P('one-mulh.c').read_text()
assert H(s.encode())=='1b9b11347c71e07cceacd020c42c2569a67bcf9453cf0272523a508062b1383d'
for x in ('quantize','consume'):
 k=f'NOINLINE static {("void" if x=="quantize" else "unsigned")} {x}8'
 assert s.count(k)==1
 s=s.replace(k,f'__attribute__((section(".qpack_{x}"))) {k}')
P('byte/tile.c').write_text(s)
q0=s.index('NOINLINE static void quantize8')
q1=s.index('__attribute__((section(".qpack_consume")))')
x=s[q0:q1]
kx=' const int32_t *p=(const int32_t*)P;'
x=x.replace(kx,kx+'\n uint32_t wacc=0;')
x=x.replace('   q[i]=(int8_t)((int)y-128);','''   wacc=(wacc>>8)|((uint32_t)(uint8_t)((int)y-128)<<24);
   if ((i&3u)==3u) ((volatile uint32_t *)q)[i>>2]=wacc;''')
x=x.replace('NOINLINE static void quantize8(const volatile int32_t *c,volatile int8_t *q)', 'NOINLINE static void quantize8(const volatile int32_t *c,volatile int8_t *q)')
c0=' for(unsigned i=0;i<128;i++)h=(h<<5)+h+q[i];'
c1=''' for(unsigned i=0;i<32;i++){
   uint32_t word=((const volatile uint32_t *)q)[i];
   h=(h<<5)+h+(word&255u);
   h=(h<<5)+h+((word>>8)&255u);
   h=(h<<5)+h+((word>>16)&255u);
   h=(h<<5)+h+(word>>24);
 }'''
assert s.count(c0)==1 and s[q0:q1].count('   q[i]=(int8_t)((int)y-128);')==1 and c0 not in x
candidate=(s[:q0]+x+s[q1:]).replace(c0,c1)
P('packed/tile.c').write_text(candidate)
