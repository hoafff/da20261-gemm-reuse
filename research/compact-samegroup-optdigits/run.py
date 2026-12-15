#!/usr/bin/env python3
"""Replay the preregistered 3 × 33 application smoke in a fresh output directory."""
from pathlib import Path
import argparse, hashlib, io, json, re, shlex, subprocess, sys, tarfile
import concurrent.futures as cf

HERE=Path(__file__).resolve().parent
BASE='508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb'
TOOL='Verilator 5.055 devel rev v5.054-621-gdca5d296d (mod)'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('repo',type=Path,help='Git repository containing the pinned reference blobs')
parser.add_argument('candidate',type=Path,help='exact D core produced by the published C then D generators')
parser.add_argument('out',type=Path,help='fresh output directory')
parser.add_argument('--ref',default=BASE,help='alternative Git commit only if all 108 inputs match')
parser.add_argument('--eda',default='verilator',help='Verilator command or launcher')
parser.add_argument('--vendor-rule',type=Path,help='exact pinned vendor diagnostic rule, if not in repo Git objects')
parser.add_argument('--prepare-only',action='store_true',help='validate sources and recreate fixtures without compiling or simulating')
args=parser.parse_args()
OUT=args.out.resolve()
OUT.mkdir(parents=True,exist_ok=False)
STORE=args.repo.resolve()
F=args.ref
CAND=args.candidate.resolve()
CAND_SHA='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
RULE_SOURCE='front-end/standalone/sim/vendor_fix.vlt'
VENDOR_RULE=OUT/'vendor_diagnostics.vlt'
VENDOR_RULE.write_bytes(args.vendor_rule.read_bytes() if args.vendor_rule else subprocess.check_output(
    ['git','--no-lazy-fetch','-C',STORE,'show',f'{BASE}:{RULE_SOURCE}']))
COLD_ARCHIVE='evidence/compact/dispatch/runs.tar.gz'
FW_SHA='a04bd9b3c91f5dae249651929cfa3c748d2d14137e7d7443eab4b265900a71d7'
PREREG_SHA='b3ce327b94f52970902f0d482de4ab50d6470bead2c13139174cddee210c7d85'
EDA=shlex.split(args.eda)
def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,why):
    if not ok: raise ValueError(why)
def git(rel):return subprocess.check_output(['git','--no-lazy-fetch','-C',STORE,'show',f'{F}:{rel}'])
def replace(t,a,b):
    check(t.count(a)==1,a)
    return t.replace(a,b)
def hexw(p,b):
    check(len(b)%4==0,'word ABI')
    p.write_text(''.join(f'{int.from_bytes(b[i:i+4],"little"):08x}\n' for i in range(0,len(b),4)))
check(sha((HERE/'preregister.md').read_bytes())==PREREG_SHA,'registered protocol')
check(sha(CAND.read_bytes())==CAND_SHA,'candidate pin')
check(sha(VENDOR_RULE.read_bytes())=='e873ce6578aac96da5b61c53315428f68a709fdce845401577976673b2443cbd','published vendor diagnostic suppression')
src=OUT/'src';src.mkdir()
inventory={}
for row in (HERE/'sources.tsv').read_text().splitlines():
    digest,rel=row.split('\t')
    data=git(rel)
    check(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==digest,rel)
    p=src/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    inventory[rel]=sha(data)
check(len(inventory)==108,'baseline inventory')
print('PINNED_BASE_BLOBS',len(inventory),flush=True)
gz=git(COLD_ARCHIVE)
check(hashlib.sha1(b'blob '+str(len(gz)).encode()+b'\0'+gz).hexdigest()=='9f193422b21ae558edb71482dd16c9e7d4518396','archived archive Git blob')
with tarfile.open(fileobj=io.BytesIO(gz),mode='r:gz') as ar:
    fw=ar.extractfile('firmware.bin').read()
