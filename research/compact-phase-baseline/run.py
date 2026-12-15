#!/usr/bin/env python3
"""Isolated paired activity measurement; replay using Python 3 and Verilator."""
import hashlib,importlib.util,shlex,subprocess,sys
from pathlib import Path

COMMIT="508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb"
REPO=Path(sys.argv[1]).resolve()
OUT=Path(sys.argv[2]).resolve()
HERE=Path(__file__).resolve().parent
FRONT=REPO/'front-end'
SD=FRONT/'standalone'
SHAPES=((8,8,64),(8,32,64),(1,10,32),(7,16,73),(16,25,65),(1,1,1))
if len(sys.argv) not in (3,4) or (len(sys.argv)==4 and sys.argv[3]!='--fixtures-only'):
    raise SystemExit('usage: run.py PINNED_REPO FRESH_OUTPUT [--fixtures-only]')
fixtures_only = len(sys.argv)==4
def need(ok, msg):
    if not ok: raise ValueError(msg)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,cwd,seconds,log):
    with log.open('w') as f:
        subprocess.run(args,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=seconds)
def replace(s,a,b):
    need(s.count(a)==1,'unique edit: '+a)
    return s.replace(a,b)

manifest=(SD/'SHA256SUMS').read_bytes()
need(hashlib.sha1(b'blob '+str(len(manifest)).encode()+b'\0'+manifest).hexdigest()=='4e333807f85bf6d9e743a9c22266663e06f55be1','pinned standalone manifest')
for root,rows,count in [(SD,manifest.decode(),35),(REPO,(SD/'BASE.sha256').read_text(),38)]:
    need(len(rows.splitlines())==count,'manifest count')
    for row in rows.splitlines():
        h,name=row.split()
        need(sha(root/name)==h,'source mismatch '+name)
OUT.mkdir()
spec=importlib.util.spec_from_file_location('images',SD/'image.py')
images=importlib.util.module_from_spec(spec); spec.loader.exec_module(images)
for M,N,k in SHAPES:
    img=OUT/f'{M}-{N}-{k}'
    img.mkdir()
    images.demo(img,0,M,N,k)
    fw=images.software(M,N,k)[0]
    payload=(img/'demo0.bin').read_bytes()
    need(payload[:len(fw)]==fw and len(fw)<=0xd00,'firmware footprint')
    print(f'FIXTURE {M}x{N}x{k} firmware={hashlib.sha256(fw).hexdigest()} '
          f'payload={sha(img/"demo0.bin")} frame={sha(img/"demo0.frame")}',flush=True)

if fixtures_only:
    raise SystemExit(0)

(OUT/'tool.txt').write_text(subprocess.check_output(['verilator','--version'],text=True))
run([sys.executable,'-B',str(SD/'stage.py'),str(OUT/'gen')],FRONT,30,OUT/'stage.log')
for name,digest in [('fabric','0625e51e8aea518f7a09a682232bf4004caefe02268d6732d006eb18f6ba2723'),
                    ('soc','e68f4fb22b432fe6a79c3ed8eb87fee34f23de135ca6597ef2083e0cf69413e2')]:
    need(sha(OUT/'gen'/f'r4_boot_{name}.sv')==digest,'staged SHA '+name)

top=SD/'rtl/r4_standalone.sv'
source=(SD/'sim/tb_pins.sv').read_text()
tb=OUT/'tb_pins.sv'
tb.write_text(replace(source, '\x60include "observe.svh"', '\x60include "phase.svh"'))
print(f'SOURCE {COMMIT} manifests 35+38 rtl={sha(top)} bench={sha(tb)} monitor={sha(HERE/"phase.svh")}',flush=True)

args=['verilator','--binary','--timing','--assert','-j','3','--top-module','tb_pins',
      '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
      '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
      '--Mdir',str(OUT/'obj'),'--timescale','1ns/1ps',f'-I{HERE}','standalone/sim/vendor_fix.vlt',
      '-DR4_MACRO_SIM','-f','rtl/compact.f',
      '../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
      '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',
      str(OUT/'gen/r4_boot_fabric.sv'),str(OUT/'gen/r4_boot_soc.sv'),
      str(SD/'rtl/r4_serial_boot.sv'),str(top),str(tb)]
(OUT/'command.txt').write_text(shlex.join(args)+'\n')
print('BUILD exact standalone baseline + passive monitor',flush=True)
run(args,FRONT,180,OUT/'build.log')
for m,n,k in SHAPES:
    trial=OUT/f'{m}-{n}-{k}'
    image=trial/'demo0.mem'
    src_sha=sha(image)
    args=[str(OUT/'obj/Vtb_pins'),'+CASE=0','+BOUND=120000',
          '+verilator+rand+reset+2','+verilator+seed+73',f'+TX={image}']
    run(args,trial,30,trial/'run.log')
    need(sha(image)==src_sha,'image after run')
    print(f'RAN {m}x{n}x{k} trace={sha(trial/"phase.trace")}',flush=True)

