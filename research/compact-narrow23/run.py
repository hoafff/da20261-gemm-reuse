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
CASES=(('pos',1,1,128),('neg',1,1,128),('mixed',3,5,128),('odd',7,16,73),('wide',16,25,65))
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
outbox=OUT/'images'; outbox.mkdir()
for tag,M,N,K in CASES:
    img=outbox/tag
    img.mkdir()
    images.demo(img,0,M,N,K)
    p=img/'demo0.bin'
    v=bytearray(p.read_bytes())
    if tag in ('pos','neg'):
        v[0x1000:0x1000+M*K]=bytes([128])*(M*K)
        v[0x2000:0x2000+K*N]=bytes([128 if tag=='pos' else 127])*(K*N)
    elif tag=='mixed':
        for i in range(M):
            for t in range(K):
                v[0x1000+i*K+t]=([-128,-127,126][i] if t<64 else [-128,127,64][i])&255
        for t in range(K):
            for j in range(N):
                v[0x2000+t*N+j]=([-128,127,-45,37,0][j] if t<64 else
                                  [127,-128,110,-73,-17][j])&255
    p.write_bytes(v)
    images.frame(img/'demo0',v)
    fw=images.software(M,N,K)[0]
    need(v[:len(fw)]==fw and len(fw)<=0xd00,'firmware untouched')
    print(f'FIXTURE {tag} {M}x{N}x{K} firmware={hashlib.sha256(fw).hexdigest()} '
          f'payload={sha(p)} image={sha(img/"demo0.mem")}',flush=True)

if fixtures_only:
    raise SystemExit(0)

(OUT/'tool.txt').write_text(subprocess.check_output(['verilator','--version'],text=True))
run([sys.executable,'-B',str(SD/'stage.py'),str(OUT/'gen')],FRONT,30,OUT/'stage.log')
for name,digest in [('fabric','0625e51e8aea518f7a09a682232bf4004caefe02268d6732d006eb18f6ba2723'),
                    ('soc','e68f4fb22b432fe6a79c3ed8eb87fee34f23de135ca6597ef2083e0cf69413e2')]:
    need(sha(OUT/'gen'/f'r4_boot_{name}.sv')==digest,'staged SHA '+name)

published=FRONT/'rtl/compact/r4_core.sv'
variant=OUT/'r4_core_narrow23.sv'
text=published.read_text()
original=text
for before,after in (
    ('logic signed [31:0] accum[0:15][0:3];','logic signed [22:0] accum[0:15][0:3];'),
    ('wire signed [32:0] updated[0:3];','wire signed [23:0] updated[0:3];'),
    ('wire signed [31:0] old_c','wire signed [22:0] old_c'),
    ('{old_c[31],old_c}', '{old_c[22],old_c}'),
    ('{{15{sums[u][17]}},sums[u]}','{{6{sums[u][17]}},sums[u]}'),
    ('updated[u][32]!=updated[u][31]','updated[u][23]!=updated[u][22]'),
    ('<=updated[u][31:0];','<=updated[u][22:0];'),
    ("last_panel && pack_last,4'hf,accum[pack_ctx][pack_lane]", 
     "last_panel && pack_last,4'hf,{9{accum[pack_ctx][pack_lane][22]}},accum[pack_ctx][pack_lane]"),
):
    text=replace(text,before,after)
variant.write_text(text)

fl=FRONT/'rtl/compact.f'
custom=OUT/'compact23.f'
custom.write_text(replace(fl.read_text(),'rtl/compact/r4_core.sv',str(variant)))
source=(SD/'sim/tb_pins.sv').read_text()
need(source.count('    initial begin\n')==1,'pin bench marker')
tb=OUT/'tb_pins.sv'
tb.write_text(source.split('    initial begin\n')[0]+(HERE/'host.svh').read_text())
print(f'SOURCE {COMMIT} manifests 35+38 old={sha(published)} narrow23={sha(variant)} '
      f'bench={sha(tb)} monitor={sha(HERE/"narrow.svh")}',flush=True)
cases=(('reboot',('pos','neg','odd')),('mixed',('mixed',)),('wide',('wide',)))
for pol in ('base','narrow23'):
    sub=OUT/pol
    sub.mkdir()
    args=['verilator','--binary','--timing','--assert','-j','3','--top-module','tb_pins',
          '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
          '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
          '--Mdir',str(sub/'obj'),'--timescale','1ns/1ps',f'-I{HERE}','standalone/sim/vendor_fix.vlt',
          '-DR4_MACRO_SIM','-f',str(fl if pol=='base' else custom),
          '../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
          '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',
          str(OUT/'gen/r4_boot_fabric.sv'),str(OUT/'gen/r4_boot_soc.sv'),
          str(SD/'rtl/r4_serial_boot.sv'),str(SD/'rtl/r4_standalone.sv'),str(tb)]
    print('BUILD '+pol,flush=True)
    (sub/'command.txt').write_text(shlex.join(args)+'\n')
    run(args,FRONT,180,sub/'build.log')
    for name,entries in cases:
        trial=sub/name
        trial.mkdir()
        mems=[outbox/tag/'demo0.mem' for tag in entries]
        args=[str(sub/'obj/Vtb_pins'),'+verilator+rand+reset+2','+verilator+seed+73']
        for j,mem in enumerate(mems):args.append(f'+TX{j+1 if j else ""}={mem}')
        before=list(map(sha,mems))
        run(args,trial,30,trial/'run.log')
        need(before==list(map(sha,mems)),'unchanged input')
        print(f'RAN {pol} {name} phase={sha(trial/"phase.trace")} events={sha(trial/"events.trace")}',flush=True)

