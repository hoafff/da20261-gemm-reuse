"""Paired front-end synthesis; no CTS/routing or PVT sign-off claim."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

here = Path(__file__).resolve().parent
fe = here.parent
root = fe.parent
p = argparse.ArgumentParser()
p.add_argument('output', type=Path, help='new output directory')
p.add_argument('--tech', type=Path, default=root/'back-end/tech/sky130')
a = p.parse_args()
tech = a.tech.resolve()
out = a.output.resolve()
out.mkdir(parents=True, exist_ok=False)
lib = tech/'lib/sky130_ss_1.62_125_nldm.lib'
lef = tech/'lef/sky130_scl_9T.lef'
models = [root/'vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
          root/'vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v']
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
subprocess.run([sys.executable, str(here/'stage.py'), str(out/'gen')], check=True)
lib_masters=set(re.findall(r'^MACRO\s+(\S+)',lef.read_text(),re.M))
for top in ('r4_soc','r4_standalone'):
    work = out/top
    work.mkdir()
    for d, f in [('rtl',fe/'rtl'),('gen',out/'gen'),('extra',here/'rtl'),('ss.lib',lib)]:
        (work/d).symlink_to(f)
    for m in models:
        (work/m.name).symlink_to(m)
    libs = ' '.join(m.name for m in models)
    if top=='r4_soc':
        batch = '-G A_ONLY=1 -G RETAIN_A=1 -G DMA_E1=1 -f rtl/compact.f'
    else:
        batch = ('-f rtl/compact.f gen/r4_boot_fabric.sv gen/r4_boot_soc.sv '
                 'extra/r4_serial_boot.sv extra/r4_standalone.sv')
    script = f"""read_verilog -lib {libs}
read_slang --keep-hierarchy --top {top} {batch}
hierarchy -check -top {top}
synth -top {top} -flatten -noabc -noshare
scc -expect 0
dfflibmap -liberty ss.lib
abc -D 12000 -liberty ss.lib
clean
write_verilog -noattr -noexpr {top}.v
design -reset
read_liberty -lib ss.lib
read_verilog -lib {libs}
read_verilog {top}.v
hierarchy -check -top {top}
check -assert
tee -o cells.json stat -json -liberty ss.lib
"""
    (work/'mapping.ys').write_text(script)
    subprocess.run(['yosys','-Q','-T','-q','-l','yosys.log','mapping.ys'],cwd=work,check=True)
    stats = json.loads((work/'cells.json').read_text())['modules']['\\'+top]
    counts = dict(stats['num_cells_by_type'])
    macros = {m.stem:counts.pop(m.stem,0) for m in models}
    if list(macros.values()) != [1,8] or not counts or set(counts)-lib_masters:
        raise SystemExit(f'check library inventory: {macros} {set(counts)-lib_masters}')
    summary = dict(top=top, tool=subprocess.check_output(['yosys','-V'],text=True).strip(),
                   ss_lib=sha(lib), lef=sha(lef), script=sha(work/'mapping.ys'),
                   netlist=sha(work/(top+'.v')), macro=macros, cells=sum(counts.values()),
                   area_um2=stats['area'], flops={k:v for k,v in counts.items() if 'DFF' in k})
    (work/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)