check(sha(fw)==FW_SHA and len(fw)==2688,'exact archived ELF image')
FRONT=src/'front-end'
APP=src/'software/apps/optdigits_mlp'
sys.path.insert(0,str(FRONT/'dv'))
from sequences.optdigits import read_test,ram_image,bytes_i8
from env.scoreboard import golden
q=json.loads((APP/'model.json').read_text())
raw,truth=read_test(APP/'data/uci.zip')
check(len(truth)==1797,'same UCI split')
weights=[bytes_i8(q[name]) for name in ('w1','w2')]
transposed=[bytes_i8(zip(*q[name])) for name in ('w1','w2')]
def scalar_alt(row):
    A=list(row[:-1])
    c1=[q["b1"][c] for c in range(32)]
    for z,w in zip(A,q['w1'],strict=True):
        for j,v in enumerate(w):c1[j]+=z*v
    h=[min(127,(max(v,0)+2**(q['shift']-1))//2**q['shift']) for v in c1]
    c2=[0]*10
    for v,w in zip(h,q['w2'],strict=True):
        for j,b in enumerate(w):c2[j]+=v*b
    y=max(range(10),key=lambda j:c2[j]+q['b2'][j])
    def i32(x):return b''.join(v.to_bytes(4,'little',signed=True) for v in x)
    return [bytes(A),i32([v-b for v,b in zip(c1,q['b1'],strict=True)]),bytes(h),i32(c2),i32([y])],y
refs=[]
for row in truth[:32]:
    want=scalar_alt(row)
    check(want==golden(row[:64],q),'scalar oracle discrepancy')
    refs.append(want)
cases=[(i,1) for i in range(32)]+[(0,32)]
for i,m in cases:
    ww=OUT/f'm{m}-{i:02d}'
    ww.mkdir()
    image=ram_image(fw,weights,transposed,q,raw,truth,i,m,0,False,preload_transposed=True)
    check(image[:len(fw)]==fw and len(image)==16384,'unchanged SDK boot binary')
    hexw(ww/'image.hex',image)
    hexw(ww/'gold.hex',b''.join(refs[k][0][z] for z in range(5) for k in range(i,i+m)))
# Reuse original five-tensor/label bench and add one passive collector.
original=(FRONT/'dv/tb/tb_compact_mlp.sv').read_text()
monitor=r'''
    int jobs_seen, job_tick, job_a, job_b, job_c, perf_cycle;
    bit live_job;
    always @(posedge clk) if (dut.rst_n) begin
        perf_cycle++;
        if (dut.launch) begin
            if (live_job || jobs_seen>=2) $fatal(1,"unexpected job launch");
            jobs_seen++;
            live_job=1; job_tick=perf_cycle;
            job_a=0; job_b=0; job_c=0;
        end
        if (dut.fabric.dma_access) begin
            if (!live_job) $fatal(1,"DMA without active test job");
            if (dut.dwr && dut.daddr>=dut.c && dut.daddr<dut.end_c) job_c++;
            else if (!dut.dwr && dut.daddr>=dut.a && dut.daddr<dut.end_a) job_a++;
            else if (!dut.dwr && dut.daddr>=dut.b && dut.daddr<dut.end_b) job_b++;
            else $fatal(1,"unclassified accepted normal DMA");
        end
        if (dut.complete) begin
            if (!live_job || dut.fabric.dma_access) $fatal(1,"complete boundary");
            $display("APP_JOB layer=%0d cycles=%0d a=%0d b=%0d c=%0d",
                      jobs_seen,perf_cycle-job_tick,job_a,job_b,job_c);
            live_job=0;
        end
    end
'''
tb=OUT/'tb_compact_mlp.sv'
tb.write_text(replace(original,"    wire marker = store && dut.c_addr=='hf90;","    wire marker = store && dut.c_addr=='hf90;\n"+monitor))
fos=(FRONT/'rtl/compact.f').read_text()
cand_soc=OUT/'r4_soc_param.sv'
cand_soc.write_text(replace((FRONT/'rtl/soc/r4_soc.sv').read_text(),
    'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core (',
    'r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A), .SAMEGROUP_AB(\x60SG_AB_MODE)) core ('))
cand_f=OUT/'compact_d.f'
cand_f.write_text(replace(replace(fos,'rtl/compact/r4_core.sv',str(CAND)),'rtl/soc/r4_soc.sv',str(cand_soc)))
version=subprocess.check_output(EDA+['--version'],text=True).strip()
check(version==TOOL,'pinned simulator version')
(OUT/'manifest.json').write_text(json.dumps(
    dict(preregister=PREREG_SHA,candidate=CAND_SHA,firmware=FW_SHA,tool=version,baseline=inventory,
         vendor_rule=sha(VENDOR_RULE.read_bytes()),instrumentation=sha(tb.read_bytes()),new_soc=sha(cand_soc.read_bytes())),indent=2)+'\n')
if args.prepare_only:
    print('PREPARED exact firmware, source, candidate, tool and 33 fixtures',flush=True)
    sys.exit(0)
def run_arm(pair):
    arm,flag=pair
    loc=OUT/arm;loc.mkdir()
    cmd=EDA+['--binary','--timing','--assert','-j','2','--top-module','tb_compact_mlp',
         '-Wno-fatal','-Wno-WIDTHEXPAND','-Wno-WIDTHTRUNC','-Wno-TIMESCALEMOD',
         '-MAKEFLAGS','VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=',
         '--Mdir',loc/'obj','--timescale','1ns/1ps','-Idv/tb',VENDOR_RULE,'-DR4_MACRO_SIM','-f',FRONT/'rtl/compact.f' if flag is None else cand_f,
         '../vendor/sky130-sram/sram22/sram22_128x32m4w8.v',
         '../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v',tb]
    if flag is not None:cmd.insert(len(EDA),f'-DSG_AB_MODE={flag}')
    with (loc/'build.log').open('w') as f:
        subprocess.run(cmd,cwd=FRONT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
    exe=loc/'obj/Vtb_compact_mlp'
    print('BUILT',arm,sha(exe.read_bytes()),flush=True)
    evidence=[]
    for i,m in cases:
        tr=OUT/f'm{m}-{i:02d}'
        image=tr/'image.hex';goal=tr/'gold.hex'
        image_sha,goal_sha=sha(image.read_bytes()),sha(goal.read_bytes())
        cmd=[exe,f'+IMAGE={image}',f'+GOLD={goal}','+verilator+rand+reset+2','+verilator+seed+73']
        res=subprocess.run(cmd,cwd=loc,capture_output=True,text=True,timeout=60)
        log=res.stdout+res.stderr
        (loc/f'm{m}-{i:02d}.log').write_text(log)
        check(res.returncode==0,(arm,i,m,'simulation/trace gate'))
        stages={int(a):int(c) for a,_,c in re.findall(r'^COMPACT_OCR_STAGE marker=(\d+) tick=(\d+) cycles=(\d+)$',log,re.M)}
        z=re.search(r'^COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)$',log,re.M)
        check(z and int(z[1])==m and set(stages)==set(range(2,7)) and int(z[2])==sum(stages.values()),'complete and exact phase sum')
        jobs=[[int(x) for x in t] for t in re.findall(r'^APP_JOB layer=(\d+) cycles=(\d+) a=(\d+) b=(\d+) c=(\d+)$',log,re.M)]
        fc=[[int(x) for x in t] for t in re.findall(r'^COMPACT_FC layer=(\d+) starts=(\d+) dones=(\d+) dma=(\d+)$',log,re.M)]
        check(len(jobs)==2 and len(fc)==2 and [j[0] for j in jobs]==[1,2],'two layer jobs observed')
        check([j[2:] for j in jobs]==[[16*m,512*((m+7)//8),32*m],[8*m,112*((m+7)//8),10*m]],'exact A/B/C physical traffic')
        check(fc==[[j[0],1,1,sum(j[2:])] for j in jobs],'DMA totals over original marker window')
        check(image_sha==sha(image.read_bytes()) and goal_sha==sha(goal.read_bytes()),'input/image not changed')
        evidence.append(dict(i=i,m=m,image_sha=image_sha,gold_sha=goal_sha,marker1to6=int(z[2]),stages=stages,jobs=jobs,fc=fc))
    (loc/'result.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print('PASS',arm,len(evidence),flush=True)
    return evidence
arms=[('reference',None),('d_serial',0),('d_overlap',1)]
with cf.ThreadPoolExecutor(max_workers=2) as ex:
    reports=list(ex.map(run_arm,arms))
for a,b,c in zip(*reports,strict=True):
    check((a['i'],a['m'],a['image_sha'],a['gold_sha'])==(b['i'],b['m'],b['image_sha'],b['gold_sha'])==(c['i'],c['m'],c['image_sha'],c['gold_sha']),'pair identity')
    check(a['fc']==b['fc']==c['fc'],'no changed DMA per layer')
summary={}
for m in [1,32]:
    summary[m]={}
    for (name,_),rr in zip(arms,reports,strict=True):
        ss=[x for x in rr if x['m']==m]
        summary[m][name]=dict(app=sum(x['marker1to6'] for x in ss),
             phase=[sum(x['stages'][p] for x in ss) for p in range(2,7)],
             cycles_fc=[sum(x['jobs'][p][1] for x in ss) for p in range(2)],
             p0_a_b_c=[[sum(x['jobs'][p][q] for x in ss) for q in range(2,5)] for p in range(2)],
             boots=len(ss),labels_checked=len(ss)*m)
summary['equal_reference_d_serial']=reports[0]==reports[1]
for m in [1,32]:
    pairs=[(b,c) for b,c in zip(reports[1],reports[2],strict=True) if b['m']==m]
    summary[m]['counts_savings']={state:sum(yes(x['marker1to6']-y['marker1to6']) for x,y in pairs) for state,yes in [('faster',lambda d:d>0),('equal',lambda d:d==0),('slower',lambda d:d<0)]}
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary),flush=True)

