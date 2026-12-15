#!/usr/bin/env python3
"""Build exact pinned two raw-SoC instances and run two controls only."""
import hashlib,re,sys,shlex,subprocess
from pathlib import Path
REPO,C,D,OUT=map(lambda x:Path(x).resolve(),sys.argv[1:5])
H=Path(__file__).resolve().parent
F=REPO/'front-end'
G=F/'standalone'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def run(argv,wd,fn,sec):
    with fn.open('x') as f:subprocess.run(argv,cwd=wd,stdout=f,stderr=subprocess.STDOUT,timeout=sec,check=True)
assert blob(G/'BASE.sha256')=='8ca8ed0e9fd13e058f91a97124fa59f50971169e'
assert blob(G/'SHA256SUMS')=='4e333807f85bf6d9e743a9c22266663e06f55be1'
for base,f,count in [(REPO,G/'BASE.sha256',38),(G,G/'SHA256SUMS',35)]:
    rows=f.read_text().splitlines()
    assert len(rows)==count
    for l in rows:
        h,p=l.split()
        assert sha(base/p)==h,p
assert sha(C)=='295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897'
assert sha(D)=='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
soc=(F/'rtl/soc/r4_soc.sv').read_text()
old='r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core ('
new='r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A), .SAMEGROUP_AB(1)) core ('
assert soc.count(old)==1
OUT.mkdir()
common=OUT/'r4_soc_trial.sv'
common.write_text(soc.replace(old,new))
print('35+38 SHA and pinned C/D',sha(C),sha(D),'SoC instance substitution',sha(common),flush=True)
fl=(F/'rtl/compact.f').read_text()
assert fl.count('rtl/compact/r4_core.sv\n')==1 and fl.count('rtl/soc/r4_soc.sv\n')==1
buildargs=['verilator','--binary','--timing','--assert','--top-module','tb_warm','-j','3',
           '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
           '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
           '--timescale','1ns/1ps','standalone/sim/vendor_fix.vlt','-DR4_MACRO_SIM']
vendors=['../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
         '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v']
for arm,src in [('C',C),('D',D)]:
    p=OUT/arm;p.mkdir()
    f=p/'files.f'
    f.write_text(fl.replace('rtl/compact/r4_core.sv\n',str(src)+'\n').replace('rtl/soc/r4_soc.sv\n',str(common)+'\n'))
    cmd=buildargs+['--Mdir',str(p/'obj'),'-f',str(f)]+vendors+[str(H/'tb_warm.sv')]
    (p/'build-command.txt').write_text(shlex.join(cmd)+'\n')
    print('BUILD',arm,flush=True)
    run(cmd,F,p/'build.log',180)
    image=H/'fixture/firmware.hex'
    assert sha(image)=='3a37a82695ef5fa3a93fa93f455bf028dcc939d5dac3804fb9f1bfed3140a78f'
    run([str(p/'obj/Vtb_warm'),f'+IMAGE={image}','+verilator+rand+reset+2','+verilator+seed+73'],p,p/'control.log',30)
    print('CONTROL',arm,sha(p/'control.log'),flush=True)
