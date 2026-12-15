#!/usr/bin/env python3
"""Four exact pin-fed builds, one per preregistered 2x2 point."""
import hashlib,importlib.util,shlex,subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent
REPO,OUT=(Path(q).resolve() for q in sys.argv[1:3])
F=REPO/'front-end'
SD=F/'standalone'
SHAPES=((8,8,64),(8,32,64),(1,10,32),(7,16,73),(16,25,65),(1,1,1),(7,16,74),(1,7,3),(7,1,3))
SIGNED=(('pos',1,1,128),('neg',1,1,128),('mixed',3,5,128),('odd',7,16,73),('wide',16,25,65))
ARMS=(('W32off','r32',0),('W32on','r32',1),('W23off','r23',0),('W23on','r23',1))
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def run(opts,cwd,p,secs):
    with p.open('x') as f:subprocess.run(opts,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=secs)
def edit(x,y,z):
    assert x.count(y)==1,y
    return x.replace(y,z)
base=((REPO,'BASE.sha256',38,'8ca8ed0e9fd13e058f91a97124fa59f50971169e'),
      (SD,'SHA256SUMS',35,'4e333807f85bf6d9e743a9c22266663e06f55be1'))
for address,name,count,expected in base:
    m=SD/name
    assert blob(m)==expected
    rows=m.read_text().splitlines();assert len(rows)==count
    for l in rows:
        a,p=l.split();assert h(address/p)==a,p
CORE={n:H/'composed'/f'{n}.sv' for n in ('r32','r23')}
assert h(CORE['r32'])=='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
assert h(CORE['r23'])=='73fb3c65dc8658023186c72d2794d306b87d531b1f01faa3dd8cc38909b473c8'
M=H/'monitors'
for n,dig in {
    'phase-and-memory.svh':'07583d9a70a5d3703c211b88bc06014f2d200705602b83f0da10d28809eeeefc',
    'narrow.svh':'468e052039f9a04a8e5f2d768a1b1de2942752014ebb92c316470f51ae443a92',
    'host.svh':'8c72790487c1f2420b76394769e2bbe8190a396ef361136cb48bb576b398da1f'}.items():
    assert h(M/n)==dig,n
OUT.mkdir()
spec=importlib.util.spec_from_file_location('images',SD/'image.py')
images=importlib.util.module_from_spec(spec);spec.loader.exec_module(images)
for domain, fixtures in (('geom',[('-'.join(map(str,q)),*q) for q in SHAPES]),('images',SIGNED)):
    dest=OUT/domain;dest.mkdir()
    for tag,m,n,k in fixtures:
        p=dest/tag;p.mkdir()
        images.demo(p,0,m,n,k)
        if domain=='images':
            f=p/'demo0.bin';v=bytearray(f.read_bytes())
            if tag in ('pos','neg'):
                v[0x1000:0x1000+m*k]=bytes([128])*(m*k)
                v[0x2000:0x2000+k*n]=bytes([128 if tag=='pos' else 127])*(k*n)
            elif tag=='mixed':
                for i in range(m):
                    for t in range(k):
                        v[0x1000+i*k+t]=([-128,-127,126][i] if t<64 else [-128,127,64][i])&255
                for t in range(k):
                    for j in range(n):
                        v[0x2000+t*n+j]=([-128,127,-45,37,0][j] if t<64 else [127,-128,110,-73,-17][j])&255
            f.write_bytes(v)
            images.frame(p/'demo0',v)
        print('IMAGE',domain,tag,h(p/'demo0.bin'),h(p/'demo0.mem'),flush=True)
run([sys.executable,'-B',str(SD/'stage.py'),str(OUT/'gen')],F,OUT/'stage.log',30)
gen=OUT/'gen'
base_soc=gen/'r4_boot_soc.sv'
for src,sha in [(gen/'r4_boot_fabric.sv','0625e51e8aea518f7a09a682232bf4004caefe02268d6732d006eb18f6ba2723'),
                (base_soc,'e68f4fb22b432fe6a79c3ed8eb87fee34f23de135ca6597ef2083e0cf69413e2')]:
    assert h(src)==sha
boot_soc=gen/'r4_boot_soc_factorial.sv'
boot_soc.write_text(edit(base_soc.read_text(),'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core (',
                     'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A), .SAMEGROUP_AB(\x60SG_AB_MODE)) core ('))
cut='    initial begin\n'
x=(SD/'sim/tb_pins.sv').read_text();assert x.count(cut)==1
tb=OUT/'tb_pins.sv';tb.write_text(x.split(cut)[0]+edit((M/'host.svh').read_text(),'\x60include "narrow.svh"','\x60include "combined.svh"'))
n=(M/'narrow.svh').read_text();assert n.count('\ninteger ef;')==1
(OUT/'combined.svh').write_text((M/'phase-and-memory.svh').read_text()+n[n.index('\ninteger ef;'):]+(M/'pack-check.svh').read_text())
print('RECIPE',h(tb),h(OUT/'combined.svh'),subprocess.check_output(['verilator','--version'],text=True).strip(),flush=True)
for arm,kind,mode in ARMS:
    p=OUT/arm;p.mkdir()
    fl=p/'compact.f';fl.write_text(edit((F/'rtl/compact.f').read_text(),'rtl/compact/r4_core.sv',str(CORE[kind])))
    args=['verilator',f'-DSG_AB_MODE={mode}',f'-DWIDE_ACC={32 if kind=="r32" else 23}',
          '--binary','--timing','--assert','-j','3','--top-module','tb_pins',
          '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
          '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
          '--Mdir',str(p/'obj'),'--timescale','1ns/1ps',f'-I{OUT}','standalone/sim/vendor_fix.vlt',
          '-DR4_MACRO_SIM','-f',str(fl),'../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
          '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',str(gen/'r4_boot_fabric.sv'),str(boot_soc),
          str(SD/'rtl/r4_serial_boot.sv'),str(SD/'rtl/r4_standalone.sv'),str(tb)]
    (p/'command.txt').write_text(shlex.join(args)+'\n')
    print('BUILD',arm,flush=True)
    run(args,F,p/'build.log',180)
    cases=[(key,[OUT/'geom'/key/'demo0.mem']) for key in ('-'.join(map(str,q)) for q in SHAPES)]
    for name,entries in (('reboot',('pos','neg','odd')),('mixed',('mixed',)),('wide',('wide',))):
        cases.append((name,[OUT/'images'/z/'demo0.mem' for z in entries]))
    for name,files in cases:
        q=p/name;q.mkdir()
        args=[str(p/'obj/Vtb_pins'),'+verilator+rand+reset+2','+verilator+seed+73']+[
            f'+TX{i+1 if i else ""}={m}' for i,m in enumerate(files)]
        old=list(map(h,files));run(args,q,q/'run.log',30);assert list(map(h,files))==old
        print('PIN',arm,name,h(q/'phase.trace'),h(q/'memory.trace'),flush=True)
