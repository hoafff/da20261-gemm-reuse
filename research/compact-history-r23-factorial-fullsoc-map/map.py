#!/usr/bin/env python3
"""Fresh full-SoC 2x2 synthesis only, after independent functional audit. Never runs STA/P&R."""
from pathlib import Path
from decimal import Decimal as Dec
import csv,hashlib,json,os,re,shutil,subprocess,sys
R,TECH,V,FUNC,PRE,OUT=(Path(a).resolve() for a in sys.argv[1:7])
audit_only=sys.argv[7:]==['--audit-only']
if len(sys.argv)!=7+int(audit_only):
    raise SystemExit('map.py REPO 9T_TECH SRAM_VIEWS FUNCTIONAL_DIR PRIOR_MAP_OUT FRESH_OUT [--audit-only]')
D32=FUNC/'composed/r32.sv'; D23=FUNC/'composed/r23.sv'
H=Path(__file__).resolve().parent
COMMIT='508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb'
CORE='front-end/rtl/compact/r4_core.sv'
SOC='front-end/rtl/soc/r4_soc.sv'
shaA='81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500'
shaD='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dig(b):return hashlib.sha256(b).hexdigest()
def blob(p):
    x=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()
def must(x,m):
    if not x:raise ValueError(m)
shaR23='73fb3c65dc8658023186c72d2794d306b87d531b1f01faa3dd8cc38909b473c8'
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
must(set(pri)=={'A','D0','D1'},'historical record inventory')
base=R/'front-end/standalone';deps={}
for n,size,mark,root in (('BASE.sha256',38,'8ca8ed0e9fd13e058f91a97124fa59f50971169e',R),
                          ('SHA256SUMS',35,'4e333807f85bf6d9e743a9c22266663e06f55be1',base)):
    mf=base/n
    must(blob(mf)==mark,'pinned '+n)
    rows=mf.read_text().splitlines()
    must(len(rows)==size,'manifest size '+n)
    for l in rows:
        z,f=l.split()
        must(sha(root/f)==z,'pinned source '+f)
        if n=='BASE.sha256':deps[f]=z
techm=H/'tech-manifest.tsv'; mm=H/'macro-manifest.json'; vw=H/'views.sha256'; script=H/'mapping.ys'
must(blob(techm)=='cb9937c543dc85a3eb4ce168d028ebc6049a5d6d' and
     blob(mm)=='4e057e1133ad687d1c8d5d06a6c9004542f7d62a','pinned historical public technology/identity contract')
must(sha(script)=='e81960984f4c87b021c1ad4b14cd7d751bdfd49bc9719d1e3b3ff2f6a07a40d9' and
     sha(vw)=='f188b39eab50a44a81aa37b3a8e5b8f66adc8fbe867d8dfdbf7dc360d400ce61',
     'exact prior validated tool recipe and macro views')
for e in csv.DictReader(techm.open(),delimiter='\t'):
    p=TECH/e['path']
    must(p.stat().st_size==int(e['bytes']) and blob(p)==e['git_blob_sha1'] and sha(p)==e['sha256'],'tech '+e['path'])
for row in vw.read_text().splitlines():
    key,f=row.split()
    must(sha(V/f)==key,'view '+f)
t=json.loads(mm.read_text())
mac=tuple(x['physical_target']['master'] for x in t['candidates'] if 'physical_target' in x)
expect={mac[0]:1,mac[1]:8}
must(t['top']=='r4_soc' and t['clock']=='clk' and t['physical_target']['clock_period_ns']==12.0,'pinned raw scope')
must(mac==('sram22_128x32m4w8','sky130_sram_2kbyte_1rw1r_32x512_8'),'unchanged hard macros')
models={m:next(f for f in deps if f.endswith('/'+m+'.v')) for m in mac}
footprints={}
for m in mac:
    f=V/m/(m+'.lef')
    sz=re.findall(r'(?m)^\s+SIZE\s+([\d.]+)\s+BY\s+([\d.]+)\s*;',f.read_text())
    must(len(sz)==1,'unique SHA-locked LEF footprint')
    w,h=map(Dec,sz[0])
    footprints[m]={'instances':expect[m],'width_um':str(w),'height_um':str(h),'total_area_um2':str(w*h*expect[m]),'lef_sha256':sha(f)}
