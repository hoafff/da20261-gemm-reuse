#!/usr/bin/env python3
"""Common nominal raw-SoC warm/P0 replay, four controls then enabled-only cuts."""
import hashlib,importlib.util,json,re,shlex,subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent
REPO,OUT,PIN_EVIDENCE=(Path(x).resolve() for x in sys.argv[1:4])
R=H/'warm-tools'
resume=sys.argv[4:]==['--resume-cuts']
assert not sys.argv[4:] or resume
F=REPO/'front-end';SD=F/'standalone'
ARMS=(('W32off','r32',0),('W32on','r32',1),('W23off','r23',0),('W23on','r23',1))
def bsha(b):return hashlib.sha256(b).hexdigest()
def h(p):return bsha(p.read_bytes())
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def run(av,wd,secs,log):
    with log.open('x') as f:subprocess.run(av,cwd=wd,stdout=f,stderr=subprocess.STDOUT,timeout=secs,check=True)
def resolve(name,fn):
    s=importlib.util.spec_from_file_location(name,R/fn);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
pin=json.loads(PIN_EVIDENCE.read_text())
assert pin['total_pin_jobs']==56 and pin['d_width_parity'], 'must qualify entire pin suite first'
m=H/'inputs/warm.sha256'
assert blob(m)=='cec936d9aa435d22a33abd4574c336a2aacfafa6'
lock={p.removeprefix('./'):x for x,p in (l.split() for l in m.read_text().splitlines())}
for n in ('check.py','fixture.py','tb_warm.sv','evidence.json','witness.json'):assert h(R/n)==lock[n],n
for n,base,size,dig in (('BASE.sha256',REPO,38,'8ca8ed0e9fd13e058f91a97124fa59f50971169e'),
                        ('SHA256SUMS',SD,35,'4e333807f85bf6d9e743a9c22266663e06f55be1')):
    assert blob(SD/n)==dig
    q=[l.split() for l in (SD/n).read_text().splitlines()]
    assert len(q)==size and all(h(base/p)==s for s,p in q),'all inputs pinned'
C={'r32':'af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f',
   'r23':'73fb3c65dc8658023186c72d2794d306b87d531b1f01faa3dd8cc38909b473c8'}
for k,v in C.items():assert h(H/'composed'/f'{k}.sv')==v
if not resume:
    OUT.mkdir()
    run([sys.executable,'-B',str(R/'fixture.py'),str(OUT/'fixture')],R,30,OUT/'fixture.log')
image=OUT/'fixture/firmware.hex';img=(OUT/'fixture/firmware.bin').read_bytes()
assert h(image)=='3a37a82695ef5fa3a93fa93f455bf028dcc939d5dac3804fb9f1bfed3140a78f'
assert bsha(img)=='fc90513809d5db6141351f015d4245456718980f95e37467d862924e58ac27f6'
soc=(F/'rtl/soc/r4_soc.sv').read_text();fl=(F/'rtl/compact.f').read_text();
old='r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core ('
assert soc.count(old)==fl.count('rtl/compact/r4_core.sv\n')==fl.count('rtl/soc/r4_soc.sv\n')==1
chk=resolve('validate_warm','check.py')
hist=json.loads((R/'evidence.json').read_text())
warm_lock=json.loads((R/'witness.json').read_text())
controls={};routes={}
for arm,k,mode in ARMS:
    q=OUT/arm
    if not resume:
        q.mkdir()
        x=q/'r4_soc_trial.sv'
        x.write_text(soc.replace(old,f'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A), .SAMEGROUP_AB({mode})) core ('))
        f=q/'files.f'
        f.write_text(fl.replace('rtl/compact/r4_core.sv\n',str(H/'composed'/f'{k}.sv')+'\n').replace('rtl/soc/r4_soc.sv\n',str(x)+'\n'))
        arg=['verilator','--binary','--timing','--assert','--top-module','tb_warm','-j','3',
           '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
           '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
           '--timescale','1ns/1ps','standalone/sim/vendor_fix.vlt','-DR4_MACRO_SIM',
           '--Mdir',str(q/'obj'),'-f',str(f),'../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
           '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',str(R/'tb_warm.sv')]
        (q/'command.txt').write_text(shlex.join(arg)+'\n')
        print('BUILD_RAW',arm,flush=True)
        run(arg,F,180,q/'build.log')
    routes[arm]=[str(q/'obj/Vtb_warm'),f'+IMAGE={image}','+verilator+rand+reset+2','+verilator+seed+73']
    if not resume:run(routes[arm],q,30,q/'control.log')
    else:assert (q/'obj/Vtb_warm').is_file() and not (q/'warm.log').exists()
    controls[arm]=chk.verify(q/'control.log',img,False)
    print('CONTROL_RAW',arm,controls[arm][1]['sha256'],flush=True)
for a,b in (('W32off','W23off'),('W32on','W23on')):
    assert controls[a]==controls[b],'non-identical qualified width control'
for a in ('W32off','W23off'):assert controls[a][1]['epochs'][0]['first_candidate'] is None,'off control must not arm reset'
for a in ('W32on','W23on'):assert json.dumps(controls[a][1],sort_keys=True)==json.dumps(warm_lock['control'],sort_keys=True),'controls must match exact published enabled witness'
e=warm_lock['witness'][0]
prefix=[l for l in controls['W32on'][0] if chk.cycle(l)<=e]
assert bsha(('\n'.join(prefix)+'\n').encode())==warm_lock['control_through_cut_sha256']
(OUT/'frozen-before-cut.json').write_text(json.dumps(dict(witness=warm_lock['witness'],
    prefix_sha256=warm_lock['control_through_cut_sha256'],controls={a:y for a,(x,y) in controls.items()}),sort_keys=True,indent=2)+'\n')
results={}
for a in ('W32on','W23on'):
    p=OUT/a
    run(routes[a]+[f'+CUT={e}'],p,30,p/'warm.log')
    x,y=chk.verify(p/'warm.log',img,True)
    assert [l for l in x if chk.cycle(l)<=e and not l.startswith('CUT ')]==prefix,'through-cut prefix differs'
    assert json.dumps(y,sort_keys=True)==json.dumps(hist['warm'],sort_keys=True),'complete reset replay differs from prior enabled D'
    results[a]=(x,y)
    print('CUT_RAW',a,e,y['sha256'],flush=True)
assert results['W32on']==results['W23on']
doc=dict(enabled_width_equality=True,disabled_controls_only=True,common_cut_edge=e,
         witness=warm_lock['witness'],prefix_sha256=warm_lock['control_through_cut_sha256'],
         controls={a:y for a,(x,y) in controls.items()},warm={a:y for a,(x,y) in results.items()},
         previous_enabled_D_matched=True,pin_evidence_sha256=h(PIN_EVIDENCE),
         scope='one raw powered-initialized SoC legal nominal cut; no pin loader, no repeated reset/weird faults/PPA')
(OUT/'evidence.json').write_text(json.dumps(doc,sort_keys=True,indent=2)+'\n')
