#!/usr/bin/env python3
"""Matched full-SoC synthesis only, after verified A/D0/D1 audit. Never runs STA/P&R."""
from pathlib import Path
from decimal import Decimal as Dec
import csv,hashlib,json,os,re,shutil,subprocess,sys
R,TECH,V,SH,OUT=(Path(a).resolve() for a in sys.argv[1:6])
audit_only=sys.argv[6:]==['--audit-only']
if len(sys.argv)!=6+int(audit_only):
    raise SystemExit('map.py REPO 9T_TECH SRAM_VIEWS CORE_D NEW_OUTPUT [--audit-only]')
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
must(sha(R/CORE)==shaA and sha(SH)==shaD,'exact pinned R32 historian arms')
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
audit=dict(revision=COMMIT,baseline_manifest_git_blob=blob(base/'BASE.sha256'),standalone_manifest_git_blob=blob(base/'SHA256SUMS'),
    tool=dict(yosys=yver,abc=abcv,sequential=True,math_thread_limit=1,mapping_guard_s_per_arm=240,
    yosys_executable_sha256=sha(Path(shutil.which('yosys'))),abc_executable_sha256=sha(Path(shutil.which('yosys-abc')))),
    designs={'A':{'core':shaA,'soc':sha(R/SOC)},'D0':{'core':shaD,'soc':dig(soc01[0].encode())},
      'D1':{'core':shaD,'soc':dig(soc01[1].encode())}},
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
for arm,xs,soc in [('A',R/CORE,soc0),('D0',SH,soc01[0]),('D1',SH,soc01[1])]:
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
    must(not sch if arm!='D1' else len(sch)==1 and all(sch[0][k] for k in ['D_is_group','CK_is_top_clk','RN_is_internal_rst_n']),
         'one timed-later history register if D1 and structural raw bindings only')
    rec=dict(arm=arm,port_abi=ports,macro_abi=macros,macro_signal_bits=num_bits,macro_clock_inputs=nclk,
             stdcell_count=n,stdcell_area_um2=str(cc),macro_footprint_sum_lef_um2=audit['macro_lef_sum_area_um2'],
             ff_count=sum(ff.values()),ff_histogram=ff,mapped_reset_load_counts=rcount,history_state=sch,ss_lib_sha256=sha(cells_ss_lib),
             netlist_sha256=sha(q/'r4_soc.v'),netlist_json_sha256=sha(q/'netlist.json'),cells_json_sha256=sha(q/'cells.json'),
             inputs=armsh,map_sha256=sha(q/'mapping.ys'))
    (q/'summary.json').write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n')
    summaries.append(rec)
    print('MAPPED',arm,n,cc,rec['ff_count'],rec['netlist_sha256'],flush=True)
a,b,c=summaries
for x in (b,c):
    for k in ('map_sha256','port_abi','macro_abi','ss_lib_sha256','macro_footprint_sum_lef_um2'):
        must(x[k]==a[k],'structural equivalence of controlled comparable metadata '+k)
must({k for k,v in a['inputs'].items() if v!=b['inputs'][k]}=={CORE,SOC},'A→D0 changes only core + mode instantiation')
must({k for k,v in b['inputs'].items() if v!=c['inputs'][k]}=={SOC},'D0→D1 only one mode literal')
def diff(old,new):
    p=Dec(old['stdcell_area_um2']);q=Dec(new['stdcell_area_um2'])
    return dict(stdcell_area_pct=str(100*(q/p-1)),ff_delta=new['ff_count']-old['ff_count'],stdcell_count_delta=new['stdcell_count']-old['stdcell_count'])
r=dict(audit=audit,arm_summaries=summaries,compare={'D0_vs_A':diff(a,b),'D1_vs_D0':diff(b,c),'D1_vs_A':diff(a,c)},
       stage='matched-synthesis-only; no STA/no clocks placed/no layout/no physical release',
       structural_fixture='PASS: no logical SCC; read-back check-assert, modeled primitive ABI; not LEC')
r['primary_area_gate_le_1pct']=Dec(r['compare']['D1_vs_D0']['stdcell_area_pct'])<=1
(OUT/'evidence.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
