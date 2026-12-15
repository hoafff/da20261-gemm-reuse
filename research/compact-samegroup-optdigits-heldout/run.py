#!/usr/bin/env python3
"""Replay fixed Optdigits remainder on exact retained smoke executables; never builds."""
import argparse, concurrent.futures as cf, hashlib, io, json, re, statistics, subprocess, sys, tarfile, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
a=argparse.ArgumentParser(description=__doc__)
a.add_argument('smoke',type=Path,help='retained original smoke run with src and exact executables')
a.add_argument('dispatch_archive',type=Path,help='published evidence/compact/dispatch/runs.tar.gz, exact Git blob')
a.add_argument('out',type=Path,help='fresh output directory')
a.add_argument('--prepare-only',action='store_true')
args=a.parse_args()
sm=args.smoke.resolve()
out=args.out.resolve()
out.mkdir(parents=True,exist_ok=False)
def check(cond,text):
    if not cond: raise ValueError(text)
def sha(b): return hashlib.sha256(b).hexdigest()
def rd(p,s):
    b=p.read_bytes()
    check(sha(b)==s,'SHA-256 mismatch: '+p.name)
    return b
ps='107d794142ac80604cf9cc1c48b4d94ecec56a06c445b58d7499f5fcbbcbfb76'
rd(HERE/'preregister.md',ps)
manifest_sha='69bbef5035ac404a68c153bcfae6d11e115ba9e73879e729c5efa376832a54ee'
hist=json.loads(rd(sm/'manifest.json',manifest_sha))
fw_sha='a04bd9b3c91f5dae249651929cfa3c748d2d14137e7d7443eab4b265900a71d7'
d0sha='095c0584f33cae0c18c241867b6b680b5102b3e9569f2118064cdda89cd5433a'
d1sha='7671b7ebd9961c35de34ed332ddceacc260c585eda68e5f8789aa1582e5cde90'
executables={arm:sm/arm/'obj/Vtb_compact_mlp' for arm in ('reference','d_serial','d_overlap')}
exsha=dict(reference=d0sha,d_serial=d0sha,d_overlap=d1sha)
for n,path in executables.items(): rd(path,exsha[n])
check(rd(sm/'reference/result.json','f56f1406fb2eb5d478dbdc2978eca91a6e4944d8804a000ed6aee24ab3be8e21')==
      rd(sm/'d_serial/result.json','f56f1406fb2eb5d478dbdc2978eca91a6e4944d8804a000ed6aee24ab3be8e21'),'prior ref and D0 provenance')
rd(sm/'d_overlap/result.json','50d3fefca2a10e943940af5cc708729a77948df31d1da9abb0b7b05f2db9b317')
src=sm/'src'
check(len(hist['baseline'])==108,'prior source count')
for p,h in hist['baseline'].items():rd(src/p,h)
gz=args.dispatch_archive.read_bytes()
check(hashlib.sha1(b'blob '+str(len(gz)).encode()+b'\0'+gz).hexdigest()=='9f193422b21ae558edb71482dd16c9e7d4518396','published archive blob')
with tarfile.open(fileobj=io.BytesIO(gz),mode='r:gz') as tf:
    fw=tf.extractfile('firmware.bin').read()