cells_ss_lib=TECH/'lib/sky130_ss_1.62_125_nldm.lib'
cells_lef=TECH/'lef/sky130_scl_9T.lef'
physical=set(re.findall(r'^MACRO\s+(\S+)',cells_lef.read_text(),re.M))
areas={q:Dec(a) for q,a in re.findall(r'(?s)\bcell\s*\(\s*"?(\w+)"?\s*\)\s*\{.*?\barea\s*:\s*([0-9.e+-]+)\s*;',cells_ss_lib.read_text())}
must(len(areas)==112 and set(areas)<=physical,'all 112 std masters have Liberty+LEF')
soc0=(R/SOC).read_text()
before='r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core ('
must(soc0.count(before)==1,'one controlled variant instantiation')
soc01=[soc0.replace(before,f'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A), .SAMEGROUP_AB({i})) core (') for i in (0,1)]
must(soc01[0].replace('SAMEGROUP_AB(0)','SAMEGROUP_AB(1)')==soc01[1],'one parameter bit between D0/D1')
env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
yver=subprocess.check_output(['yosys','-V'],text=True,env=env).strip()
abcv=subprocess.check_output(['yosys-abc','-c','version'],text=True,env=env).strip().splitlines()[-1]
must('0.71+245' in yver and 'db1aa28dd' in yver and 'ABC 1.01' in abcv,'frozen yosys/abc')
yb=Path(shutil.which('yosys'));ab=Path(shutil.which('yosys-abc'))
must(sha(yb)==prev['audit']['tool']['yosys_executable_sha256'] and
     sha(ab)==prev['audit']['tool']['abc_executable_sha256'],'exact PATH-launcher bytes from prior flow')
yl=yb.parent.parent/'libexec/yosys';al=ab.parent.parent/'libexec/yosys-abc'
must(sha(yl)=='158d77a4b490746602359b4cf48a608611c6ccb315ae93ed22b1c0f0e9a4c054' and
     sha(al)=='188e7f4756f7a5aaa86b0248ec52c79bfe3c5875bc2a9baf89f876c6f9f76679','underlying packaged ELF bytes')
audit=dict(revision=COMMIT,baseline_manifest_git_blob=blob(base/'BASE.sha256'),standalone_manifest_git_blob=blob(base/'SHA256SUMS'),
    tool=dict(yosys=yver,abc=abcv,sequential=True,math_thread_limit=1,mapping_guard_s_per_arm=240,
    yosys_executable_sha256=sha(Path(shutil.which('yosys'))),abc_executable_sha256=sha(Path(shutil.which('yosys-abc')))),
    designs={a:{'core':shaD if a.startswith('W32') else shaR23,
       'soc':dig(soc01[int(a.endswith('on'))].encode()),'width':32 if a.startswith('W32') else 23,
       'samegroup_ab':int(a.endswith('on'))} for a in arms},
    prior_A_aggregate_reference=pri['A']['netlist_sha256'], functional_pin_sha256=sha(FUNC/'pin-evidence.json'),
    functional_warm_sha256=sha(FUNC/'raw/evidence.json'), prereg_sha256=sha(H/'GATES.txt'),
    underlying_yosys_sha256=sha(yl),underlying_abc_sha256=sha(al),PATH_launchers_hashed=True,
    mapping_script_sha256=sha(script),fixed_pins={'clock':'clk','reset':'sys_rst_n','irq':'irq_gemm'},
    macro_footprints=footprints,macro_lef_sum_area_um2=str(sum(Dec(v['total_area_um2']) for v in footprints.values())),
    future_die_um2=4650000,future_requested_core_box_area_um2=4380600,
    prospective_harness_only=dict(floor_sha256='fee21869b63d505cd0b00321d3d54e46b50ceeefb048258f8b44d03906df38e8',
        placing_sha256='9abd389c652e2c0446ce54e0a99b02c9bbbe38262f5c3387cf96c50a74d58675',
        reset_repair_v2_sha256='0d2c7fe2e43a029573ce9cf9f064ae9b771a98e0ce81d15ce41124f957ec4439',
        raw_sdc_sha256='4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404',
        measurement_sha256='d19f9b6c676368495ef8d4ae6fac22a7825fd953da8b1e5136c06d64b034fbc3'),
    synthesis_technology={'9T_SS_1v62_125C_sha256':sha(cells_ss_lib),'9T_LEF_sha256':sha(cells_lef),'mapping_target_ps':12000,
       'SRAM_blackboxes_during_mapping':True,'macro_views_manifest_sha256':sha(vw)},
    scope='mapping only; macro bbox area from LEF; no delays placed or routed; no product changes')
