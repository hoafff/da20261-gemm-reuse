from pathlib import Path as P
import hashlib,json,os
assert __debug__
r=(P(os.environ['STRIP_CUT'])/'results.json').read_bytes()
assert hashlib.sha256(r).hexdigest()=='92a093f9e50e70240f030af84860e5133fd5e50dbaa01fbeb5d48a9dabda218d'
q=json.loads(r)
for a in ('M16-CPU','M16-D1'):
    p=P('old')/a
    assert not p.with_suffix('.stderr').read_bytes()
    lines=p.with_suffix('.log').read_text().splitlines()
    assert any(l.startswith('END_R8 ') for l in lines)
    d=('\n'.join(sorted(l for l in lines if not l.startswith('- ')))+'\n').encode()
    assert hashlib.sha256(d).hexdigest()==q[a]['observations_sha256'],a
print('PASS old M16 CPU/D1 normalized observations')
