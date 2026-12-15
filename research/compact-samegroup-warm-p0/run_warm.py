#!/usr/bin/env python3
"""Run exactly one frozen legally observed warm cut per arm."""
import json,subprocess,sys,hashlib,importlib.util
from pathlib import Path
H=Path(__file__).resolve().parent
R=Path(sys.argv[1]).resolve()
if len(sys.argv)!=3:raise SystemExit('usage: run_warm.py TRIALS WITNESS_JSON')
F=Path(sys.argv[2])
image=H/'fixture/firmware.hex'
def sh(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sh(image)=='3a37a82695ef5fa3a93fa93f455bf028dcc939d5dac3804fb9f1bfed3140a78f'
assert F.exists()
pre=subprocess.check_output([sys.executable,'-B',str(H/'check.py'),str(R),str(H/'fixture/firmware.bin')])
assert pre==F.read_bytes(),'freeze only exact qualified control witness before reset run'
f=json.loads(pre)
e=f['witness'][0]
for a in ('C','D'):
    wd=R/a
    cmd=[str(wd/'obj/Vtb_warm'),f'+IMAGE={image}','+verilator+rand+reset+2','+verilator+seed+73',f'+CUT={e}']
    with (wd/'warm.log').open('x') as log:subprocess.run(cmd,cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=30,check=True)
    print('WARM',a,'cut',e,sh(wd/'warm.log'),flush=True)
