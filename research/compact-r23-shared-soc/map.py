#!/usr/bin/env python3
"""Matched exploratory mapping for full Compact r4_soc. Candidate + public input hashes are pinned."""
from pathlib import Path
import csv,hashlib,json,re,shutil,subprocess,sys
R=Path(sys.argv[1]).resolve(); TECH=Path(sys.argv[2]).resolve(); SH=Path(sys.argv[3]).resolve()
OUT=Path(sys.argv[4]).resolve()
HERE=Path(__file__).resolve().parent
RTL='front-end/rtl/compact/r4_core.sv'
H35='4e333807f85bf6d9e743a9c22266663e06f55be1'
H38='8ca8ed0e9fd13e058f91a97124fa59f50971169e'
COMMIT='508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb'
BASE='81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500'
CAND='1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b'
def h(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def blob(f):
    b=f.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
for pinned,sha in [('macro-manifest.json','4e057e1133ad687d1c8d5d06a6c9004542f7d62a'),
                   ('tech-manifest.tsv','cb9937c543dc85a3eb4ce168d028ebc6049a5d6d'),
                   ('r4_soc.sdc','d2b59d544a159d50983770055a3e16d6abaccbe3')]:
    need(blob(HERE/pinned)==sha,'pinned public '+pinned)
sd=R/'front-end/standalone'
need(blob(sd/'SHA256SUMS')==H35 and blob(sd/'BASE.sha256')==H38,'project manifests')
base_deps={}
for root,name,total in ((sd,'SHA256SUMS',35),(R,'front-end/standalone/BASE.sha256',38)):
    entries=(root/name).read_text().splitlines()
    need(len(entries)==total,'source file count')
    for entry in entries:
        sha,f=entry.split()
        need(h(root/f)==sha,'source hash mismatch '+f)
        if root==R:base_deps[f]=sha
need(h(R/RTL)==BASE and h(SH)==CAND,'candidate source identity')
target=json.loads((HERE/'macro-manifest.json').read_text())
mc={x['physical_target']['master']:x['physical_target']['instances'] for x in target['candidates'] if 'physical_target'in x}
modes=('sram22_128x32m4w8','sky130_sram_2kbyte_1rw1r_32x512_8')
need(target['top']=='r4_soc' and target['clock']=='clk' and target['physical_target']['clock_period_ns']==12 and
     mc==dict(zip(modes,(1,8))),'published scope')
model={m:next(f for f in base_deps if f.endswith(f'/{m}.v')) for m in modes}
techs={r['path']:r for r in csv.DictReader((HERE/'tech-manifest.tsv').open(),delimiter='\t')}
for k,t in techs.items():
    need(h(TECH/k)==t['sha256'] and blob(TECH/k)==t['git_blob_sha1'] and (TECH/k).stat().st_size==int(t['bytes']),
         'tech file does not match public manifest '+k)
lib=TECH/'lib/sky130_ss_1.62_125_nldm.lib'
lef=TECH/'lef/sky130_scl_9T.lef'
masters=set(re.findall(r'^MACRO\s+(\S+)',lef.read_text(),re.M))
area_types={k:float(v) for k,v in re.findall(r'(?s)\bcell\s*\(\s*"?(\w+)"?\s*\)\s*\{.*?\barea\s*:\s*([0-9.e+-]+)\s*;',lib.read_text())}
need(len(area_types)==112 and set(area_types)<=masters,'standard cell area inventory')
OUT.mkdir()
script=(HERE/'mapping.ys').read_text()
print('INPUTS',COMMIT,len(base_deps),BASE,CAND,'lib='+h(lib),flush=True)
version=subprocess.check_output(['yosys','-V'],text=True).strip()
for name,src in [('r32',R/RTL),('r23-shared',SH)]:
    q=OUT/name
    q.mkdir()
    for f,sha in base_deps.items():
        if f.startswith('front-end/rtl/'):
            dst=q/f.removeprefix('front-end/')
            dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src if f==RTL else R/f,dst)
            need(h(dst)==(h(src) if f==RTL else sha),'staged file '+f)
    for m,f in model.items():
        (q/(m+'.v')).symlink_to(R/f)
    (q/'ss.lib').symlink_to(lib)
    (q/'mapping.ys').write_text(script)
    print('MAPPING',name,'with',version,flush=True)
    subprocess.run(['yosys','-Q','-T','-q','-l','yosys.log','mapping.ys'],cwd=q,check=True,timeout=240)
    st=json.loads((q/'cells.json').read_text())['modules']['\\r4_soc']
    cs=st['num_cells_by_type'].copy()
    found={m:cs.pop(m,0) for m in modes}
    need(found==mc and set(cs)<=masters and set(cs)<=area_types.keys(),'mapped inventory')
    n=sum(cs.values())
    recompute=sum(cnt*area_types[cell] for cell,cnt in cs.items())
    need(n+sum(mc.values())==st['num_cells'] and abs(recompute-float(st['area']))<1e-4,'cell area/count')
    graph=json.loads((q/'netlist.json').read_text())['modules']['r4_soc']
    need(set(graph['ports'])=={'clk','sys_rst_n','irq_gemm'},'exact top port map')
    macros={k:{'master':v['type'],'port_dir':v['port_directions'],
               'port_width':{n:len(a) for n,a in v['connections'].items()},
               'nets': {n:[graph['netnames']['clk']['bits'].index(b) if b in graph['netnames']['clk']['bits'] else None
                          for b in a] for n,a in v['connections'].items() if n in ('clk','clk0','clk1')}}
            for k,v in graph['cells'].items() if v['type'] in mc}
    need(len(macros)==9 and sum(len(x['nets']) for x in macros.values())==17 and
         all(y==[0] for x in macros.values() for y in x['nets'].values()),'same clock for 17 macro ports')
    summary=dict(top='r4_soc',profile='A1-Compact',arm=name,source_revision=COMMIT,
                 core_sha256=h(src),inputs_sha256={**base_deps,RTL:h(src)},
                 yosys=version,script_sha256=h(q/'mapping.ys'),pvt=target['physical_target']['pvt'],
                 target_ps=12000,stdcell_instances=n,stdcell_area_um2=st['area'],macro_ss_timing='not available at target PVT',
                 macro_instances=found,macro_structure=macros,ff_counts={k:n for k,n in cs.items() if 'DFF' in k},
                 netlist_sha256=h(q/'r4_soc.v'),stat_sha256=h(q/'cells.json'),
                 ss_lib=h(lib),lef=h(lef),macro_manifest_sha256=h(HERE/'macro-manifest.json'))
    (q/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(name,n,st['area'],summary['ff_counts'],found,summary['netlist_sha256'],flush=True)
a,b=[json.loads((OUT/x/'summary.json').read_text()) for x in ('r32','r23-shared')]
need({f for f in a['inputs_sha256'] if a['inputs_sha256'][f]!=b['inputs_sha256'][f]}=={RTL} and
     a['macro_structure']==b['macro_structure'] and a['script_sha256']==b['script_sha256'],
     'pair must share all inputs except one core file, and identical macro shapes')
