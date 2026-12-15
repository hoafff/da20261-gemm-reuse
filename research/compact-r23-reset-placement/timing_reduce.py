#!/usr/bin/env python3
"""Parse matched placement-RC diagnostics, retaining clock vs async path groups."""
import json,sys,re,hashlib
from pathlib import Path
R=Path(sys.argv[1])
T=R/'trial-v2'
N=('r32','r23-shared')
C=json.loads((T/'connectivity.json').read_text())
def need(ok,what):
    if not ok:raise ValueError(what)
def read_case(path,arm,label,trees,pins):
    t=path.read_text()
    need(t.count('TIMING_SCREEN_COMPLETE')==1 and '[ERROR ' not in t and not re.search(r'^Error:',t,re.M),'not complete '+str(path))
    need(t.count('SRAM_ARCS ')==3 and ' 12.00 ' in t,'clock/macro arc coverage')
    branch_beg=t.index('TREE_NET ')
    glob_beg=t.index('GLOBAL_RULE_CHECKS')
    a,b,c=t[:branch_beg],t[branch_beg:glob_beg],t[glob_beg:]
    tree_n=int(re.fullmatch(r'TREE_NETS_CHECKED (\d+)',b.strip().splitlines()[-1])[1])
    names=re.findall(r'^TREE_NET (.*)$',b,re.M)
    need(set(names)==set(trees) and len(names)==tree_n,'checked exactly audited reset tree ' +label)
    paths={}
    for name,block in zip(*[iter(re.split(r'(?m)^PATH (\S+)\n',a)[1:])]*2,strict=True):
        seq=[]
        for p in re.split(r'(?m)^Startpoint: ',block)[1:]:
            start=p.splitlines()[0]
            en=re.findall(r'^Endpoint: (.*)$',p,re.M)
            group=re.findall(r'^Path Group: (.*)$',p,re.M)
            slack=re.findall(r'^\s*([+-]?\d+\.\d+)\s+slack \((?:MET|VIOLATED)\)',p,re.M)
            need(len(en)==len(group)==len(slack)==1,'bad report path')
            seq.append(dict(start=start,end=en[0],group=group[0],slack_ns=float(slack[0])))
        need(seq,'required group empty '+name)
        paths[name]=seq
    need(len(paths)==13 and paths['setup'][0]['group']==paths['hold'][0]['group']=='clk' and
       paths['removal'][0]['group']==paths['recovery'][0]['group']=='asynchronous','clock vs async')
    # Unrestricted report_checks -group_count 1 is just a raw sample, not global WNS.
    for k in ('global_max','global_min'): paths.pop(k)
    c1=re.findall(r'^tns\s+([+-]?\d+\.\d+)$',a,re.M)
    need(len(c1)==1,'exact TNS')
    def electrical(section):
        current=None
        out={'max slew':{},'max capacitance':{}}
        for line in section.splitlines():
            if line in ('max slew','max capacitance'):
                current=line
                if current not in out:out[current]={}
            m=re.fullmatch(r'(\S+)\s+([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s+\(VIOLATED\)',line)
            if m:
                need(current,'electrical table not scoped')
                pin,lim,actual,slack=m.groups()
                need(float(slack)<0,'violation polarity')
                old=out[current].get(pin)
                vv=dict(pin=pin,limit=float(lim),actual=float(actual),slack=float(slack))
                if old is None or vv['slack']<old['slack']:out[current][pin]=vv
        need(set(out)=={'max slew','max capacitance'},'electrical rule tables')
        return out
    tb,gb=electrical(b),electrical(c)
    for k in tb:
        need(set(tb[k])==set(gb[k]).intersection(pins),'tree violations and global intersection differ: '+k)
    def summaries(out):
        return {k:{'violation_pins_unique':len(x),'worst':min(x.values(),key=lambda v:v['slack']) if x else None} for k,x in out.items()}
    return dict(paths=paths,tns_opensta_max_unfiltered_ns=float(c1[0]),tree_nets=tree_n,
                reset_electrical=summaries(tb),design_electrical=summaries(gb),
                annotated_warnings=re.findall(r'^Found (.*) unannotated drivers.$',a,re.M),
                uncovered=re.findall(r'^Warning: There (?:is|are) (.*)$',a,re.M),
                sha256=hashlib.sha256(t.encode()).hexdigest())
result={}
for arm in N:
    t=T/arm
    def scope(stage,tree):
        s=set(tree)
        return {f'{name}/{leaf}' for name,master,leaf,o,w,net in (
            l.split('\t') for l in (t/f'{stage}-pins.tsv').read_text().splitlines()) if net in s}
    base_tree=['rst_n']; trial_tree=(t/'verified-tree.txt').read_text().splitlines()
    base=read_case(R/f'base-{arm}-rc.log',arm,'baseline',base_tree,scope('base',base_tree))
    treated=read_case(t/'rc.log',arm,'treated',trial_tree,scope('trial',trial_tree))
    sl=lambda obs,k:min(v['slack_ns'] for v in obs['paths'][k])
    keys=('setup','hold','recovery','removal','accQ_accD','regQ_opD','opQ_regD','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
    result[arm]=dict(contraction=C[arm],untreated=base,treated=treated,
                     slack_delta_ns={k:sl(treated,k)-sl(base,k) for k in keys})
print(json.dumps(result,sort_keys=True,indent=2))

