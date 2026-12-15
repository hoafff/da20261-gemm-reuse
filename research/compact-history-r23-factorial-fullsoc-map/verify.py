#!/usr/bin/env python3
"""Independent result reduction: exact Liberty arithmetic from the read-back graph."""
from pathlib import Path
from decimal import Decimal
from hashlib import sha256
from collections import Counter
import json,re,sys
R=Path(sys.argv[1])
h=lambda x:sha256(x.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
M=read(R/'evidence.json')
A=('W32off','W32on','W23off','W23on')
a,b,c,d=[R/x for x in A]
U=R/'W32off'/'ss.lib'
assert h(U)=='fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42'
areas={}
cur=None
for ln in U.read_text().splitlines():
    m=re.match(r'^  cell \(([^)]+)\) \{',ln)
    if m:
        cur=m[1]
        assert cur not in areas
    m=re.match(r'^    area : (\d+(?:\.\d+)?);',ln)
    if m:
        assert cur and cur not in areas
        areas[cur]=Decimal(m[1])
assert len(areas)==112
sizes={}
for p in (a,b,c,d):
    row=read(p/'summary.json')
    assert row==next(x for x in M['arm_summaries'] if x['arm']==p.name)
    for key,f in [('netlist_sha256','r4_soc.v'),('netlist_json_sha256','netlist.json'),('cells_json_sha256','cells.json'),
                  ('map_sha256','mapping.ys'),('synthesis_log_sha256','yosys.log')]:
        assert row[key]==h(p/f),(p.name,key)
    x=read(p/'netlist.json')['modules']['r4_soc']
    assert {q:(v['direction'],len(v['bits'])) for q,v in x['ports'].items()}=={
        'clk':('input',1),'sys_rst_n':('input',1),'irq_gemm':('output',1)}
    cs=Counter(r['type'] for r in x['cells'].values())
    assert cs.pop('sram22_128x32m4w8')==1 and cs.pop('sky130_sram_2kbyte_1rw1r_32x512_8')==8
    assert set(cs)<=areas.keys()
    y=sum(areas[k]*v for k,v in cs.items())
    ff=sum(v for k,v in cs.items() if k.startswith('DFF'))
    assert y==Decimal(row['stdcell_area_um2']) and ff==row['ff_count'] and sum(cs.values())==row['stdcell_count']
    m=[c for c in x['cells'].values() if c['type'].startswith(('sram22_','sky130_sram_'))]
    clocks=[b for c in m for port,b in c['connections'].items() if port in ('clk','clk0','clk1')]
    assert len(clocks)==17 and all(z==x['ports']['clk']['bits'] for z in clocks)
    assert sum(len(bits) for c in m for bits in c['connections'].values())==1063
    assert row['elaborated_dot4_lanes']==[0,1,2,3] and ('Found and expected 0 SCCs.' in (p/'yosys.log').read_text())
    assert h(p/'rtl/compact/r4_core.sv')==row['inputs']['front-end/rtl/compact/r4_core.sv']
    assert h(p/'rtl/soc/r4_soc.sv')==row['inputs']['front-end/rtl/soc/r4_soc.sv']
    sizes[p.name]=(y,ff)
W32off,W32on,W23off,W23on=[sizes[q] for q in A]
for idx,div in enumerate(('area_um2','ff')):
    i1=(W23on[idx]-W23off[idx])-(W32on[idx]-W32off[idx])
    i2=(W23on[idx]-W32on[idx])-(W23off[idx]-W32off[idx])
    assert Decimal(M['interaction'][div])==i1==i2
for width in (32,23):
    l=(R/f'W{width}off'/'rtl/soc/r4_soc.sv').read_text()
    r=(R/f'W{width}on'/'rtl/soc/r4_soc.sv').read_text()
    assert l.count('SAMEGROUP_AB(0)')==1 and l.replace('SAMEGROUP_AB(0)','SAMEGROUP_AB(1)')==r
print('VERIFY 4/4 read-back artifacts and exact Liberty sum; 3 ports, 9 SRAM, 17 clocks, 4 Dot4; arithmetic of size interaction no STA or formal.')
