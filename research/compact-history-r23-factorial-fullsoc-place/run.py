#!/usr/bin/env python3
"""Exactly one validated placement and accepted reset treatment per pinned arm."""
import csv,hashlib,json,os,subprocess,sys
from pathlib import Path
MAP,TECH,VIEWS,OUT=(Path(v).resolve() for v in sys.argv[1:5])
H=Path(__file__).resolve().parent
arms=('W32on','W23off','W23on')
pins={
  'W32on':'2500ec77e33a03be036d8c0aa82e7a36b95d88e528fbcbcb9a1c149cb747359f',
  'W23off':'37ba8542fb12ad0f9a8ec2a50b84c302d293e7bd8edb4652d8d5908ad6b0c6cc',
  'W23on':'5d5ab02d94cd28497232ea4c99cbc3ffd0a46b09f7a2c52fced474d2c6679693'}
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(x,s):
    if not x:raise ValueError(s)
need(h(MAP/'evidence.json')=='8cf73c5b81c9885c3c319fb9bba501bf24b2a5c0c6563b1de7820fa52244019d','sealed map evidence')
need(h(H/'GATES.txt')=='02c82f1a7a5c378bcb51fe8589f2d64e9c0f5de43ecb93e3b301e9cc26c3f4e8','preregistered unchanged trial')
lock={a:json.loads((MAP/a/'summary.json').read_text()) for a in arms}
j=json.loads((MAP/'evidence.json').read_text())
need([lock[a] for a in arms]==[row for row in j['arm_summaries'] if row['arm'] in arms],'complete accepted map lock')
need(all(h(MAP/a/'r4_soc.v')==lock[a]['netlist_sha256']==pins[a] and
         h(MAP/a/'netlist.json')==lock[a]['netlist_json_sha256'] for a in arms),'fresh exact serialized netlist and mapped graph')
need([lock[a]['stdcell_count'] for a in arms]==[56211,52244,52715] and
     [lock[a]['mapped_reset_load_counts']['internal_inputs'] for a in arms]==[3018,2996,2998],'exact mapped totals')
need(lock['W32on']['history_state'][0]['inst']=='_111627_' and lock['W23on']['history_state'][0]['inst']=='_104635_' and not lock['W23off']['history_state'],
     'exact replacement endpoints in enabled arms')
v=subprocess.check_output(['openroad','-version'],text=True).strip()
need(v=='v2.0-17598-ga008522d8','OpenROAD version')
root={}
for a in arms:
    g=json.loads((MAP/a/'netlist.json').read_text())['modules']['r4_soc']
    r=g['netnames']['rst_n']['bits'];e=g['ports']['sys_rst_n']['bits']
    drivers=[n for n,c in g['cells'].items() if c['connections'].get('Q')==r and c['type']=='DFFRX1']
    need(len(drivers)==1,'unique structural reset root')
    c=g['cells'][drivers[0]]['connections']
    need(c['RN']==e and c['CK']==g['ports']['clk']['bits'],'second synchronizer reset/clock')
    root[a]=drivers[0]
views={f:sha for sha,f in (x.split() for x in (H/'views.sha256').read_text().splitlines())}
tech={q['path']:q['sha256'] for q in csv.DictReader((H/'tech-manifest.tsv').open(),delimiter='\t')}
for f,s in views.items():need(h(VIEWS/f)==s,'SRAM view '+f)
for f,s in tech.items():need(h(TECH/f)==s,'technology '+f)
stages={'tech.lef':TECH/'lef/sky130_scl_9T.tlef','cells.lef':TECH/'lef/sky130_scl_9T.lef',
        'physical.lef':TECH/'lef/sky130_scl_9T_phyCells.lef','cells-ss.lib':TECH/'lib/sky130_ss_1.62_125_nldm.lib',
        'operand.lef':VIEWS/'sram22_128x32m4w8/sram22_128x32m4w8.lef',
        'system.lef':VIEWS/'sky130_sram_2kbyte_1rw1r_32x512_8/sky130_sram_2kbyte_1rw1r_32x512_8.lef',
        'r4_soc.sdc':H/'r4_soc.sdc'}
