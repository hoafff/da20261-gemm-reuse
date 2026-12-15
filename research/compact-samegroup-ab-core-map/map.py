#!/usr/bin/env python3
"""Fresh matched three-way Compact core mapping, not synthesis of the full SoC."""
import hashlib,json,re,shutil,subprocess,sys
from pathlib import Path
R,TECH,CAND,OUT=(Path(v).resolve() for v in sys.argv[1:5])
H=Path(__file__).resolve().parent
fe=R/'front-end'
ls=TECH/'lib/sky130_ss_1.62_125_nldm.lib'; lef=TECH/'lef/sky130_scl_9T.lef'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def need(x,m):
    if not x:raise ValueError(m)
def check(manifest,anchor,base,n):
    need(blob(manifest)==anchor,'manifest '+manifest.name)
    lines=manifest.read_text().splitlines()
    need(len(lines)==n,'manifest length')
    for line in lines:
        ref,p=line.split();need(sha(base/p)==ref,'source '+p)
    return {p:h for h,p in (l.split() for l in lines)}
d38=check(fe/'standalone/BASE.sha256','8ca8ed0e9fd13e058f91a97124fa59f50971169e',R,38)
d35=check(fe/'standalone/SHA256SUMS','4e333807f85bf6d9e743a9c22266663e06f55be1',fe/'standalone',35)
need(sha(ls)=='fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42' and
     sha(lef)=='746d1693db435ab539e56596184fd15ed8eb668a7fc8b384a12817de21533ef3','9T technology')
need(sha(CAND)=='295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897','tested candidate SHA')
files=dict(a='front-end/rtl/compact/r4_a_pack.svh',macro='front-end/rtl/sky130/r4_operand_sram.sv',
           dot='front-end/rtl/gemm/compute/r4_dot4.sv',fifo='front-end/rtl/common/rv_fifo.sv',
           sram='vendor/sky130-sram/sram22/sram22_128x32m4w8.v',core='front-end/rtl/compact/r4_core.sv')
need(all(v in d38 for v in files.values()),'all inputs pinned')
lib_cells=set(re.findall(r'^MACRO\s+(\S+)',lef.read_text(),re.M))
LIB='sram22_128x32m4w8'
SRC=H/'map-template.ys'
OUT.mkdir()
recipe=SRC.read_text()
ver=subprocess.check_output(['yosys','-V'],text=True).strip()
for arm,mode in (('reference',None),('serial',0),('overlap',1)):
    wd=OUT/arm;wd.mkdir()
    for typ,p in files.items():
        data=(CAND if typ=='core' and mode is not None else R/p).read_bytes()
        (wd/Path(p).name).write_bytes(data)
    (wd/'ss.lib').symlink_to(ls)
    switch='' if mode is None else f' -G SAMEGROUP_AB={mode}'
    need(recipe.count('@MODE@')==1,'controlled template')
    ys=wd/'mapping.ys';ys.write_text(recipe.replace('@MODE@',switch))
    print('MAP',arm,ver,flush=True)
    subprocess.run(['yosys','-Q','-T','-q','-l','yosys.log','mapping.ys'],cwd=wd,check=True,timeout=180)
    stats=json.loads((wd/'cells.json').read_text())['modules']['\\r4_core']
    cells=stats['num_cells_by_type'].copy()
    need(cells.pop(LIB,0)==1 and set(cells)<=lib_cells and sum(cells.values())==stats['num_cells']-1,'1RW macro and physical cell inventory')
    g=json.loads((wd/'mapped.json').read_text())['modules']['r4_core']
    dotpre=json.loads((wd/'hierarchy.json').read_text())['modules']['r4_core']['cells']
    need(sum(k.startswith('dot_lanes[') and k.endswith('.u_dot4') for k in dotpre)==4,'four Dot4')
    one=[(n,c) for n,c in g['cells'].items() if c['type']==LIB]
    need(len(one)==1 and one[0][1]['connections']['clk']==g['ports']['clk']['bits'] and
         one[0][1]['connections']['rstb']==['1'],'one unmodified 1RW clock/reset map')
    ports={k:[v['direction'],len(v['bits'])] for k,v in g['ports'].items()}
    mm={k:[one[0][1]['port_directions'][k],len(v)] for k,v in one[0][1]['connections'].items()}
    x=dict(arm=arm,top='r4_core',a_only=1,retain_a=1,tk=64,samegroup_ab=mode,
           source='508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb',source_inputs={Path(f).name:sha(wd/Path(f).name) for f in files.values()},
           mapping_script_sha256=sha(ys),template=sha(SRC),target_ps=12000,macro_count=1,macro_ports=mm,
           ff=sum(v for k,v in cells.items() if 'DFF' in k),ff_types={k:v for k,v in cells.items() if 'DFF' in k},
           stdcell_area_um2=stats['area'],stdcells=sum(cells.values()),top_ports=ports,std_lib=sha(ls),
           yosys=ver,netlist_sha256=sha(wd/'mapped.v'))
    (wd/'summary.json').write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
    print(arm,x['stdcell_area_um2'],x['stdcells'],x['ff'],x['netlist_sha256'],flush=True)
rows=[json.loads((OUT/a/'summary.json').read_text()) for a in ('reference','serial','overlap')]
need(all(rows[0][k]==rows[1][k]==rows[2][k] for k in ('top_ports','macro_ports','std_lib','yosys','template')),'comparand interfaces/tool/tech')
need(rows[1]['source_inputs']==rows[2]['source_inputs'] and
     {k for k in rows[0]['source_inputs'] if rows[0]['source_inputs'][k]!=rows[1]['source_inputs'][k]}=={'r4_core.sv'},'controlled source differences')

