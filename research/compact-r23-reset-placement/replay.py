#!/usr/bin/env python3
"""Recreate accepted matched reset-only trial from exact read-only placement ODBs."""
from pathlib import Path
import sys,subprocess,json,os,hashlib
HERE=Path(__file__).resolve().parent
if len(sys.argv)!=5:
    raise SystemExit('usage: replay.py PLACEMENT_OUT MAPPING_RECIPE SRAM_VIEWS FRESH_OUT')
PLACED,MAP,VIEWS,OUT=(Path(p).resolve() for p in sys.argv[1:])
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(b,s):
    if not b:raise ValueError(s)
arms={'r32':('22927cb2d68e2b883432974952e1c849ac920bd7fc549525cc046469a455b54c','_102530_'),
    'r23-shared':('94c519e7680b379887a72775e1c5797f2f29cc7e3467d6b616b6efe6c9fe4339','_097402_')}
for n,(sha,_) in arms.items():need(h(PLACED/n/'placed.odb')==sha,'exact first-stage ODB '+n)
I=PLACED/'inputs'
for n,sha in (
    ('cells-ss.lib','fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42'),
    ('r4_soc.sdc','4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404')
): need(h(I/n)==sha,n)
need(h(MAP/'views.sha256')=='f188b39eab50a44a81aa37b3a8e5b8f66adc8fbe867d8dfdbf7dc360d400ce61','SRAM view manifest')
need(h(MAP/'sram_arcs.tcl')=='1260ed05f0e22e4de59ea2e32579bb0bf514c7ccf8da75b269085841846ca6eb','arc coverage helper')
for ln in (MAP/'views.sha256').read_text().splitlines():
    sha,p=ln.split();need(h(VIEWS/p)==sha,'SRAM view '+p)
version=subprocess.check_output(['openroad','-version'],text=True).strip()
need(version=='v2.0-17598-ga008522d8','OpenROAD version')
OUT.mkdir(); T=OUT/'trial-v2'; T.mkdir()
def run(command,env,log,guard,marker=None):
    with log.open('w') as f:
        subprocess.run(command,env=dict(os.environ,**env),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=guard)
    t=log.read_text()
    if marker:
        need(marker in t and '[ERROR ' not in t and 'Error:' not in t,'incomplete tool result '+log.name)
openroad=['openroad','-no_init','-exit','-threads','1']
env={'RESET_INPUT':str(I),'SRAM_VIEWS':str(VIEWS),'SRAM_ARCS_TCL':str(MAP/'sram_arcs.tcl')}
for n,(_,ff) in arms.items():
    trial=T/n;trial.mkdir()
    run(openroad+[HERE/'repair-v2.tcl'],
        {**env,'RESET_RUN':str(trial),'PLACED_ODB':str(PLACED/n/'placed.odb')},
        trial/'repair.log',180,'RESET_TRIAL_READY')
py=[sys.executable,'-B']
run(py+[HERE/'contract.py',T,I/'cells-ss.lib',PLACED],{},T/'connectivity.json',75)
run(py+[HERE/'check_trial_rows.py',PLACED,T],{},T/'geometry.json',75)
(OUT/'base-tree.txt').write_text('rst_n\n')
for n,(_,ff) in arms.items():
    trial=T/n
    for db,nets,log in (
        (PLACED/n/'placed.odb',OUT/'base-tree.txt',OUT/f'base-{n}-rc.log'),
        (trial/'trial.odb',trial/'verified-tree.txt',trial/'rc.log'),
    ):
        run(openroad+[HERE/'measure.tcl'],{**env,'INPUT_DB':str(db),'RESET_TREE_NETS':str(nets),'ROOT_FF':ff},log,150,'TIMING_SCREEN_COMPLETE')
run(py+[HERE/'timing_reduce.py',OUT],{},OUT/'timing.json',75)

