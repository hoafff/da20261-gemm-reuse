#!/usr/bin/env python3
"""Isolated paired activity measurement; replay using Python 3 and Verilator."""
import hashlib,importlib.util,shlex,subprocess,sys
from pathlib import Path

COMMIT="8c96aaa2e2e9d520c77378043f3b15181ec75bae"
REPO=Path(sys.argv[1]).resolve()
OUT=Path(sys.argv[2]).resolve()
HERE=Path(__file__).resolve().parent
FRONT=REPO/'front-end'
SD=FRONT/'standalone'
M,N=7,16
KS=(73,74)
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
for k in KS:
    img=OUT/f'img{k}'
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
variant=OUT/'r4_standalone_reload.sv'
s=top.read_text()
variant.write_text(replace(s,'.RETAIN_A(1)', '.RETAIN_A(0)'))
need(sum(a!=b for a,b in zip(top.read_bytes(),variant.read_bytes(),strict=True))==1,'must change only one byte')
source=(SD/'sim/tb_pins.sv').read_text()
tb=OUT/'tb_pins.sv'
tb.write_text(replace(source, '\x60include "observe.svh"', '\x60include "activity.svh"'))
print(f'SOURCE {COMMIT} manifests 35+38 on={sha(top)} off={sha(variant)} '
      f'bench={sha(tb)} monitor={sha(HERE/"activity.svh")}',flush=True)

images_before={k:sha(OUT/f'img{k}/demo0.mem') for k in KS}
for r in (0,1):
    policy=OUT/f'retain{r}'; policy.mkdir()
    args=['verilator','--binary','--timing','--assert','-j','3','--top-module','tb_pins',
          '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
          '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
          '--Mdir',str(policy/'obj'),'--timescale','1ns/1ps',f'-I{HERE}','standalone/sim/vendor_fix.vlt',
          '-DR4_MACRO_SIM','-f','rtl/compact.f',
          '../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
          '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',
          str(OUT/'gen/r4_boot_fabric.sv'),str(OUT/'gen/r4_boot_soc.sv'),
          str(SD/'rtl/r4_serial_boot.sv'),str(top if r else variant),str(tb)]
    (policy/'command.txt').write_text(shlex.join(args)+'\n')
    print(f'BUILD RETAIN_A={r}',flush=True)
    run(args,FRONT,180,policy/'build.log')
    for k in KS:
        trial=policy/f'K{k}'; trial.mkdir()
        source=OUT/f'img{k}/demo0.mem'
        need(sha(source)==images_before[k],'shared picture must not change')
        args=[str(policy/'obj/Vtb_pins'),'+CASE=0','+BOUND=120000',
              '+verilator+rand+reset+2','+verilator+seed+73',f'+TX={source}']
        run(args,trial,30,trial/'run.log')
        need(sha(source)==images_before[k],'picture after run')
        print(f'RAN RETAIN_A={r} K={k} trace={sha(trial/"p0.trace")}',flush=True)

