#!/usr/bin/env python3
from pathlib import Path as P
from hashlib import sha256
import re,struct
assert __debug__
H=lambda b:sha256(b).hexdigest()
base={'_start':0,'main':0x542,'strip_begin':0x580,'strip_pack':0x5dc,'strip_compute':0x5fc,'strip_post':0x62e,
 'strip_consume':0x64c,'strip_commit':0x666,'strip_end':0x680,'im2col8':0x6a2,'cpu8':0x6fc,'quantize8':0x7a4,
 'consume8':0x9c0,'store_at_text_boundary':0xa30,'main.desc':0xa40,'__bss_start':0xa78,'__bss_end':0xac8,
 '__user_stack':0xd00,'__irq_stack':0xf80,'mailbox':0xf80,'__da20261_exit_word':0xff8,'__da20261_output_word':0xffc,'__operand_floor':0x1000,'__ram_end':0x4000}
parts={}; expected={'byte':(0x7ba,0x814,0x9c4),'packed':(0x7c6,0x82e,0x9c4)}
for variant in ('byte','packed'):
 pt=P(variant); p=(pt/'firmware.bin').read_bytes()
 assert p[-56:]==struct.pack('<14I',8,16,28,0x1c00,0x2800,0x2000,8192,16,16,28,0x1c00,0x2800,0x2000,8192)
 e=(pt/'firmware.elf').read_bytes();assert e[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',e,18)[0]==243
 sy={n:int(x,16) for x,_,n in (r.split() for r in (pt/'firmware.nm').read_text().splitlines())}
 assert {k:sy[k] for k in base}==base and len(p)==sy['__bss_start']
 assert sy['__bss_end']+512<=sy['__user_stack'] and sy['__irq_stack']-sy['__user_stack']>=256
 instructions={}
 for ln in (pt/'firmware.dump').read_text().splitlines():
  m=re.match(r'\s*([a-f0-9]+):\s+([a-f0-9]{4}(?:[a-f0-9]{4})?)\s+(.+)',ln)
  if m:
   x,w,op=m.groups();x=int(x,16)
   assert p[x:x+len(w)//2]==bytes.fromhex(w)[::-1]
   instructions[x]=(int(w,16),op.split()[0],op)
 parts[variant]=(p,sy,instructions)
 u,sw,lw=expected[variant]; q=base['quantize8'];c=base['consume8']
 qi=lambda op:[pc for pc,(_,i,_) in instructions.items() if q<=pc<c and i==op]
 ci=lambda op:[pc for pc,(_,i,_) in instructions.items() if c<=pc<base['store_at_text_boundary'] and i==op]
 assert sum(w&0xfe00707f==0x02001033 for pc,(w,op,ln) in instructions.items() if q<=pc<c)==1
 assert not any(w&0xfe00707f==0x02000033 for pc,(w,op,ln) in instructions.items() if q<=pc<c)
 assert not (qi('jal') or qi('jalr') or ci('jal') or ci('jalr'))
 if variant=='byte':
  assert qi('sb')==[sw] and qi('sw')==[]
  assert len(qi('lw'))==4 and ci('lbu')==[lw] and ci('lw')==[]
 else:
  assert qi('sb')==[] and qi('sw')==[0x7a6,sw] and len(qi('lw'))==5
  assert ci('lbu')==[] and ci('lw')==[lw]
  assert '(sp)' in instructions[0x7a6][2] and '(sp)' in instructions[0x83a][2]
  assert '0x7c6 ' in instructions[0x836][2] and '0x9c4 ' in instructions[0x9f8][2]
 assert int(instructions[u][1]=='slli')==1 and u%4==2 and lw%4==0
 assert p[0x580:0x582]==b'\1\0'
 assert sy['strip_post']==0x62e and sy['strip_consume']==0x64c and sy['strip_commit']==0x666
 print(variant,H(p),'bytes',len(p),'loop PC',hex(u),'store PC',hex(sw),'consumer Q load PC',hex(lw),
       'static expected per 128 Q output slice',128 if variant=='byte' else 32,'writes and reads')
b,sb,ib=parts['byte'];w,sw,iw=parts['packed']
assert sb==sw
assert b[:0x7a4]==w[:0x7a4] and b[0xa30:]==w[0xa30:]
assert all(ib[k]==iw[k] for k in (0x638,0x63c,0x654,0x658,0x65c))
# Symbolic one-bit response basis for shift/OR pack and lane unroll.
def pack(xs):
 word=0xcedcba98
 for x in xs:word=(word>>8)|(x<<24)
 return word
for k in range(32):
 x=1<<k;xs=x.to_bytes(4,'little')
 assert x==pack(xs)
assert pack(bytes(4))==0 and pack(bytes([255])*4)==0xffffffff
assert len([a for a in range(0x3800,0x3a00,4)])==128
print('PASS identical all symbols/callers, pre/post code/description, no boot; loop target residues 2 (quant) and 0 (read)')
