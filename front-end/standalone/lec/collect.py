"""Collect disjoint endpoint counts; incomplete jobs are not successes.
Use in a fresh working directory after a mapping CEC or a bridge experiment."""
from pathlib import Path
import hashlib
import json
import re
import sys


def require(cond,name):
    if not cond:
        raise ValueError(name)


def parse(path):
    data=path.read_bytes()
    prefix,outs=data.split(b'.outputs ',1)
    ports,body=outs.split(b'.names ',1)
    keys=ports.strip().decode().split('\n.outputs ')
    require(len(set(keys))==len(keys),path)
    return prefix,keys,body,hashlib.sha256(data).hexdigest()


def verify(w,bridge):
    roots={a:parse(w/(a+'.blif')) for a in ('gold','gate')}
    require(roots['gold'][0]==roots['gate'][0] and roots['gold'][1]==roots['gate'][1],'master I/O')
    master=roots['gold'][1]
    require(len(master)==(19211 if bridge else 18806),'master endpoint count')
    seen=set()
    allrows=[]
    for g in sorted((w/'cuts').iterdir()):
        if not g.is_dir(): continue
        f=g/'status.json'
        if not f.exists():continue
        row=json.loads(f.read_text())
        require(g.name==row['group'],'name')
        keys=[]
        for arm in ('gold','gate'):
            prefix,outs,body,digest=parse(g/(arm+'.blif'))
            require(prefix==roots[arm][0] and body==roots[arm][2],g.name+' changed PI or logic')
            require(digest==row['sha256'][arm],g.name+' hash')
            if keys: require(keys==outs,g.name+' output mismatch')
            keys=outs
        require(len(keys)==row['outputs'] and seen.isdisjoint(keys),g.name+' repeated endpoints')
        seen.update(keys)
        log=(g/'proof.log').read_text()
        yes=(len(re.findall(r'^Networks are equivalent(?: after structural hashing)?\. +Time = +[0-9.]+ sec',log,re.M))==1
             and row['exit_code']==0 and not re.search(r'NOT EQUIVALENT|fail|timeout|aborted|undecided|error',log,re.I))
        require(yes==row['proved'],'inconsistent solver evidence')
        row['log_sha256']=hashlib.sha256(log.encode()).hexdigest()
        row['solver']=log.strip() if len(log)<1024 else log[-240:]
        allrows.append(row)
    require(set(master)>=seen,'output outside master')
    result=dict(bridge=bridge,expected_outputs=len(master),covered_outputs=len(seen),
                proved_outputs=sum(r['outputs'] for r in allrows if r['proved']),
                groups=len(allrows),proved_groups=sum(r['proved'] for r in allrows),
                master_sha256={a:r[-1] for a,r in roots.items()},rows=allrows)
    print(json.dumps(result,indent=2))
    if result['proved_outputs']!=len(master) or result['proved_groups']!=(22 if bridge else 21):
        raise SystemExit(1)


if __name__=='__main__':
    verify(Path(sys.argv[1]),sys.argv[2:]==['--bridge'])
