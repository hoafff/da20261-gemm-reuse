#!/usr/bin/env python3
"""Two read-only timing observations; no P&R or checkpoint write."""
import hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent
if len(sys.argv)!=6:raise SystemExit('run.py OLD_PLACE_ROOT OLD_MAP_ROOT SRAM_VIEWS 10NS_SDC NEW_OUT')
place,mapped,views,sdc,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
def h(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def must(x,why):
    if not x:raise ValueError(why)
def check(p,s):
    actual=h(p)
    must(actual==s,f'digest {p.name}: {actual}')
    return actual
j=lambda p:json.loads(p.read_text())
d=lambda p,v:p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
must(not out.exists(),'new output only')
placements,inputs=place/'proof/trial-v2',place/'proof/inputs'
prov={
 'plan_sha256':check(H/'PLAN.vi.md','3e920328ba19c35730e94ab8c3ab1f52a17b45b718f8979ecc484f42e22b0d4f'),
 'placement_evidence_sha256':check(place/'evidence.json','2794441cf4b07c900385e599f1d75b5df85f3bec213cb9d28e8950dc6ebcdb72'),
 'mapping_evidence_sha256':check(mapped/'evidence.json','5c0c354e16181113142f69673946ab0972851169c61060df86782b27bc98da23'),
 'measure_parent_sha256':check(place/'measure.tcl','a3fe0f02fd1240b843852a08aea0d3ad9d06f9563f6adcbdcdeaf57a9f5c4f0a'),
 'sram_arcs_sha256':check(place/'sram_arcs.tcl','1260ed05f0e22e4de59ea2e32579bb0bf514c7ccf8da75b269085841846ca6eb'),
 'sdc_10ns_sha256':check(sdc,'21d6e2bd034917601c5e99bf14f5fc4b383fdb59b46257a0bc6cd41625766f58'),
 'sdc_12ns_sha256':check(inputs/'r4_soc.sdc','4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404'),
 'timeouts_seconds_per_arm':240,'threads':1,
}
must([x.strip() for x in sdc.read_text().splitlines() if x.strip() and not x.lstrip().startswith('#')]==
 ['create_clock -name clk -period 10.000 [get_ports clk]'],'one clock, no exceptions')
blob=sdc.read_bytes()
must(hashlib.sha1(b'blob '+str(len(blob)).encode()+b'\0'+blob).hexdigest()=='17f19ba2a1b86df336a4d757227795a894665c35','SDC blob')
fixed=j(place/'proof/fixed-inputs.json')
prov['libraries_and_LEFs']={v:check(inputs/v,s) for v,s in fixed['libs'].items() if v!='r4_soc.sdc'}
for rel,s in (
 ('sram22_128x32m4w8/sram22_128x32m4w8_ss_100C_1v60.lib','c3319b9993daf6f4ac46299e4c0ce51c697436b3fba4728aed7f0c1d8679e2e1'),
 ('sky130_sram_2kbyte_1rw1r_32x512_8/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib','8656384775f5e10b44bed97b7193dd3188ce8cd60b7c8e02a5a4ad9e35ed03ba')):
    prov['libraries_and_LEFs'][rel]=check(views/rel,s)
base=j(place/'evidence.json')['arms']
spec={
 'A':{'odb':'619fd865013c2d5f0a531d72e8ef57c4326517de3968cffee807038c7e9d0ee4',
      'def':'840c26bc5dc204bdb0691602f0b1172231ed5896d6bdb7a18a6e9fa9f8bdaa6d',
      'tree':'bbffdd5eec9f142d0189c84f35745ae290143bbbafa9db416101e7631650452e','history':'',
      'netlist':'64c85764c56d2670b552ac5d2390c91f5215cb482cfbafa9d32380f4bd7936c9',
      'from':'_103303_/Q','to':'_108021_/D','through1':'_054638_/Y','through2':''},
 'D1':{'odb':'c73da8d1ad73b632ade72838355aae76bf431accaba565198c13e9b1f0330be0',
      'def':'eee1329ffc3c2402cc21c14f524b3c4c6bcb1cd0df15578fd86809afeb8ad3ae',
      'tree':'f267d0d469b0ebadeeb0edfcd52e3fd9c551ccad824f502979bca91fdcd44dd8','history':'_111627_/D',
      'netlist':'2500ec77e33a03be036d8c0aa82e7a36b95d88e528fbcbcb9a1c149cb747359f',
      'from':'_104382_/Q','to':'_105564_/D','through1':'_069493_/Y','through2':'_069496_/Y'},
}
for a,b in spec.items():
    home=placements/a
    lock=j(mapped/a/'summary.json')
    must(base[a]['contraction']['trial_odb']==b['odb'],'sealed post-reset ODB')
    for f,k in [('trial.odb','odb'),('trial.def','def'),('verified-tree.txt','tree')]:check(home/f,b[k])
    b['old_log']=check(home/'rc.log',base[a]['after']['log_sha256'])
    must(fixed['netlists'][a]==lock['netlist_sha256']==b['netlist'],'sealed mapped source')
    check(mapped/a/'r4_soc.v',b['netlist'])
    check(mapped/a/'netlist.json',lock['netlist_json_sha256'])
    g=j(mapped/a/'netlist.json')['modules']['r4_soc']
    must(sorted(g['ports'])==['clk','irq_gemm','sys_rst_n'],'raw SoC ABI')
    b['root']=fixed['reset_root_ff'][a]
    orig=(home/'rc.log').read_text().split('\nPATH setup\n',1)[1].split('\nPATH hold\n',1)[0]
    must(all(p in orig for p in (b['from'],b['to'],b['through1'],b['through2'])),'declared old path pins')
tool=Path(shutil.which('openroad'))
prov['openroad_sha256']=h(tool)
ver=subprocess.check_output([tool,'-version'],text=True,timeout=15).strip()
must(ver==fixed['openroad']=='v2.0-17598-ga008522d8','OpenROAD version')
prov['openroad']=ver
prov['arms']=spec
script=(place/'measure.tcl').read_text()
old='read_sdc [file join $input r4_soc.sdc]\nif {[llength [get_clocks clk]]!=1} {error "clock not found"}'
new='read_sdc $::env(CLOCK_SDC)\nif {[llength [get_clocks *]]!=1 || [llength [get_clocks clk]]!=1} {error "expected one clock clk"}'
must(script.count(old)==1 and script.count('\nreport_tns -digits 6')==1,'precise report-only overlay anchors')
script=script.replace(old,new).replace('\nreport_tns -digits 6',r'''
# Report-only additions; same timing graph/constraints.
foreach {s d} {accQ accD regQ opD opQ regD regQ p0D p0Q regD regQ p1D p1Q regD} {
    brief [format "%s_%s_hold" $s $d] -from [set $s] -to [set $d] -path_group clk -path_delay min
}
proc directed_pin {k} {
    set p [get_pins -quiet $::env($k)]
    if {[llength $p]!=1} {error "directed old endpoint $k not present"}
    return $p
}
set oq [directed_pin OLD_Q]
set od [directed_pin OLD_D]
brief original_same_Q_D_setup -from $oq -to $od -path_group clk -path_delay max
set select [list -from $oq -through [directed_pin OLD_THROUGH1]]
if {$::env(OLD_THROUGH2) ne ""} {lappend select -through [directed_pin OLD_THROUGH2]}
brief original_through_setup {*}$select -to $od -path_group clk -path_delay max
report_tns -digits 6''')
must(not re.search(r'(?m)^\s*(write_db|write_def|place|repair_|set_false_path|set_multicycle_path|set_disable_timing)',script),'read-only reporter')
out.mkdir()
(out/'measure_100mhz.tcl').write_text(script)
prov['measure_used_sha256']=h(out/'measure_100mhz.tcl')
d(out/'preflight.json',prov)
print('PREFLIGHT PASS',ver,prov['measure_used_sha256'],flush=True)
results={}
for a,b in spec.items():
    home=placements/a
    opt={'RESET_INPUT':str(inputs),'CLOCK_SDC':str(sdc),'SRAM_VIEWS':str(views),
         'SRAM_ARCS_TCL':str(place/'sram_arcs.tcl'),'INPUT_DB':str(home/'trial.odb'),
         'RESET_TREE_NETS':str(home/'verified-tree.txt'),'ROOT_FF':b['root'],
         'HISTORY_PIN':b['history'],'SETUP_CENSUS':'1','OLD_Q':b['from'],'OLD_D':b['to'],
         'OLD_THROUGH1':b['through1'],'OLD_THROUGH2':b['through2']}
    fname=out/(a+'.log')
    print('OBSERVE',a,flush=True)
    try:
        with fname.open('x') as log:
            subprocess.run([tool,'-no_init','-exit','-threads','1',out/'measure_100mhz.tcl'],
                env=dict(os.environ,**opt),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
    finally:
        check(home/'trial.odb',b['odb'])
        check(home/'trial.def',b['def'])
        check(sdc,prov['sdc_10ns_sha256'])
    text=fname.read_text()
    must('TIMING_SCREEN_COMPLETE' in text and 'CENSUS_COMPLETE' in text and not re.search(r'\[ERROR|^Error:',text,re.M),'guarded STA completed')
    must(re.findall(r'^clk\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$',text,re.M)==[('10.00','0.00','5.00')],'logged one exact 10ns ideal waveform')
    results[a]={'log_sha256':h(fname),'trial_odb_unchanged':True,'trial_def_unchanged':True}
    d(out/'completed.json',results)
    print('OBSERVED',a,results[a]['log_sha256'],flush=True)
