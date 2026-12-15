#!/usr/bin/env python3
"""Recompute the sealed summary and optionally compare a fresh replay."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
ARMS=('reference','d_serial','d_overlap')
CASES=[(i,1) for i in range(32)]+[(0,32)]
def require(ok,text):
    if not ok: raise ValueError(text)
def digest(v): return len(v)==64 and all(c in '0123456789abcdef' for c in v)
def reduce(rr):
    s={}
    for name,rows in zip(ARMS,rr,strict=True):
        require([(r['i'],r['m']) for r in rows]==CASES,'prespecified input schedule')
        for r in rows:
            m=r['m']; strips=(m+7)//8
            require(digest(r['image_sha']) and digest(r['gold_sha']),'fixture pins')
            require(set(r['stages'])==set('23456') and sum(r['stages'].values())==r['marker1to6'],'marker accounting')
            expected=[[16*m,512*strips,32*m],[8*m,112*strips,10*m]]
            require(len(r['jobs'])==2 and [k[0] for k in r['jobs']]==[1,2] and all(k[1]>0 for k in r['jobs']),
                    'valid job count')
            require([k[2:] for k in r['jobs']]==expected,'actual P0 by A/B/C')
            require(r['fc']==[[k,1,1,sum(v)] for k,v in enumerate(expected,start=1)],'layer/START/DONE/P0 agreement')
    for a,b,c in zip(*rr,strict=True):
        for field in ['image_sha','gold_sha','fc']:
            require(a[field]==b[field]==c[field],field)
        require(all(a['stages'][p]==b['stages'][p]==c['stages'][p] for p in '246'),'non-GEMM phases')
    for m in (1,32):
        s[str(m)]={}
        for lab,rows in zip(ARMS,rr,strict=True):
            subset=[r for r in rows if r['m']==m]
            s[str(m)][lab]=dict(app=sum(r['marker1to6'] for r in subset),
                phase=[sum(r['stages'][str(p)] for r in subset) for p in range(2,7)],
                cycles_fc=[sum(r['jobs'][p][1] for r in subset) for p in range(2)],
                p0_a_b_c=[[sum(r['jobs'][p][q] for r in subset) for q in range(2,5)] for p in range(2)],
                boots=len(subset),labels_checked=len(subset)*m)
        pairs=[b['marker1to6']-c['marker1to6'] for b,c in zip(rr[1],rr[2],strict=True) if b['m']==m]
        s[str(m)]['counts_savings']=dict(faster=sum(x>0 for x in pairs),equal=sum(x==0 for x in pairs),slower=sum(x<0 for x in pairs))
    s['equal_reference_d_serial']=rr[0]==rr[1]
    return s
stored=[(HERE/f'{name}.json').read_bytes() for name in ARMS]
numbers=reduce([json.loads(b) for b in stored])
require(numbers==json.loads((HERE/'summary.json').read_bytes()),'aggregate fixture')
if len(sys.argv)==2:
    p=Path(sys.argv[1])
    for name,b in zip(ARMS,stored,strict=True):
        require((p/name/'result.json').read_bytes()==b,f'fresh replay differs: {name}')
    require((p/'summary.json').read_bytes()==(HERE/'summary.json').read_bytes(),'fresh summary')
elif len(sys.argv)>2:
    raise SystemExit('usage: verify.py [replay-output]')
print('PASS 99 app boots; exact workload identities, per-layer DMA, phases and 33 paired comparisons')

