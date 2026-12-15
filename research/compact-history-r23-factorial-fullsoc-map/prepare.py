#!/usr/bin/env python3
"""Derive this four-arm runner from the validated full SoC orchestration; mapping.ys remains byte-exact."""
from pathlib import Path
from hashlib import sha256
import sys
src=Path(sys.argv[1]);h=Path(__file__).resolve().parent
need=lambda x:bool(x)
raw=src.read_bytes()
assert sha256(raw).hexdigest()=='18086bdc07ac793bd3400d97eefe586483bff29aa855a3573cc5f726b2af090c'
s=raw.decode()
def rep(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
rep('R,TECH,V,SH,OUT=(Path(a).resolve() for a in sys.argv[1:6])\naudit_only=sys.argv[6:]==[\'--audit-only\']\nif len(sys.argv)!=6+int(audit_only):\n    raise SystemExit(\'map.py REPO 9T_TECH SRAM_VIEWS CORE_D NEW_OUTPUT [--audit-only]\')',
    'R,TECH,V,FUNC,PRE,OUT=(Path(a).resolve() for a in sys.argv[1:7])\naudit_only=sys.argv[7:]==[\'--audit-only\']\nif len(sys.argv)!=7+int(audit_only):\n    raise SystemExit(\'map.py REPO 9T_TECH SRAM_VIEWS FUNCTIONAL_DIR PRIOR_MAP_OUT FRESH_OUT [--audit-only]\')\nD32=FUNC/\'composed/r32.sv\'; D23=FUNC/\'composed/r23.sv\'')
rep('"""Matched full-SoC synthesis only, after verified A/D0/D1 audit. Never runs STA/P&R."""','"""Fresh full-SoC 2x2 synthesis only, after independent functional audit. Never runs STA/P&R."""')
rep("must(sha(R/CORE)==shaA and sha(SH)==shaD,'exact pinned R32 historian arms')",'''shaR23='73fb3c65dc8658023186c72d2794d306b87d531b1f01faa3dd8cc38909b473c8'
arms=('W32off','W32on','W23off','W23on')
must(sha(H/'GATES.txt')=='1f990ddd77261475c591b7c5aa484eaf2b334a0a8008c0f64fc995fa64b10fad','exact predeclared scope')
must(sha(R/CORE)==shaA and sha(D32)==shaD and sha(D23)==shaR23,'exact immutable source arms')
must(sha(FUNC/'pin-evidence.json')=='4efa95a2ccf66ed4d860203ec95ecaec56a16538742efec9c29b168066057f3f'
     and sha(FUNC/'raw/evidence.json')=='4c6a98537d4ac983623ec84d962e72174d44521c4a377644a5cac18a0e5e251a'
     and sha(FUNC/'DA20261-Compact-History-R23-Factorial-Functional-r2.zip')=='bc42c9a2b44fa8b93a464d272f13c78543f44e34d42272881db191a1f62443c0',
     'qualified functional scope/input sources')
must(sha(PRE/'evidence.json')=='5c0c354e16181113142f69673946ab0972851169c61060df86782b27bc98da23','sealed A (separate) and D0/D1 reproducibility reference')
prev=json.loads((PRE/'evidence.json').read_text())
pri={q['arm']:q for q in prev['arm_summaries']}
must(set(pri)=={'A','D0','D1'},'historical record inventory')''')
rep("must('0.71+245' in yver and 'db1aa28dd' in yver and 'ABC 1.01' in abcv,'frozen yosys/abc')",
    '''must('0.71+245' in yver and 'db1aa28dd' in yver and 'ABC 1.01' in abcv,'frozen yosys/abc')
yb=Path(shutil.which('yosys'));ab=Path(shutil.which('yosys-abc'))
must(sha(yb)==prev['audit']['tool']['yosys_executable_sha256'] and
     sha(ab)==prev['audit']['tool']['abc_executable_sha256'],'exact PATH-launcher bytes from prior flow')
yl=yb.parent.parent/'libexec/yosys';al=ab.parent.parent/'libexec/yosys-abc'
must(sha(yl)=='158d77a4b490746602359b4cf48a608611c6ccb315ae93ed22b1c0f0e9a4c054' and
     sha(al)=='188e7f4756f7a5aaa86b0248ec52c79bfe3c5875bc2a9baf89f876c6f9f76679','underlying packaged ELF bytes')''')
rep("""    designs={'A':{'core':shaA,'soc':sha(R/SOC)},'D0':{'core':shaD,'soc':dig(soc01[0].encode())},
      'D1':{'core':shaD,'soc':dig(soc01[1].encode())}},""",
    """    designs={a:{'core':shaD if a.startswith('W32') else shaR23,
       'soc':dig(soc01[int(a.endswith('on'))].encode()),'width':32 if a.startswith('W32') else 23,
       'samegroup_ab':int(a.endswith('on'))} for a in arms},
    prior_A_aggregate_reference=pri['A']['netlist_sha256'], functional_pin_sha256=sha(FUNC/'pin-evidence.json'),
    functional_warm_sha256=sha(FUNC/'raw/evidence.json'), prereg_sha256=sha(H/'GATES.txt'),
    underlying_yosys_sha256=sha(yl),underlying_abc_sha256=sha(al),PATH_launchers_hashed=True,""")
rep("for arm,xs,soc in [('A',R/CORE,soc0),('D0',SH,soc01[0]),('D1',SH,soc01[1])]:",
    "for arm in arms:\n    xs=D32 if arm.startswith('W32') else D23\n    soc=soc01[int(arm.endswith('on'))]")
rep("    st=json.loads((q/'cells.json').read_text())",
    """    slog=(q/'yosys.log').read_text()
    dots=sorted({int(i) for i in re.findall(r'(?m)^Used module:\\s+\\\\r4_dot4\\$r4_soc\\.core\\.dot_lanes\\[(\\d+)\\]\\.u_dot4\\s*$',slog)})
    must(dots==[0,1,2,3] and 'Found and expected 0 SCCs.' in slog and
         'Found and reported 0 problems.' in slog.rsplit('Executing CHECK pass',1)[1],
         'four logical Dot4 and exact mapped reload check')
    st=json.loads((q/'cells.json').read_text())""")
rep("    must(not sch if arm!='D1' else len(sch)==1 and all(sch[0][k] for k in ['D_is_group','CK_is_top_clk','RN_is_internal_rst_n']),",
    "    must(not sch if not arm.endswith('on') else len(sch)==1 and all(sch[0][k] for k in ['D_is_group','CK_is_top_clk','RN_is_internal_rst_n']),")
rep("             inputs=armsh,map_sha256=sha(q/'mapping.ys'))",
    """             inputs=armsh,map_sha256=sha(q/'mapping.ys'),elaborated_dot4_lanes=dots,
             synthesis_log_sha256=sha(q/'yosys.log'),accum_bits=audit['designs'][arm]['width'],
             samegroup_ab=audit['designs'][arm]['samegroup_ab'])
    if arm.startswith('W32'):
        past=pri['D1' if arm.endswith('on') else 'D0']
        must(all(rec[k]==past[k] for k in ('netlist_sha256','netlist_json_sha256','cells_json_sha256',
          'inputs','map_sha256','stdcell_area_um2','ff_count','macro_abi')),'fresh W32 mismatch to prior approved map')""")
s=s[:s.index('a,b,c=summaries')]
s+='''u,v,w,x=summaries
for q in summaries:
    for k in ('map_sha256','port_abi','macro_abi','ss_lib_sha256','macro_footprint_sum_lef_um2'):
        must(u[k]==q[k]==pri['A'][k],'identical scope with all four and separate A '+k)
for p,q,e in ((u,v,{SOC}),(w,x,{SOC}),(u,w,{CORE}),(v,x,{CORE})):
    must({k for k,u1 in p['inputs'].items() if u1!=q['inputs'][k]}==e,'one predeclared source factor only')
def diff(a,b):
    p,q=(Dec(x['stdcell_area_um2']) for x in (a,b))
    return dict(denominator=a['arm'],denominator_area_um2=str(p),effect_area_um2=str(q-p),
       effect_area_pct=str(100*(q-p)/p),effect_ff=b['ff_count']-a['ff_count'],
       effect_std_cells=b['stdcell_count']-a['stdcell_count'])
contrasts={
    'D_effect_at_W32':diff(u,v),'D_effect_at_W23':diff(w,x),
    'R23_shared_effect_at_off':diff(u,w),'R23_shared_effect_at_on':diff(v,x)}
ia,ib=contrasts['D_effect_at_W23'],contrasts['D_effect_at_W32']
d=Dec(ia['effect_area_um2'])-Dec(ib['effect_area_um2'])
A=pri['A']
reference={k:A[k] for k in ('arm','port_abi','macro_abi','stdcell_count','stdcell_area_um2','ff_count','netlist_sha256')}
r=dict(audit=audit,arm_summaries=summaries,
       contrasts=contrasts,interaction={'definition':'(W23on-W23off) - (W32on-W32off) = (W23on-W32on)-(W23off-W32off)',
       'area_um2':str(d),'area_pct_common_denominator_W32off':str(100*d/Dec(u['stdcell_area_um2'])),
       'ff':ia['effect_ff']-ib['effect_ff'],'std_cells':ia['effect_std_cells']-ib['effect_std_cells']},
       original_A_separate={'reference':reference,'aggregate_W23on_vs_A':diff(A,x),
         'comparisons':{a['arm']:diff(A,a) for a in summaries}},fresh_W32_reproduces_earlier_graph_and_netlist=True,
       stage='matched four-arm raw r4_soc synthesis ONLY, no STA/no placement/no timing and no adoption',
       structural='PASS: 3 raw ports, 4 Dot4, 1 SRAM22+8 OpenRAM shapes, 1,063 signal bits & 17 macro clocks; SCC=0 and mapped reload checked; no LEC')
(OUT/'evidence.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\\n')
'''
with (h/'map.py').open('x') as f:f.write(s)
