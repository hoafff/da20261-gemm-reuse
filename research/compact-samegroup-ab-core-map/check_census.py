#!/usr/bin/env python3
"""Conservative observable endpoint correspondence via unique public mapped-Q aliases."""
from pathlib import Path
import sys,json,re,collections,hashlib
R=Path(sys.argv[1])
ARMS=('reference','serial','overlap')
def need(x,m):
    if not x:raise ValueError(m)
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def arm(a):
    p=R/a
    t=(p/'census.log').read_text()
    need(t.count('CENSUS_COMPLETE')==1 and 'Error:' not in t,'incomplete census '+a)
    rows=re.findall(r'^CENSUS (\S+) ([+-]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)$',t,re.M)
    need(len(rows)==int(re.search(r'^CENSUS_ENTRIES (\d+)$',t,re.M)[1]),'counted rows')
    slack={x:float(v) for x,v in rows}
    need(len(slack)==len(rows) and 3000<len(slack)<4800,'one bounded entry per endpoint')
    scr=(p/'sta.log').read_text()
    matched=re.search(r'(?ms)^PATH setup\n(.*?)^PATH hold$',scr)[1]
    worst=float(re.search(r'(?m)^\s*([+-]?\d+\.\d+)\s+slack \(',matched)[1])
    need(abs(min(slack.values())-worst)<1e-5,'unit/sign/reproduction of worst clk setup')
    g=json.loads((p/'mapped.json').read_text())['modules']['r4_core']
    rev=collections.defaultdict(set)
    def literal(name,v,i):
        # Yosys JSON lists bits LSB-first even for ascending source ranges.
        x=v.get('offset',0)+(len(v['bits'])-1-i if v.get('upto',0) else i)
        return name if len(v['bits'])==1 else f'{name}[{x}]'
    for name,v in g['netnames'].items():
        if v.get('hide_name',0) or name.startswith('$') or re.fullmatch(r'(?:_\d+_|inst_\d+)',name):
            continue
        for i,b in enumerate(v['bits']):
            if isinstance(b,int):
                rev[b].add(literal(name,v,i))
    identity={}
    owner=collections.defaultdict(set)
    for c,v in g['cells'].items():
        if 'DFF' not in v['type']:continue
        qq=v['connections'].get('Q',[])
        if len(qq)!=1:continue
        dp=c+'/D'
        for x in rev.get(qq[0],set()):
            tag='Q:'+x
            owner[tag].add(dp)
            identity.setdefault(dp,set()).add(tag)
    for name,v in g['ports'].items():
        if v['direction']!='output':continue
        for i,_ in enumerate(v['bits']):
            leaf=literal(name,v,i)
            tag='PORT:'+leaf
            owner[tag].add(leaf)
            identity.setdefault(leaf,set()).add(tag)
    for inst,v in g['cells'].items():
        if v['type']!='sram22_128x32m4w8':continue
        for port,bits in v['connections'].items():
            if v['port_directions'][port]!='input' or port=='clk':continue
            for i,b in enumerate(bits):
                leaf=inst+'/'+port+(f'[{i}]' if len(bits)>1 else '')
                tag='SRAM:'+leaf
                owner[tag].add(leaf)
                identity.setdefault(leaf,set()).add(tag)
    bad=[k for k in slack if k not in identity]
    return dict(owner=owner,identity=identity,slack=slack,artifact_hashes={
       'census_log':h(p/'census.log'),'mapped_graph':h(p/'mapped.json')},timed_unlabeled=bad)

def compare(u,v):
    common=set(u['owner'])&set(v['owner'])
    tgt=collections.defaultdict(dict);rev=collections.defaultdict(set)
    for tag in sorted(common):
        a=u['owner'][tag];b=v['owner'][tag]
        if len(a)==len(b)==1:
            a=next(iter(a));b=next(iter(b))
            tgt[a].setdefault(b,[]).append(tag)
            rev[b].add(a)
    matched={}
    for a,bs in tgt.items():
        if len(bs)==1:
            b,names=next(iter(bs.items()))
            if len(rev[b])==1:matched[a]=(b,names)
    p=[];lost=[];gained=[];absent=[];kinds=collections.Counter()
    for a,(b,tags) in sorted(matched.items()):
        x=u['slack'].get(a);y=v['slack'].get(b)
        k=tags[0].split(':',1)[0]
        rec=dict(base=a,trial=b,aliases=tags,base_ns=x,trial_ns=y)
        if x is None:
            (absent if y is None else gained).append(rec)
        elif y is None:lost.append(rec)
        else:
            kinds[k]+=1
            if x>=0 and y<0:p.append(rec)
    remain_base=set(u['slack'])-set(matched)
    remain_cmp=set(v['slack'])-{b for b,_ in matched.values()}
    def remaining(d,ss):
        return [{'sta_endpoint':s,'Q_aliases':sorted(d['identity'].get(s,set())), 'slack_ns':d['slack'][s]}
                for s in sorted(ss)]
    return dict(matched_observables=len(matched),timed_both_by_kind=kinds,common_timed_both=sum(kinds.values()),
                newly_failing_setup_endpoints=p,lost_common_timed_endpoints=lost,new_common_timed_endpoints=gained,
                matched_not_timed_in_either=absent,unmatched_timed_base=remaining(u,remain_base),
                unmatched_timed_trial=remaining(v,remain_cmp))
A,B,C=(arm(x) for x in ARMS)
out=dict(arms={k:dict(coverage=len(x['slack']),artifact_hashes=x['artifact_hashes'],
                       timed_unlabeled=x['timed_unlabeled']) for k,x in zip(ARMS,(A,B,C))},
         serial_vs_reference=compare(A,B),overlap_vs_serial=compare(B,C),overlap_vs_reference=compare(A,C))
print(json.dumps(out,sort_keys=True,indent=2))

