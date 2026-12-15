#!/usr/bin/env python3
"""Replay exactly one directed treatment from the checked post-reset checkpoint."""
from pathlib import Path
import hashlib,os,subprocess,sys
HERE=Path(__file__).resolve().parent
if len(sys.argv)!=6:
    raise SystemExit('usage: replay.py POST_RESET PLACEMENT MAPPING SRAM_VIEWS FRESH_OUT')
B,P,Q,V,D=(Path(a).resolve() for a in sys.argv[1:])
I=P/'inputs'
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(v,e):
    if not v:raise ValueError(e)
for f,s in ((B/'trial.odb','37152bb94eeed64fb60f7dcd1fd490a561ec8537632311da6cbb0edc6291634b'),
            (B/'verified-tree.txt','08b9a2c323a5aa2ad5f67330a94bbc78c7ae1df3942fe4b0f1f16adc374bc8c2'),
            (I/'r4_soc.sdc','4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404'),
            (I/'cells-ss.lib','fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42'),
            (Q/'sram_arcs.tcl','1260ed05f0e22e4de59ea2e32579bb0bf514c7ccf8da75b269085841846ca6eb'),
            (Q/'views.sha256','f188b39eab50a44a81aa37b3a8e5b8f66adc8fbe867d8dfdbf7dc360d400ce61'),
            (HERE/'PREREG.txt','c50390cc7914e4dcbba7d133bbc64f2bde466562b199b027c25b5b384003ce4d')):
    need(h(f)==s,'pinned input '+f.name)
for ln in (Q/'views.sha256').read_text().splitlines():
    sha,f=ln.split();need(h(V/f)==sha,'view '+f)
v=subprocess.check_output(['openroad','-version'],text=True).strip()
need(v=='v2.0-17598-ga008522d8','OpenROAD version')
D.mkdir(); T=D/'trial';T.mkdir()
(D/'PREREG.txt').write_bytes((HERE/'PREREG.txt').read_bytes())
E={'ROOT_FF':'_097402_','RESET_RUN':str(T),'PLACED_ODB':str(B/'trial.odb'),'RESET_TREE_NETS':str(B/'verified-tree.txt'),
   'RESET_INPUT':str(I),'SRAM_ARCS_TCL':str(Q/'sram_arcs.tcl'),'SRAM_VIEWS':str(V)}
S=['openroad','-no_init','-exit','-threads','1']
def run(a,env,t,p,marker=None):
    with p.open('w') as f:
        subprocess.run(a,env=dict(os.environ,**env),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=t)
    if marker:
        text=p.read_text()
        need(marker in text and '[ERROR ' not in text and 'Error:' not in text,'incomplete stage '+p.name)
run(S+[HERE/'treat.tcl'],E,180,T/'treat.log','DIRECTED_TRIAL_READY')
py=[sys.executable,'-B']
run(py+[HERE/'contract.py',T,B,P/'r23-shared',I/'cells-ss.lib'],{},75,D/'connectivity.json')
for arm,odb in [('baseline',B/'trial.odb'),('treated-reconnected',T/'trial.odb')]:
    run(S+[HERE/'measure.tcl'],{**E,'INPUT_DB':str(odb)},150,D/f'{arm}.log','TIMING_SCREEN_COMPLETE')
run(py+[HERE/'reduce.py',D,'treated-reconnected.log'],{},75,D/'decision.json')

