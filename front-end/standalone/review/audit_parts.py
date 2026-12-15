#!/usr/bin/env python3
"""Independently validate endpoint partitions and replay ABC cut counterexamples."""
from pathlib import Path
import json,re,sys,hashlib
from audit_blif import read,need,sha

def sections(p):
    a,b=p.split(b'.outputs ',1)
    mid,z=b.split(b'.names ',1)
    outputs=mid.strip().split(b'\n.outputs ')
    need(len(set(outputs))==len(outputs),'duplicate output')
    return (a,z),[v.decode() for v in outputs]

def partitions(m):
    base={}
    for arm,h in [('gold','164e4615750fefeee4c7726737ddfeaf559851dfceb931d145406d6eeb9057ae'),
                  ('gate','5b94e5cfcdfc6c8aa51715068491249ad16b439fc550eefcfb935f3d3173fcb6')]:
        f=m/(arm+'.blif')
        need(sha(f)==h,'not audited '+arm)
        base[arm],t=sections(f.read_bytes())
        if arm=='gold': master=t
        else:need(t==master and len(master)==18806,'master pairs')
    seen=set(); count=0
    for g in sorted((m/'cuts').iterdir()):
        if not g.is_dir(): continue
        status=json.loads((g/'status.json').read_text())
        for arm in ('gold','gate'):
            f=g/(arm+'.blif')
            need(sha(f)==status['sha256'][arm],'bad subgroup SHA')
            blocks,t=sections(f.read_bytes())
            need(blocks==base[arm],'PI set or logic changed')
            if arm=='gold':targets=t
            else:need(targets==t,'endpoint order')
        need(len(t)==status['outputs'] and not seen.intersection(t),'duplicate endpoints')
        seen.update(t); count+=1
        need(status['group']==g.name and status['exit_code']==0 and status['proved'] is True,'status')
        log=(g/'proof.log').read_text()
        need(len(re.findall(r'^Networks are equivalent(?: after structural hashing)?\. +Time = +[0-9.]+ sec',log,re.M))==1 and
             not re.search(r'NOT EQUIVALENT|fail|timeout|aborted|undecided|error',log,re.I),'ABC outcome '+g.name)
        print('CEC',g.name,len(t),'PASS',sha(g/'proof.log'))
    need(count==21 and set(master)==seen,'incomplete disjoint cover')
    print('21/21 disjoint output groups; all 18,806 endpoints, same PI order and unchanged logic in all 42 BLIF files.')

def evaluate(path,values,mask):
    pins,logic=read(path)
    need(set(values)==pins['inputs'],'missing stimulus')
    v=values.copy()
    def calc(n):
        if n in v:return v[n]
        src,data=logic[n]
        if not src:
            need(data in ([],['1']),'constant')
            v[n]=mask if data else 0
            return v[n]
        args=[calc(p) for p in src]
        y=0
        for row in data:
            term=mask
            cube,one=row.split()
            need(one=='1' and len(cube)==len(args),'cube')
            for i,b in enumerate(cube):
                if b=='1':term&=args[i]
                elif b=='0':term&=~args[i]
                else:need(b=='-','unsupported cube')
            y|=term
        v[n]=y
        return y
    return {n:calc(n) for n in pins['outputs']}

def negatives(m):
    gate=(m/'gate.blif').read_bytes()
    targets=['pin_boot_run_0','pin_result_data_0','u_soc.fabric.u_sysram.banks[0].ram_csb0_0','ff0C_0','ff0D_0','ff0R_0']
    values={}; observed=[]
    for i,t in enumerate(targets):
        path=m/f'changed{i}.blif'
        pat=b' '+t.encode()+b'\n1 1\n'
        need(gate.count(pat)==1 and gate.replace(pat,pat.replace(b'\n1 ',b'\n0 '))==path.read_bytes(),'unexpected perturbation '+t)
        log=(m/f'neg{i}.log').read_text()
        need('Networks are NOT EQUIVALENT' in log and
             re.findall(r'^Verification failed for at least 1 outputs: +(\S+)',log,re.M)==[t],'wrong location '+t)
        row=re.findall(r'^Output (.*?): Value in Network1 = ([01])\. Value in Network2 = ([01])\.',log,re.M)
        need(len(row)==1 and row[0][0]==t and row[0][1]!=row[0][2],'wrong values')
        observed.append(int(row[0][1]))
        items=re.findall(r"(\S+) = 1'h([01])",log.split('INPUT: ',1)[1].split('\n')[0])
        stimulus={n:int(v) for n,v in items[:8285]}
        need(len(stimulus)==8285,'incomplete counterexample')
        for n,v in stimulus.items():values[n]=values.get(n,0)|(v<<i)
    sys.setrecursionlimit(10000)
    gold=evaluate(m/'gold.blif',values,63)
    base=evaluate(m/'gate.blif',values,63)
    need(len(gold)==18806 and gold==base,'unmodified outputs disagree on replay')
    for i,t in enumerate(targets):
        need(((base[t]>>i)&1)==observed[i],'wrong CEX value '+t)
        print('Replayed only inversion of',t,observed[i],'vs',1-observed[i],'PASS')
    print('6/6 negative witnesses re-evaluated over 8,285 ABC input signals and all 18,806 outputs; no RTL fault-coverage claim.')

if __name__=='__main__':
    m=Path(sys.argv[1])
    partitions(m)
    negatives(m)
