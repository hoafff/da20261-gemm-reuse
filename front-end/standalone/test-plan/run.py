"""One bounded ABA sequence via the published standalone pins, with a simulator host."""
import hashlib,struct,sys,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
repo=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
front=repo/'front-end'
d=front/'standalone'
def must(ok,error):
    if not ok:raise ValueError(error)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def launch(args,cwd,limit,log):
    with (out/log).open('w') as f:
        subprocess.run(args,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=limit)

manifest=(d/'SHA256SUMS').read_bytes()
must(hashlib.sha1(b'blob '+str(len(manifest)).encode()+b'\0'+manifest).hexdigest()=='4e333807f85bf6d9e743a9c22266663e06f55be1','7805211 standalone manifest')
for root,rows,n in [(d,manifest.decode(),35),(repo,(d/'BASE.sha256').read_text(),38)]:
    must(len(rows.splitlines())==n,'file count')
    for row in rows.splitlines():
        h,f=row.split()
        must(sha(root/f)==h,f)
out.mkdir()
launch([sys.executable,'-B',str(d/'stage.py'),str(out/'gen')],front,30,'stage.log')
must(sha(out/'gen/r4_boot_fabric.sv')=='0625e51e8aea518f7a09a682232bf4004caefe02268d6732d006eb18f6ba2723','fabric')
must(sha(out/'gen/r4_boot_soc.sv')=='e68f4fb22b432fe6a79c3ed8eb87fee34f23de135ca6597ef2083e0cf69413e2','soc')
launch([sys.executable,'-B',str(d/'image.py'),str(out)],front,30,'image.log')
must(sha(out/'demo1.bin')=='c6710417ff2d48f663ca1484bd4b4596f96116de8b2b889b0848fa76444060e8','demo1')
for tag,h in [('A','9da1dc8fe3fecac8f4108bfb3e877fb4b3630e26ba49e1aa5a8ab3bcbcac4f99'),
              ('B','e2a8fb146ccbab932ab730a39143c539f0066b48a538a71052b76faa775695d1')]:
    v=bytearray((out/'demo1.bin').read_bytes())
    for bank in range(8):
        for t in range(0x100,(0x300 if bank==1 else 0x700),4):
            addr=bank*2048+t
            j=addr//4
            must(v[addr:addr+4]==bytes(4),'padding')
            pat=(j<<16)|(0xffff^j)
            v[addr:addr+4]=struct.pack('<I',pat if tag=='A' else 0xffffffff^pat)
    if tag=='B':v[0x1000]=214 # -42 signed, original +42
    img=out/(tag+'.bin')
    img.write_bytes(v)
    must(sha(img)==h,'expected frame '+tag)
    launch([sys.executable,'-B',str(d/'image.py'),str(out/tag),'--firmware',str(img)],front,30,'frame'+tag+'.log')
    (out/(tag+'.mem')).write_bytes((out/tag/'host.mem').read_bytes())
orig=(d/'sim/tb_pins.sv').read_text()
must(orig.count('    initial begin\n')==1,'expected host template')
tb=orig.split('    initial begin\n')[0]+(here/'aba.svh').read_text()
must('dut.' not in tb and '`include' not in tb and tb.count('r4_standalone dut(.*);')==1,'pin scope')
temp=out/'tb_pins.sv'
temp.write_text(tb)
ver=subprocess.check_output(['verilator','--version'],text=True)
(out/'version.txt').write_text(ver)
print('source=78052111dd0b23635c515db0ab738fb2ef0bf2a8 standalone=35 base=38 staged_TB='+sha(temp),flush=True)
args=['verilator','--binary','--timing','--assert','-j','3','--top-module','tb_pins',
    '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
    '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
    '--Mdir',str(out/'obj'),'--timescale','1ns/1ps','-Istandalone/sim','standalone/sim/vendor_fix.vlt',
    '-DR4_MACRO_SIM','-DBOOT_BLACK_BOX','-f','rtl/compact.f',
    '../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
    '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',
    str(out/'gen/r4_boot_fabric.sv'),str(out/'gen/r4_boot_soc.sv'),
    'standalone/rtl/r4_serial_boot.sv','standalone/rtl/r4_standalone.sv',str(temp)]
launch(args,front,300,'build.log')
launch([str(out/'obj/Vtb_pins'),'+verilator+rand+reset+2','+verilator+seed+73'],out,120,'run.log')
print((out/'run.log').read_text().split('THREE_FRAMES_COMPLETE')[0],flush=True)
