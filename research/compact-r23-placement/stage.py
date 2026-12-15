#!/usr/bin/env python3
from pathlib import Path
import csv,hashlib,json,subprocess,os,sys
here=Path(__file__).resolve().parent
pair=Path(sys.argv[1]).resolve()
tech=Path(sys.argv[2]).resolve()
views=Path(sys.argv[3]).resolve()
out=Path(sys.argv[4]).resolve()
pkg=Path(sys.argv[5]).resolve()
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def need(a,b):
    if not a:raise ValueError(b)
src={n:json.loads((pair/n/'summary.json').read_text()) for n in ('r32','r23-shared')}
a,b=src.values()
need(a['source_revision']==b['source_revision']=='508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb' and
     a['script_sha256']==b['script_sha256'] and a['macro_structure']==b['macro_structure'] and
     {k for k,v in a['inputs_sha256'].items() if v!=b['inputs_sha256'][k]}=={'front-end/rtl/compact/r4_core.sv'},'exact paired comparand')
tt={x['path']:x['sha256'] for x in csv.DictReader((pkg/'tech-manifest.tsv').open(),delimiter='\t')}
vv={r.split()[1]:r.split()[0] for r in (pkg/'views.sha256').read_text().splitlines()}
stages={
    'tech.lef':(tech/'lef/sky130_scl_9T.tlef',tt['lef/sky130_scl_9T.tlef']),
    'cells.lef':(tech/'lef/sky130_scl_9T.lef',tt['lef/sky130_scl_9T.lef']),
    'physical.lef':(tech/'lef/sky130_scl_9T_phyCells.lef',tt['lef/sky130_scl_9T_phyCells.lef']),
    'cells-ss.lib':(tech/'lib/sky130_ss_1.62_125_nldm.lib',tt['lib/sky130_ss_1.62_125_nldm.lib']),
    'r4_soc.sdc':(pkg/'r4_soc.sdc','4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404')
}
for key,model in [('operand.lef','sram22_128x32m4w8'),('system.lef','sky130_sram_2kbyte_1rw1r_32x512_8')]:
    p=f'{model}/{model}.lef'
    stages[key]=(views/p,vv[p])
need(sha(pkg/'tech-manifest.tsv')=='9cb272993e93aac4aa2b380c002b95e3b919670ea290213e881b2874d1ec0b1b' and
     sha(pkg/'views.sha256')=='f188b39eab50a44a81aa37b3a8e5b8f66adc8fbe867d8dfdbf7dc360d400ce61','input manifests')
for key,(f,h) in stages.items():need(sha(f)==h,'source mismatch '+key)
for w,s in src.items():need(sha(pair/w/'r4_soc.v')==s['netlist_sha256'],'mapped Verilog '+w)
out.mkdir()
out=out.resolve()
inp=out/'inputs';inp.mkdir()
for key,(f,h) in stages.items():(inp/key).symlink_to(f)
for f in ('floor.tcl','place-only.tcl','check_geometry.py'):
    (out/f).write_bytes((here/f).read_bytes())
def run(script,arm,p,seconds,marker):
    env=dict(os.environ,PLACE_RUN=str(p),PLACE_INPUT=str(inp),NETLIST=str(pair/arm/'r4_soc.v'),CELL_COUNT=str(src[arm]['stdcell_instances']))
    log=p/(script+'.log')
    with log.open('w') as f:subprocess.run(['openroad','-no_init','-exit','-threads','1',out/script],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=seconds)
    text=log.read_text()
    need(marker in text and '[ERROR ' not in text and 'Error:' not in text,'tool error '+arm+'/'+script)

for arm in src:
    p=out/arm;p.mkdir()
    run('floor.tcl',arm,p,90,'FLOORPLAN PREPARED')
subprocess.run([sys.executable,'-B',out/'check_geometry.py',out,'--floor'],check=True,timeout=30)
for arm in src:
    run('place-only.tcl',arm,out/arm,180,'GEOMETRY_PLACEMENT_COMPLETE')
subprocess.run([sys.executable,'-B',out/'check_geometry.py',out,'--placed'],check=True,timeout=30)