check(sha(fw)==fw_sha and len(fw)==2688,'exact firmware binary')
sys.path.insert(0,str(src/'front-end/dv'))
from sequences.optdigits import read_test,ram_image,bytes_i8
from env.scoreboard import golden
app=src/'software/apps/optdigits_mlp'
q=json.loads((app/'model.json').read_text())
raw,truth=read_test(app/'data/uci.zip')
check(len(truth)==1797,'same public test dataset')
weights=[bytes_i8(q[k]) for k in ('w1','w2')]
transposed=[bytes_i8(zip(*q[k])) for k in ('w1','w2')]
def scalar_alt(row):
    # Row-wise loop ordering distinct from the in-tree column dot model.
    features=list(row[:-1]); c1=[0]*32
    for x,w in zip(features,q['w1'],strict=True):
        for j,v in enumerate(w): c1[j]+=x*v
    scale=2**q['shift']
    h=[max(0,min(127,(v+b+scale//2)//scale)) for v,b in zip(c1,q['b1'],strict=True)]
    c2=[0]*10
    for x,w in zip(h,q['w2'],strict=True):
        for j,v in enumerate(w): c2[j]+=x*v
    y=max(range(10),key=lambda j:c2[j]+q['b2'][j])
    def i32(s):return b''.join(v.to_bytes(4,'little',signed=True) for v in s)
    return [bytes(features),i32(c1),bytes(h),i32(c2),i32([y])],y
refs={}
for i in range(32,1797):
    row=truth[i]; r=scalar_alt(row)
    check(r==golden(row[:64],q),'scalar models differ at '+str(i))
    refs[i]=r
def hexw(b):
    check(len(b)%4==0,'native word hex')
    return ''.join(f'{int.from_bytes(b[i:i+4],"little"):08x}\n' for i in range(0,len(b),4)).encode()
cases=[(1,i,1) for i in range(32,1797)]+[(32,i,min(32,1797-i)) for i in range(32,1797,32)]
for batch in (1,32):
    check([i for b,x,m in cases if b==batch for i in range(x,x+m)]==list(range(32,1797)),'full remainder once')
check(len(cases)==1821 and cases[-1]==(32,1792,5),'pair count and fixed final tail')
prov=dict(preregister=ps,prior_manifest=manifest_sha,prior_tool=hist['tool'],executables=exsha,datum={'first':32,'last_inclusive':1796,'total':1765},seed=73,firmware=fw_sha,plan=[list(c) for c in cases])
(out/'provenance.json').write_text(json.dumps(prov,indent=2)+'\n')
(out/'cases').mkdir()
def fixture(case):
    batch,i,m=case
    image=ram_image(fw,weights,transposed,q,raw,truth,i,m,0,False,preload_transposed=True)
    check(image[:len(fw)]==fw and len(image)==16384,'same firmware and image size')
    gold=b''.join(refs[j][0][t] for t in range(5) for j in range(i,i+m))
    return bytes(image),gold
if args.prepare_only:
    for cs in cases: fixture(cs)
    print('PREPARED fixed remainder, exact former executables and dual-oracle vectors for all 1821 pairs')
    sys.exit(0)
deadline=time.monotonic()+480
def pair(case):
    batch,i,m=case
    ww=out/'cases'/f'b{batch}-{i:04d}'
    ww.mkdir()
    image,gold=fixture(case)
    ih,gh=hexw(image),hexw(gold)
    (ww/'image.hex').write_bytes(ih);(ww/'gold.hex').write_bytes(gh)
    istr,gstr=sha(ih),sha(gh)
    ev={'batch':batch,'start':i,'rows':m,'image_sha':istr,'gold_sha':gstr,'image_binary_sha':sha(image),'gold_binary_sha':sha(gold)}
    for arm in ('d_serial','d_overlap'):
        time_left=deadline-time.monotonic()
        check(time_left>0,'preregistered total wall budget expired')
        exe=executables[arm]
        r=subprocess.run([exe,'+IMAGE=image.hex','+GOLD=gold.hex','+verilator+rand+reset+2','+verilator+seed+73'],
                         cwd=ww,capture_output=True,text=True,timeout=min(20,time_left))
        log=r.stdout+r.stderr
        (ww/f'{arm}.log').write_text(log)
        check(r.returncode==0,(case,arm,'original bench rejected tensors/readback/labels/trace'))
        phase={int(a):[int(b),int(c)] for a,b,c in re.findall(r'^COMPACT_OCR_STAGE marker=(\d+) tick=(\d+) cycles=(\d+)$',log,re.M)}
        z=re.findall(r'^COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)$',log,re.M)
        check(len(z)==1 and int(z[0][0])==m and set(phase)==set(range(2,7)) and int(z[0][1])==sum(s[1] for s in phase.values()),'exact marker window')
        jobs=[list(map(int,x)) for x in re.findall(r'^APP_JOB layer=(\d+) cycles=(\d+) a=(\d+) b=(\d+) c=(\d+)$',log,re.M)]
        fc=[list(map(int,x)) for x in re.findall(r'^COMPACT_FC layer=(\d+) starts=(\d+) dones=(\d+) dma=(\d+)$',log,re.M)]
        strips=(m+7)//8; expected=[[16*m,512*strips,32*m],[8*m,112*strips,10*m]]
        check([j[0] for j in jobs]==[1,2] and [j[2:] for j in jobs]==expected and all(j[1]>0 for j in jobs),'exact accepted P0 and 2 jobs')
        check(fc==[[j[0],1,1,sum(j[2:])] for j in jobs],'app marker DMA validation')
        check((ww/'image.hex').read_bytes()==ih and (ww/'gold.hex').read_bytes()==gh,'unchanged case fixture')
        ev[arm]=dict(cycles=int(z[0][1]),phases=[x[1] for _,x in sorted(phase.items())],marker_ticks=[x[0] for _,x in sorted(phase.items())],jobs=jobs)
    (ww/'pair.json').write_text(json.dumps(ev,sort_keys=True)+'\n')
    return ev
def stats(rows):
    fields=['d_serial','d_overlap']
    arm={a:dict(app=sum(x[a]['cycles'] for x in rows),
                phases=[sum(x[a]['phases'][p] for x in rows) for p in range(5)],
                kernel=[sum(x[a]['jobs'][p][1] for x in rows) for p in range(2)],
                p0=[[sum(x[a]['jobs'][layer][p] for x in rows) for p in range(2,5)] for layer in range(2)]) for a in fields}
    diff=[x['d_serial']['cycles']-x['d_overlap']['cycles'] for x in rows]
    frac=[100*d/x['d_serial']['cycles'] for d,x in zip(diff,rows,strict=True)]
    ids=lambda pred:[x['start'] for x,d in zip(rows,diff,strict=True) if pred(d)]
    novel=[[x['start'],*[x['d_overlap']['phases'][p]-x['d_serial']['phases'][p] for p in [0,2,4]]]
       for x in rows if any(x['d_overlap']['phases'][p]!=x['d_serial']['phases'][p] for p in [0,2,4])]
    return dict(batches=len(rows),images=sum(x['rows'] for x in rows),arms=arm,
         saved_cycles=sum(diff),ratio_of_sums_saved_percent=100*sum(diff)/arm['d_serial']['app'],
         median_saved_cycles=statistics.median(diff),worst_saved_cycles=min(diff),best_saved_cycles=max(diff),
         median_saved_percent=statistics.median(frac),worst_saved_percent=min(frac),best_saved_percent=max(frac),
         faster=len(ids(lambda d:d>0)),equal=len(ids(lambda d:d==0)),slower_start_ids=ids(lambda d:d<0),
         non_gemm_phase_changes=novel)
validated=[]; failure=None
try:
    with cf.ThreadPoolExecutor(max_workers=8) as exe, (out/'validated.jsonl').open('x') as cp:
        for offset in range(0,len(cases),16):
            check(deadline-time.monotonic()>0,'preregistered total wall budget expired')
            pending=[exe.submit(pair,c) for c in cases[offset:offset+16]]
            for f in pending:
                row=f.result()
                validated.append(row)
                cp.write(json.dumps(row,sort_keys=True)+'\n'); cp.flush()
            if (offset+16)%256==0 or offset+16>=len(cases):
                print('CHECKPOINT',len(validated),flush=True)
except (ValueError,subprocess.TimeoutExpired,OSError) as e:
    failure=repr(e)
summary={'completed_pairs':len(validated),'planned_pairs':len(cases),'failure':failure,'boot_count':2*len(validated)}
for batch in (1,32):
    v=[r for r in validated if r['batch']==batch]
    if v: summary[str(batch)]=stats(v)
tail=[r for r in validated if r['batch']==32 and r['rows']==5]
if tail: summary['tail']=stats(tail)
for n,p in executables.items():rd(p,exsha[n])
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary),flush=True)
if failure or len(validated)!=len(cases): sys.exit(1)

