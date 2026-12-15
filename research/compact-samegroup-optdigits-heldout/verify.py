#!/usr/bin/env python3
"""Independently recalculate the bounded remainder ledger from sealed per-case data."""
import gzip, hashlib, json, statistics, sys
from pathlib import Path

H=Path(__file__).resolve().parent
F=('d_serial','d_overlap')
def need(ok,msg):
    if not ok: raise ValueError(msg)
def one(b): return json.loads(b)
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(s):return len(s)==64 and all(c in '0123456789abcdef' for c in s)
rows=[one(x) for x in gzip.decompress((H/'validated.jsonl.gz').read_bytes()).splitlines()]
pro=one((H/'provenance.json').read_bytes())
need(pro['preregister']==sha((H/'preregister.md').read_bytes())=='107d794142ac80604cf9cc1c48b4d94ecec56a06c445b58d7499f5fcbbcbfb76','pre-registered')
need(pro['prior_manifest']=='69bbef5035ac404a68c153bcfae6d11e115ba9e73879e729c5efa376832a54ee','smoke provenance')
need(pro['firmware']=='a04bd9b3c91f5dae249651929cfa3c748d2d14137e7d7443eab4b265900a71d7','original firmware')
need(pro['executables']==dict(reference='095c0584f33cae0c18c241867b6b680b5102b3e9569f2118064cdda89cd5433a',
    d_serial='095c0584f33cae0c18c241867b6b680b5102b3e9569f2118064cdda89cd5433a',
    d_overlap='7671b7ebd9961c35de34ed332ddceacc260c585eda68e5f8789aa1582e5cde90'),'exact reused executables')
expected=[[1,i,1] for i in range(32,1797)]+[[32,i,min(32,1797-i)] for i in range(32,1797,32)]
need(len(rows)==1821 and [[r['batch'],r['start'],r['rows']] for r in rows]==expected==pro['plan'],'fixed schedule excluding smoke')
for batch in (1,32):
    ids=[i for r in rows if r['batch']==batch for i in range(r['start'],r['start']+r['rows'])]
    need(ids==list(range(32,1797)) and not set(ids)&set(range(32)),'complete and disjoint holdout')
for r in rows:
    need(all(digest(r[h]) for h in ['image_sha','gold_sha','image_binary_sha','gold_binary_sha']),'SHA form')
    m=r['rows']; p=(m+7)//8
    dma=[[16*m,512*p,32*m],[8*m,112*p,10*m]]
    for a in F:
        v=r[a]
        need(len(v['phases'])==len(v['marker_ticks'])==5 and sum(v['phases'])==v['cycles'],'marker accounting')
        need([y-x for x,y in zip(v['marker_ticks'],v['marker_ticks'][1:])]==v['phases'][1:],'consecutive marker phases')
        need([x[0] for x in v['jobs']]==[1,2] and [x[2:] for x in v['jobs']]==dma,'accepted P0')
    need(all(r[F[0]]['phases'][p]==r[F[1]]['phases'][p] for p in [0,2,4]),'non-GEMM phases')

def stats(sub):
    arm_agg={}
    for arm in F:
        rr=[r[arm] for r in sub]
        p=[sum(v) for v in zip(*(r['phases'] for r in rr),strict=True)]
        k=[];p0=[]
        for stream in zip(*(r['jobs'] for r in rr),strict=True):
            cols=list(zip(*stream,strict=True))
            k.append(sum(cols[1]));p0.append([sum(c) for c in cols[2:5]])
        arm_agg[arm]=dict(app=sum(r['cycles'] for r in rr),phases=p,kernel=k,p0=p0)
    deltas=[r[F[0]]['cycles']-r[F[1]]['cycles'] for r in sub]
    reduct=[100*d/r[F[0]]['cycles'] for r,d in zip(sub,deltas,strict=True)]
    return dict(batches=len(sub),images=sum(r['rows'] for r in sub),arms=arm_agg,
       saved_cycles=sum(deltas),ratio_of_sums_saved_percent=100*sum(deltas)/arm_agg[F[0]]['app'],
       median_saved_cycles=statistics.median(deltas),worst_saved_cycles=min(deltas),best_saved_cycles=max(deltas),
       median_saved_percent=statistics.median(reduct),worst_saved_percent=min(reduct),best_saved_percent=max(reduct),
       faster=sum(d>0 for d in deltas),equal=deltas.count(0),
       slower_start_ids=[r['start'] for r,d in zip(sub,deltas,strict=True) if d<0],non_gemm_phase_changes=[])
s=one((H/'summary.json').read_bytes())
computed=dict(completed_pairs=1821,planned_pairs=1821,failure=None,boot_count=3642)
for b in [1,32]:computed[str(b)]=stats([r for r in rows if r['batch']==b])
computed['tail']=stats([r for r in rows if r['batch']==32 and r['rows']==5])
need(computed==s,'summary numeric reconciliation')
if len(sys.argv)==2:
    p=Path(sys.argv[1])
    need(json.loads((p/'provenance.json').read_bytes())==pro,'fresh run provenance')
    need([one(x) for x in (p/'validated.jsonl').read_bytes().splitlines()]==rows,'fresh run per-case records')
    need(one((p/'summary.json').read_bytes())==s,'fresh run summary')
elif len(sys.argv)>2: raise SystemExit('usage: verify.py [replay-output]')
print('PASS fixed IDs 32–1796, 1,821 pairs/3,642 boots, pinned provenance metadata and numeric consistency')

