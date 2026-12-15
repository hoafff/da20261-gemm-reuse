#!/usr/bin/env python3
"""Independent atomic-event oracle for pinned phase archive and synthetic replay controls."""
from pathlib import Path
from hashlib import sha256
import json,sys
p=Path(sys.argv[1])
for n,hs in {'evidence.jsonl':'db6b29b7d1b429b210a0b4435dda6e1e1d6658766b0180640c8b40c664e88fa8','groups.jsonl':'1bc89927ee219e6df422b2a9fdfb8ca85d2b489c198bf3a73e73471df5319687'}.items():
    assert sha256((p/n).read_bytes()).hexdigest()==hs
def atomic(a_addresses, sends, pops, a_init, stop=None, a_writes=()):
    if not (len(sends)==len(pops) and a_addresses==sorted(set(a_addresses)) and a_addresses):raise ValueError('bad input')
    reqs={a_init+1+j:q for j,q in enumerate(a_addresses)}
    times=sorted(set([*sends,*pops,*reqs,a_init+len(a_addresses)+1]+([stop] if stop is not None else [])))
    credit=0
    for t in times:
        if t==stop:return None
        if t in reqs and t in a_writes:raise ValueError('one port')
        if t in pops:
            if credit<1:raise ValueError('FIFO pre-edge empty')
            credit-=1
        if t in sends:
            credit+=1
            if credit>2:raise ValueError('FIFO overfill')
    if credit:raise ValueError('incomplete drain')
    afinal=a_init+len(a_addresses)+1
    bfinal=pops[-1]
    return max(afinal,bfinal)+1, afinal, bfinal
assert atomic([2],[0],[1],0)==(3,2,1)
assert atomic([2],[1],[2],0)==(3,2,2)
assert atomic([2],[10],[11],0)==(12,2,11)
assert atomic([2],[0],[1],0,stop=2) is None
for args,msg in ((dict(sends=[0],pops=[0]),'FIFO pre-edge empty'),
                 (dict(sends=[0],pops=[1],a_writes=[1]),'one port')):
    try: atomic([2], a_init=0, **args)
    except ValueError as e: assert str(e)==msg
    else: raise SystemExit('false positive')
g=0;a=0;bb=0;tie=0
for row in map(json.loads,(p/'groups.jsonl').read_text().splitlines()):
    for x in row['groups']:
        s=x['start']; L=x['states']['LOAD_B']; addresses=[r[1] for r in x['a_req']]
        sends=[v-s for v in x['b_accept']]; pops=[v-s for v in x['b_write']]
        assert atomic(addresses,sends,pops,L)[0]==x['issue'][0]-s
        _,u,v=atomic(addresses,sends,pops,0)
        g+=1;a+=u<v;bb+=v<u;tie+=u==v
assert (g,a,bb,tie)==(271,239,32,0)
print('independent event model: 4+/2−; 271 pinned groups A-first 239/B-first 32/tie 0')

