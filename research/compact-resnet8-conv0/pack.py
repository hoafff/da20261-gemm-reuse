# Regenerate only RAM inputs; no intermediate A/C/Q tensors are preloaded.
from pathlib import Path as P
import hashlib, json, struct
assert __debug__, "Use Python without -O"
A=P('work')
summary=json.loads(P('summary.json').read_text())
firm=P('firmware.bin').read_bytes()
assert hashlib.sha256(firm).hexdigest()==summary['sha256']['firmware.bin']
def source(name,mode):
 mem=bytearray([165])*16384
 mem[:len(firm)]=firm;mem[0xf80:0x1000]=bytes(128)
 struct.pack_into('<I',mem,0xf8c,int(mode=='cpu'))
 for i,f,n in [(0x1000,name+'-input.i8',3072),(0x2800,'W.i8',448),(0x3000,'Wt.i8',448),(0x3400,'corr.i32',64),(0x3440,'quant.i32',128)]:
  b=(A/f).read_bytes();assert len(b)==n and i%8==0
  mem[i:i+n]=b
 for a,n in [(0x1c00,448),(0x2000,1024),(0x3800,256)]:assert mem[a:a+n]==bytes([165])*n
 assert len(mem)==16384
 return mem
for name in ('chelsea','coffee'):
 for mode in ('cpu','gemm'):
  key=name+'-'+mode
  mem=source(name,mode)
  assert hashlib.sha256(mem).hexdigest()==summary['boots'][key]['ram_initial_sha256']
  P(key+'.hex').write_text(''.join('%08x\n'%v for v in struct.unpack('<4096I',mem)))