need(h(stages['r4_soc.sdc'])=='4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404','literal SDC')
OUT.mkdir()
print('EXACT MAPS/LEFS/VIEWS VERIFIED',h(MAP/'evidence.json'),v,root,flush=True)
I=OUT/'inputs';I.mkdir()
for n,p in stages.items():(I/n).symlink_to(p)
(OUT/'fixed-inputs.json').write_text(json.dumps(dict(openroad=v,threads=1,netlists=pins,libs={n:h(p) for n,p in stages.items()},reset_root_ff=root),sort_keys=True,indent=2)+'\n')
def run(cmd,env,log,ttl,guard=None):
    with log.open('x') as f:
        subprocess.run(cmd,env=dict(os.environ,**env),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=ttl)
    if guard:
        s=log.read_text()
        need(guard in s and '[ERROR ' not in s and 'Error:' not in s,'guarded OpenROAD result '+log.name)
base=['openroad','-no_init','-exit','-threads','1']
py=[sys.executable,'-B']
for name,marker,ttl in [('floor.tcl','FLOORPLAN PREPARED',90),('place-only.tcl','GEOMETRY_PLACEMENT_COMPLETE',180)]:
    for a in arms:
        p=OUT/a
        if name=='floor.tcl':p.mkdir()
        print(name,a,flush=True)
        run(base+[H/name],dict(PLACE_RUN=str(p),PLACE_INPUT=str(I),NETLIST=str(MAP/a/'r4_soc.v'),CELL_COUNT=str(lock[a]['stdcell_count'])),p/(name+'.log'),ttl,marker)
    flag='--floor' if name=='floor.tcl' else '--placed'
    run(py+[H/'check_geometry.py',OUT,flag],{},OUT/(flag[2:]+'-geometry.txt'),45)
run(py+[H/'check_rows.py',OUT],{},OUT/'placed-rows.json',90)
placed=json.loads((OUT/'placed-rows.json').read_text())
(OUT/'sealed-contract.json').write_text(json.dumps({a:dict(placed_odb_sha256=placed[a]['placed_odb_sha256'],reset_sinks=lock[a]['mapped_reset_load_counts']['internal_inputs']) for a in arms},sort_keys=True,indent=2)+'\n')
Q=OUT/'trial-v2';Q.mkdir()
env={'RESET_INPUT':str(I),'SRAM_VIEWS':str(VIEWS),'SRAM_ARCS_TCL':str(H/'sram_arcs.tcl')}
for a in arms:
    p=Q/a;p.mkdir()
    print('RESET_ONLY',a,flush=True)
    run(base+[H/'repair-v2.tcl'],{**env,'RESET_RUN':str(p),'PLACED_ODB':str(OUT/a/'placed.odb')},p/'repair.log',180,'RESET_TRIAL_READY')
run(py+[H/'contract.py',Q,I/'cells-ss.lib',OUT],{},Q/'connectivity.json',90)
run(py+[H/'check_trial_rows.py',OUT,Q],{},Q/'geometry.json',90)
print('ALL_RESET_GEOMETRY_AND_CONTRACTION_PASS',flush=True)
(OUT/'base-tree.txt').write_text('rst_n\n')
for a in arms:
    p=Q/a
    for state,snap,nets,log in (('untreated',OUT/a/'placed.odb',OUT/'base-tree.txt',OUT/f'base-{a}-rc.log'),
       ('treated',p/'trial.odb',p/'verified-tree.txt',p/'rc.log')):
        print('DIAGNOSTIC_RC',a,state,flush=True)
        run(base+[H/'measure.tcl'],{**env,'INPUT_DB':str(snap),'RESET_TREE_NETS':str(nets),'ROOT_FF':root[a],
             'HISTORY_PIN':(lock[a]['history_state'][0]['inst']+'/D') if a.endswith('on') else '',
             'SETUP_CENSUS':'1' if state=='treated' else '0'},log,240,'TIMING_SCREEN_COMPLETE')
print('FIXED_TRIAL_TOOL_RUNS_COMPLETE',flush=True)
