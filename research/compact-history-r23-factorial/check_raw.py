#!/usr/bin/env python3
"""Read-only walk of raw 4 control + 2 warm-cut runs."""
from pathlib import Path
from hashlib import sha256
import importlib.util,json,sys
H=Path(__file__).resolve().parent
P,Q=(Path(t).resolve() for t in sys.argv[1:3])
R=H/'warm-tools'
def h(p):return sha256(p.read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('old',R/'check.py')
ch=importlib.util.module_from_spec(spec);spec.loader.exec_module(ch)
j=json.loads((R/'evidence.json').read_text())
ref=json.loads((R/'witness.json').read_text())
arms=('W32off','W32on','W23off','W23on')
data=P/'fixture'/'firmware.bin'
assert h(data)=='fc90513809d5db6141351f015d4245456718980f95e37467d862924e58ac27f6'
controls={a:ch.verify(P/a/'control.log',data.read_bytes(),False) for a in arms}
enable=('W32on','W23on');off=('W32off','W23off')
assert controls[off[0]]==controls[off[1]] and controls[enable[0]]==controls[enable[1]]
assert all(json.dumps(controls[a][1],sort_keys=True)==json.dumps(ref['control'],sort_keys=True) for a in enable)
lock=ref['witness'][0]
prefix=[l for l in controls[enable[0]][0] if ch.cycle(l)<=lock]
assert sha256(('\n'.join(prefix)+'\n').encode()).hexdigest()==ref['control_through_cut_sha256']
assert all(not (P/a/'warm.log').exists() for a in off)
warm={a:ch.verify(P/a/'warm.log',data.read_bytes(),True) for a in enable}
assert all(json.dumps(warm[a][1],sort_keys=True)==json.dumps(j['warm'],sort_keys=True) and [l for l in warm[a][0] if ch.cycle(l)<=lock and not l.startswith('CUT ')]==prefix for a in enable)
assert warm[enable[0]]==warm[enable[1]]
doc=dict(enabled_width_equality=True,disabled_controls_only=True,common_cut_edge=lock,
         witness=ref['witness'],prefix_sha256=ref['control_through_cut_sha256'],
         controls={a:y for a,(x,y) in controls.items()},warm={a:y for a,(x,y) in warm.items()},
         previous_enabled_D_matched=True,pin_evidence_sha256=h(Q),
         scope='one raw powered-initialized SoC legal nominal cut; no pin loader, no repeated reset/weird faults/PPA')
print(json.dumps(doc,sort_keys=True,indent=2))
