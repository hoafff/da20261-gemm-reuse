#!/usr/bin/env python3
"""Read-only compare nine paired deterministic pin runs against accepted raw C, including replay fragments."""
import hashlib,itertools,json,re,sys
from pathlib import Path
P,D=map(Path,sys.argv[1:3])
KS=((8,8,64),(8,32,64),(1,10,32),(7,16,73),(16,25,65),(1,1,1),(7,16,74),(1,7,3),(7,1,3))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def traces(root,arm,key):
    p=root/arm/key
    if arm=='overlap' and (root/'reconnected'/key/'run.log').is_file():p=root/'reconnected'/key
    t=(p/'run.log').read_text()
    pin=re.findall(r'^PIN_BITS ([01]{65})$',t,re.M)
    assert len(pin)==1
    return dict(phase_sha256=sha(p/'phase.trace'),mem_sha256=sha(p/'memory.trace'),pin65=pin[0])
old={tuple(x['shape']):x['arms'] for line in (P.parent/'evidence.jsonl').read_text().splitlines() if '"shape"' in line for x in (json.loads(line),)}
new={tuple(x['shape']):x['arms'] for line in (D.parent/'integrated-evidence.jsonl').read_text().splitlines() if '"shape"' in line for x in (json.loads(line),)}
for sh in KS:
    key='-'.join(map(str,sh))
    assert all(sha(P/key/f)==sha(D/key/f) for f in ('demo0.mem','demo0.bin','demo0.frame'))
    for arm in ('reference','serial','overlap'):
        t=traces(P,arm,key);u=traces(D,arm,key)
        assert t==u,(sh,arm,t,u)
        for k in ('phase_sha256','mem_sha256'):
            assert t[k]==old[sh][arm][k]==new[sh][arm][k]
        assert old[sh][arm]==new[sh][arm]
    assert traces(D,'reference',key)==traces(D,'serial',key)
    d=new[sh]['overlap']
    print(json.dumps(dict(shape=sh,cycles=d['cycles'],signed_c=d['memory']['p0_c'],groups=d['group_counts']['groups'],
                          ret_dma=d['memory']['dma_retired'],a_first=d['group_counts'].get('a_first',0),
                          b_first=d['group_counts'].get('b_first',0),tie=d['group_counts'].get('tie',0),pair='A=B; C=D'),sort_keys=True))
# Group-boundary coverage from actual traces (all three natural paths).
follow=dict(reentry_after_retire=0,entry_from_reserve=0,entry_from_retain_shortcut=0,entry_after_a=0)
for sh in KS:
    key='-'.join(map(str,sh))
    seq=[list(map(int,ln.split()[:4])) for ln in (D/'overlap'/key/'phase.trace').read_text().splitlines()[1:-2]]
    for a,b in zip(seq,seq[1:]):
        if b[1]!=3 or a[1]==3:continue
        tag={7:'reentry_after_retire',12:'entry_from_reserve',1:'entry_from_retain_shortcut',2:'entry_after_a'}[a[1]]
        follow[tag]+=1
assert follow['entry_from_retain_shortcut']>0 and follow['reentry_after_retire']>0
print(json.dumps(follow,sort_keys=True))