print(json.dumps(audit,sort_keys=True,indent=2),flush=True)
if audit_only:raise SystemExit(0)
OUT.mkdir()
(OUT/'audit.json').write_text(json.dumps(audit,sort_keys=True,indent=2)+'\n')
summaries=[]
for arm in arms:
    xs=D32 if arm.startswith('W32') else D23
    soc=soc01[int(arm.endswith('on'))]
    q=OUT/arm;q.mkdir()
    armsh=dict(deps)
    for f,key in deps.items():
        if not f.startswith('front-end/rtl/'):continue
        dest=q/f.removeprefix('front-end/');dest.parent.mkdir(exist_ok=True,parents=True)
        if f==SOC:dest.write_text(soc)
        else:shutil.copyfile(xs if f==CORE else R/f,dest)
        armsh[f]=sha(dest)
        expected= (audit['designs'][arm]['core'] if f==CORE else audit['designs'][arm]['soc'] if f==SOC else key)
        must(armsh[f]==expected,'staged byte SHA '+f)
    for m,f in models.items():(q/(m+'.v')).symlink_to(R/f)
    (q/'ss.lib').symlink_to(cells_ss_lib)
    shutil.copyfile(script,q/'mapping.ys')
    print('MAP',arm,flush=True)
    subprocess.run(['yosys','-Q','-T','-q','-l','yosys.log','mapping.ys'],cwd=q,env=env,check=True,timeout=240)
    slog=(q/'yosys.log').read_text()
    dots=sorted({int(i) for i in re.findall(r'(?m)^Used module:\s+\\r4_dot4\$r4_soc\.core\.dot_lanes\[(\d+)\]\.u_dot4\s*$',slog)})
    must(dots==[0,1,2,3] and 'Found and expected 0 SCCs.' in slog and
         'Found and reported 0 problems.' in slog.rsplit('Executing CHECK pass',1)[1],
         'four logical Dot4 and exact mapped reload check')
    st=json.loads((q/'cells.json').read_text())['modules']['\\r4_soc']
    hist=st['num_cells_by_type'].copy()
    found={m:hist.pop(m,0) for m in mac};n=sum(hist.values())
    must(found==expect and set(hist)<=areas.keys() and int(st['num_cells'])==n+9,'exact macro and mapped-cell histogram')
    cc=sum(areas[cell]*count for cell,count in hist.items())
    must(abs(cc-Dec(str(st['area'])))<Dec('.0001'),'independent Liberty area recompute')
    graph=json.loads((q/'netlist.json').read_text())['modules']['r4_soc']
    gp=graph['ports'];g=graph['cells']
    ports={p:[v['direction'],len(v['bits'])] for p,v in gp.items()}
    must(ports=={'clk':['input',1],'sys_rst_n':['input',1],'irq_gemm':['output',1]},'raw top ABI')
    macros={};async_count=0
    for inst,val in g.items():
        if val['type'] not in mac:continue
        pins=val['connections']; direction=val['port_directions']
        clks={p:x==gp['clk']['bits'] for p,x in pins.items() if p in ('clk','clk0','clk1')}
        must(all(clks.values()) and len(clks)==(1 if val['type']==mac[0] else 2),'every macro clock directly equals clk')
        must(all(set(x).isdisjoint({'x','z'}) for x in pins.values()),'no unknown or unbound macro pin bits')
        if val['type']==mac[0]:must(pins['rstb']==['1'],'operand macro reset tie')
        macros[inst]={'master':val['type'],'pins':{k:[direction[k],len(v)] for k,v in pins.items()},'clock_names':sorted(clks)}
    num_bits=sum(p[1] for x in macros.values() for p in x['pins'].values())
    nclk=sum(len(x['clock_names']) for x in macros.values())
    must(len(macros)==9 and num_bits==1063 and nclk==17,'macro ABI exact')
    ff={k:v for k,v in hist.items() if 'DFF' in k}
    nms=graph['netnames']
    rawrst=nms['rst_n']['bits']
    external=gp['sys_rst_n']['bits']
    rcount={'internal_inputs':0,'external_inputs':0,'internal_ff_async':0,'external_ff_async':0}
    for _n,v in g.items():
        for p,x in v['connections'].items():
            if v['port_directions'][p]!='input':continue
            for tag,net in [('external',external[0]),('internal',rawrst[0])]:
                if net in x:
                    rcount[tag+'_inputs']+=x.count(net)
                    if 'DFF' in v['type'] and p in ('RN','SN'):
                        rcount[tag+'_ff_async']+=x.count(net)
    rawn=nms.get('core.ab_group_q',{}).get('bits')
    sch=[{'inst':k,'master':v['type'],'D_is_group':v['connections'].get('D')==nms.get('core.ab_group',{}).get('bits'),
           'CK_is_top_clk':v['connections'].get('CK')==gp['clk']['bits'],'RN_is_internal_rst_n':v['connections'].get('RN')==rawrst}
         for k,v in g.items() if 'DFF' in v['type'] and rawn==v['connections'].get('Q')] if rawn else []
    must(not sch if not arm.endswith('on') else len(sch)==1 and all(sch[0][k] for k in ['D_is_group','CK_is_top_clk','RN_is_internal_rst_n']),
         'one timed-later history register if D1 and structural raw bindings only')
    rec=dict(arm=arm,port_abi=ports,macro_abi=macros,macro_signal_bits=num_bits,macro_clock_inputs=nclk,
             stdcell_count=n,stdcell_area_um2=str(cc),macro_footprint_sum_lef_um2=audit['macro_lef_sum_area_um2'],
             ff_count=sum(ff.values()),ff_histogram=ff,mapped_reset_load_counts=rcount,history_state=sch,ss_lib_sha256=sha(cells_ss_lib),
             netlist_sha256=sha(q/'r4_soc.v'),netlist_json_sha256=sha(q/'netlist.json'),cells_json_sha256=sha(q/'cells.json'),
             inputs=armsh,map_sha256=sha(q/'mapping.ys'),elaborated_dot4_lanes=dots,
             synthesis_log_sha256=sha(q/'yosys.log'),accum_bits=audit['designs'][arm]['width'],
             samegroup_ab=audit['designs'][arm]['samegroup_ab'])
    if arm.startswith('W32'):
        past=pri['D1' if arm.endswith('on') else 'D0']
        must(all(rec[k]==past[k] for k in ('netlist_sha256','netlist_json_sha256','cells_json_sha256',
          'inputs','map_sha256','stdcell_area_um2','ff_count','macro_abi')),'fresh W32 mismatch to prior approved map')
    (q/'summary.json').write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n')
    summaries.append(rec)
    print('MAPPED',arm,n,cc,rec['ff_count'],rec['netlist_sha256'],flush=True)
u,v,w,x=summaries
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
(OUT/'evidence.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
