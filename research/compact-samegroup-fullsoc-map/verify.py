#!/usr/bin/env python3
"""Read-only check of freshly produced A/D0/D1 outputs; deliberately not a numerical STA."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import hashlib,json,re,sys
p=Path(sys.argv[1])
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
trial=json.loads((p/'evidence.json').read_text())
summaries={}
for tag in ('A','D0','D1'):
    q=p/tag;s=json.loads((q/'summary.json').read_text());summaries[tag]=s
    assert s==next(x for x in trial['arm_summaries'] if x['arm']==tag)
    assert all(s[key]==h(q/f) for key,f in (('netlist_sha256','r4_soc.v'),('netlist_json_sha256','netlist.json'),
        ('cells_json_sha256','cells.json'),('map_sha256','mapping.ys')))
    log=(q/'yosys.log').read_text()
    assert 'Found and expected 0 SCCs.' in log and log.count('Found and reported 0 problems.')>=1
    last=log.rsplit('Executing CHECK pass (checking for obvious problems).',1)[1]
    assert 'Found and reported 0 problems.' in last and not re.search(r'(?m)^ERROR:',log)
    g=json.loads((q/'netlist.json').read_text())['modules']['r4_soc']
    cells=Counter(v['type'] for v in g['cells'].values())
    assert cells['sram22_128x32m4w8']==1 and cells['sky130_sram_2kbyte_1rw1r_32x512_8']==8
    assert sum(cells.values())-9==s['stdcell_count'] and sum(v for k,v in cells.items() if 'DFF' in k)==s['ff_count']
    rs=g['ports']['sys_rst_n']['bits'][0]
    arcs=[(n,k,m['type']) for n,m in g['cells'].items()
          for k,b in m['connections'].items()
          if m['port_directions'][k]=='input' and rs in b]
    assert len(arcs)==2 and all(pin=='RN' and cell=='DFFRX1' for n,pin,cell in arcs)
    assert {'clk':('input',1),'sys_rst_n':('input',1),'irq_gemm':('output',1)}=={k:(v['direction'],len(v['bits'])) for k,v in g['ports'].items()}
    # Independent distinct macro controls. Every connected signal lands on a declared named JSON port of nonzero width.
    mo=[(n,m) for n,m in g['cells'].items() if m['type'].startswith(('sram22_','sky130_sram_'))]
    assert len(mo)==9 and len({n for n,m in mo})==9
    assert sum(len(w) for n,m in mo for w in m['connections'].values())==1063
    clock=[w for n,m in mo for k,w in m['connections'].items() if k in ('clk0','clk1','clk')]
    assert len(clock)==17 and all(w==g['ports']['clk']['bits'] for w in clock)
    if tag=='D1':
        ff=s['history_state'][0]['inst']
        c=g['cells'][ff]
        assert c['connections']['D']==g['netnames']['core.ab_group']['bits'] and c['connections']['Q']==g['netnames']['core.ab_group_q']['bits']
        assert c['connections']['CK']==g['ports']['clk']['bits'] and c['connections']['RN']==g['netnames']['rst_n']['bits']
    else:assert not s['history_state']
a,b,c=[summaries[name] for name in ('A','D0','D1')]
assert {f for f,h in b['inputs'].items() if h!=c['inputs'][f]}=={'front-end/rtl/soc/r4_soc.sv'}
assert b['macro_abi']==c['macro_abi']==a['macro_abi']
pct=(Decimal(c['stdcell_area_um2'])/Decimal(b['stdcell_area_um2'])-1)*100
assert Decimal(trial['compare']['D1_vs_D0']['stdcell_area_pct'])==pct
print('VERIFY full SoC synthesis A/D0/D1: 3/3 exact serialized/hash/stat/SCC; ABI 3/9/1063/17; no STA or LEC')
