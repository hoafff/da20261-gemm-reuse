#!/usr/bin/env python3
"""Check legal rows/sites, halo and no same-row overlap after one-net repair."""
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
import sys,json
BASE=Path(sys.argv[1]);TR=Path(sys.argv[2])
def need(v,why):
    if not v:raise ValueError(why)
def overlap(x,y):return x[0]<y[2] and x[2]>y[0] and x[1]<y[3] and x[3]>y[1]
out={}
for arm in ('W32on','W23off','W23on'):
    b=BASE/arm;p=TR/arm
    rows=defaultdict(list)
    boxes={}
    halos=[]
    for ln in (b/'macros.tsv').read_text().splitlines():
        n,m,o,x,y,x1,y1,s=ln.split('\t')
        xy=tuple(map(int,(x,y,x1,y1)))
        boxes[n]=(m,s,o,xy)
        halos.append((xy[0]-10000,xy[1]-10000,xy[2]+10000,xy[3]+10000))
    for row in (b/'rows.tsv').read_text().splitlines():
        tag,x,y,x1,y1,o=row.split('\t')
        x,y,x1,y1=map(int,(x,y,x1,y1))
        need(y1-y==4140 and (x1-x)%460==0,'fixed site rows')
        rows[y].append((x,x1,o))
    seen=set();occ=defaultdict(list)
    for l in (p/'trial-places.tsv').read_text().splitlines():
        n,m,s,o,*z=l.split('\t')
        need(n not in seen,'unique instance')
        seen.add(n)
        x,y,x1,y1=map(int,z)
        if n in boxes:
            need((m,s,o,(x,y,x1,y1))==boxes[n],'hard macro pose')
            continue
        need(s=='PLACED' and y1-y==4140 and (x1-x)%460==0 and x1>x,'placed full site cell')
        hit=[r for r in rows[y] if x>=r[0] and x1<=r[1] and (x-r[0])%460==0]
        need(len(hit)==1 and o in {'R0':{'R0','MY'},'MX':{'MX','R180'}}[hit[0][2]],'cell row and rail')
        need(not any(overlap((x,y,x1,y1),r) for r in halos),'macro halo encroachment')
        occ[y].append((x,x1))
    for a in occ.values():
        s=sorted(a)
        need(all(x[1]<=y[0] for x,y in zip(s,s[1:])),'legal row overlap')
    std=sum(len(x) for x in occ.values())
    need(len(seen)==std+9 and set(boxes)<=seen,'all fixed macros and legal cells')
    out[arm]=dict(legalized_standard_cells_incl_ties_and_buffers=std,locked_macros=9,
                  audited_cell_positions_sha256=sha256((p/'trial-places.tsv').read_bytes()).hexdigest())
print(json.dumps(out,sort_keys=True,indent=2))

