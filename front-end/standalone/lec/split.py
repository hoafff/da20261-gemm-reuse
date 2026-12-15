"""Exhaustive disjoint grouping of matched cut outputs. No changes to inputs
or any combinational driving logic. Missing/incomplete parts do not count."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import os
import subprocess
import sys
import json
import hashlib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ff_group(q):
    if not q.startswith('u_soc.'):
        return 'wrapper'
    for cls in ['core.accum','core.sums','core.dot_lanes','cpu.u_stage_id_ex.u_multiplier',
                'cpu.u_stage_id_ex.u_register_file','cpu.u_csr','cpu.u_stage_if',
                'cpu.u_pipe_reg_ex_mem','control.counters','core','cpu','control',
                'fabric','reader','writer','issuer']:
        if q.startswith('u_soc.'+cls+'.') or q.startswith('u_soc.'+cls+'['):
            return cls
    return 'rest'


def group(name):
    if name.startswith('rel_'): return 'relation'
    if name.startswith('pin_'): return 'pins'
    m=re.fullmatch('ff([0-9]+)([RCD])_0',name)
    if not m: return 'sram'
    if m[2]!='D': return 'clock_reset'
    return ff_group(states[int(m[1])])


def subnet(net,g):
    head,_,tail=net.partition('.outputs ')
    _,_,tail=tail.partition('.names ')
    return head+''.join('.outputs '+k+'\n' for k in groups[g])+'.names '+tail


def run_one(g):
    work=Path('cuts')/g
    work.mkdir(exist_ok=True,parents=True)
    digest_info={}
    for kind,net in [('gold',a),('gate',b)]:
        s=subnet(net,g)
        (work/(kind+'.blif')).write_text(s)
        digest_info[kind]=digest(s.encode())
    with open(work/'proof.log','w') as f:
        try:
            p=subprocess.run(['stdbuf','-oL','yosys-abc','-c','cec -v -T 180 gold.blif gate.blif'],
                             cwd=work,text=True,stdout=f,stderr=subprocess.STDOUT,timeout=210)
            rc=p.returncode
        except subprocess.TimeoutExpired:
            rc=124
    log=(work/'proof.log').read_text()
    ok=(not rc and len(re.findall(r'^Networks are equivalent(?: after structural hashing)?\.',log,re.M))==1
        and not re.search(r'Error:|NOT EQUIVALENT|time ?out|undecided',log,re.I))
    data=dict(group=g,outputs=len(groups[g]),exit_code=rc,proved=ok,sha256=digest_info)
    (work/'status.json').write_text(json.dumps(data,indent=2)+'\n')
    print(g,len(groups[g]),rc,ok,log[-135:].strip(),flush=True)
    return ok


if __name__=='__main__':
    bridge=sys.argv[1:]==['--bridge']
    if bridge: sys.argv.pop()
    expected=19211 if bridge else 18806
    a,b=[Path(f+'.blif').read_text() for f in ['gold','gate']]
    states=[row.split()[1] for row in Path('state-pairs.txt').read_text().splitlines()]
    outputs=re.findall(r'^\.outputs (.*)$',a,re.M)
    if len(set(outputs))!=expected or len(outputs)!=expected or outputs!=re.findall(r'^\.outputs (.*)$',b,re.M):
        raise ValueError('unmatched or missing output')
    groups=defaultdict(list)
    for n in outputs: groups[group(n)].append(n)
    print('GROUPS',[(k,len(v)) for k,v in groups.items()])
    selected=sys.argv[1:] or sorted(groups,key=lambda x:['clock_reset','pins','wrapper','sram','fabric'].index(x) if x in ['clock_reset','pins','wrapper','sram','fabric'] else 5)
    if set(selected)!=set(groups) or len(selected)!=len(groups) or len(groups)!=(22 if bridge else 21):
        raise ValueError('run all output groups exactly once')
    with ThreadPoolExecutor(max_workers=int(os.environ.get('PARALLEL','4'))) as pool:
        results=list(pool.map(run_one,selected))
    if not all(results): raise SystemExit(1)
    if set(selected)==set(groups): print('ALL_GROUPS_MATCHED')
