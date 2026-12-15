#!/usr/bin/env python3
"""Reduce two already-written reports. No CAD execution."""
from pathlib import Path
from collections import defaultdict
from decimal import Decimal as D
import hashlib,json,re,sys
old,mp,new=map(Path,sys.argv[1:])
def read(p):return json.loads(p.read_text())
def h(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(c,m):
    if not c:raise ValueError(m)
def one(p,s,flags=0):
    a=re.findall(p,s,flags)
    need(len(a)==1,'missing or ambiguous '+p)
    return a[0]
def nn(d):return round(float(d),8)
N=r'[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?'
arcs=('accQ_accD','regQ_opD','opQ_regD','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
base=('setup','hold','recovery','removal')+arcs
added=tuple(k+'_hold' for k in arcs)+('original_same_Q_D_setup','original_through_setup')
def collect(txt,period,names):
    need(txt.count('TIMING_SCREEN_COMPLETE')==txt.count('CENSUS_COMPLETE')==1,'full log')
    need(one(r'^clk\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$',txt,re.M)==
        ('10.00','0.00','5.00') if period==10 else
        one(r'^clk\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$',txt,re.M)==('12.00','0.00','6.00'),'logged waveform')
    head,*split=re.split(r'^PATH (\S+)\n',txt.split('TREE_NET ',1)[0],flags=re.M)
    blocks=dict(zip(split[::2],split[1::2],strict=True))
    need(set(blocks)==set(names),'missing printed path groups')
    paths={}
    for k,t in blocks.items():
        if 'No paths found.' in t:
            paths[k]=None
            continue
        st=one(r'^Startpoint: ([^\n]+)',t,re.M)
        en=one(r'^Endpoint: ([^\n]+)',t,re.M)
        pg=one(r'^Path Group: ([^\n]+)',t,re.M)
        need(pg==('asynchronous' if k in ('recovery','removal') else 'clk'),'actual path group '+k)
        arrival=re.findall(r'^\s*('+N+r')\s+data arrival time\s*$',t,re.M)
        required=re.findall(r'^\s*('+N+r')\s+data required time\s*$',t,re.M)
        need(len(arrival)==len(required)==2,'path arrival/required decomposition')
        arc=re.findall(r'^\s*('+N+r')\s+('+N+r')\s+('+N+r')\s+([v^]) (.*) clock clk \((rise|fall) edge\)\s*$',t,re.M)
        # OpenSTA clock edge rows have no ^/v; recover exact printed edge/time separately.
        if not arc:
            edges=re.findall(r'^\s*('+N+r')\s+('+N+r')\s+('+N+r')\s+clock clk \((rise|fall) edge\)\s*$',t,re.M)
        else:
            edges=[(a,b,c,z) for a,b,c,_,_,z in arc]
        need(len(edges)==2,'two explicit ideal clock edges')
        paths[k]=dict(start=st,end=en,group=pg,slack=nn(D(one(r'^\s*('+N+r')\s+slack \((?:MET|VIOLATED)\)\s*$',t,re.M))),
                  arrival=nn(D(arrival[0])),required=nn(D(required[0])),clock_edges=[[x[-1],float(x[2])] for x in edges])
    need(all(paths[k] is not None for k in base),'all legacy required paths present')
    sc={p.replace('\\',''):D(v) for p,v in re.findall(r'^CENSUS (\S+) ('+N+r')$',txt,re.M)}
    need(int(one(r'^CENSUS_ENTRIES (\d+)$',txt,re.M))==len(sc) and 7000<len(sc)<14000,'one value per timed endpoint')
    need(abs(min(sc.values())-D(str(paths['setup']['slack'])))<D('0.00001'),'setup census worst consistent')
    warns=re.findall(r'^Warning: There (?:is|are) (\d+) ([^.\n]+)\.\n((?:  [^\n]*\n)*)',head,re.M)
    need(len(warns)==3,'warning class inventory')
    ports={k:int(v) for k,v in re.findall(r'^PORTS (\S+) (\d+)$',head,re.M)}
    need({k:ports[k] for k in ('opQ','opD','p0Q','p0D','p1Q','p1D','macroClock')}==
         dict(opQ=32,opD=46,p0Q=256,p0D=376,p1Q=256,p1D=80,macroClock=17),'macro timing pin group inventory')
    anno=tuple(int(v) for v in one(r'^Found (\d+) unannotated drivers\.\nFound (\d+) partially unannotated drivers\.',head,re.M))
    elec={}
    for name,piece in [('global',txt.split('GLOBAL_RULE_CHECKS\n',1)[1]),('tree',txt.split('TREE_NET ',1)[1].split('GLOBAL_RULE_CHECKS\n',1)[0])]:
        tag=None
        e={'max slew':set(),'max capacitance':set()}
        for l in piece.splitlines():
            if l in e:tag=l
            m=re.fullmatch(r'(\S+)\s+'+N+r'\s+'+N+r'\s+'+N+r'\s+\(VIOLATED\)',l)
            if m:
                need(tag in e,'untagged electrical violation')
                e[tag].add(m[1])
        elec[name]={k:len(v) for k,v in e.items()}
    tns=nn(D(one(r'^tns\s+('+N+r')$',txt,re.M)))
    sm={'paths':paths,'unfiltered_max_delay_tns':tns,'unconstrained':{c:{'count':int(v),'endpoints':p.split()} for v,c,p in warns},
        'parasitic_driver_annotation_missing':list(anno),'timing_pin_groups':ports,'electrical_pin_counts':elec}
    return sm,sc,blocks
def nameset(g,sc):
    alias={}
    for n,v in g['netnames'].items():
        if n.startswith('$') or v.get('hide_name',0) or re.fullmatch(r'(?:_\d+_|inst_\d+)',n):continue
        for i,b in enumerate(v['bits']):
            if not isinstance(b,int):continue
            off=v.get('offset',0)+(len(v['bits'])-1-i if v.get('upto',0) else i)
            alias.setdefault(b,set()).add('Q:'+ (n if len(v['bits'])==1 else f'{n}[{off}]'))
    res={}
    for p in sc:
        if '/' not in p:
            need(p in g['ports'],'unknown top port')
            res[p]={'PORT:'+p}
            continue
        c,leaf=p.rsplit('/',1)
        v=g['cells'][c]
        if v['type'].startswith(('sram22_','sky130_sram_')):res[p]={'SRAM:'+p}
        elif 'DFF' in v['type']:
            need(leaf=='D' and len(v['connections']['Q'])==1,'unknown FF target')
            res[p]=alias.get(v['connections']['Q'][0],set())
        else:raise ValueError('unknown group endpoint '+p)
    return res
def pair(x,y,ns,nt):
    a=defaultdict(set);b=defaultdict(set)
    for p,v in ns.items():
        for n in v:a[n].add(p)
    for p,v in nt.items():
        for n in v:b[n].add(p)
    f=defaultdict(set);g=defaultdict(set)
    for n in a.keys()&b.keys():
        if len(a[n])==len(b[n])==1:
            l,r=next(iter(a[n])),next(iter(b[n]))
            f[l].add(r)
            g[r].add(l)
    m={l:next(iter(r)) for l,r in f.items() if len(r)==1 and len(g[next(iter(r))])==1}
    paired={l:y[r]-x[l] for l,r in m.items()}
    worst=min(paired,key=lambda p:(paired[p],p))
    return dict(common=len(m),unmatched_A=sorted(set(x)-set(m)),unmatched_D1=sorted(set(y)-set(m.values())),
                A_pass_to_D1_fail=sum(x[l]>=0>y[r] for l,r in m.items()),
                A_fail_to_D1_pass=sum(x[l]<0<=y[r] for l,r in m.items()),
                endpoints_with_more_negative_D1_slack=sum(v<0 for v in paired.values()),
                worst_D1_minus_A=dict(A=worst,D1=m[worst],common_alias=sorted(ns[worst]&nt[m[worst]]),delta_ns=nn(paired[worst])))
prov=read(new/'preflight.json')
done=read(new/'completed.json')
R={};X={};K={}
for a in ('A','D1'):
    folder=old/'proof/trial-v2'/a
    ck=prov['arms'][a]
    need(h(folder/'trial.odb')==ck['odb'] and h(folder/'trial.def')==ck['def'],'sealed ODB/DEF did not change')
    fresh=new/(a+'.log')
    need(done[a]['log_sha256']==h(fresh) and h(folder/'rc.log')==ck['old_log'],'exact 10/12ns log provenance')
    hist=('history_setup','history_hold') if a=='D1' else ()
    prev,u,o=collect((folder/'rc.log').read_text(),12,base+hist)
    now,v,b=collect(fresh.read_text(),10,base+hist+added)
    for k in ('unconstrained','parasitic_driver_annotation_missing','timing_pin_groups','electrical_pin_counts'):
        need(prev[k]==now[k],'changed view coverage or electrical report: '+a+' '+k)
    need(set(u)==set(v),'period change loses/introduces an endpoint: '+a)
    graph=read(mp/a/'netlist.json')['modules']['r4_soc']
    K[a]=nameset(graph,v);X[a]=v
    tst=now['paths']
    if a=='D1':need(K[a][ck['history']]=={'Q:core.ab_group_q'},'history FF actual alias')
    for k in ('original_same_Q_D_setup','original_through_setup'):
        need(tst[k] and tst[k]['start']==prev['paths']['setup']['start'] and tst[k]['end']==prev['paths']['setup']['end'],'observed original pins')
    downstream={}
    for p in (ck['through1'],ck['through2']):
        if not p:continue
        row=r'^\s*(\d+)\s+('+N+r')\s+('+N+r')\s+('+N+r')\s+('+N+r')\s+[v^] '+re.escape(p)+r' \((NOR2X1)\)'
        oldar=one(row,o['setup'],re.M);newar=one(row,b['original_through_setup'],re.M)
        def ar(x):return dict(fanout=int(x[0]),path_effective_cap_pF=float(x[1]),path_slew_ns=float(x[2]),path_increment_ns=float(x[3]),arrival_ns=float(x[4]),master=x[5])
        downstream[p]={'old':ar(oldar),'new':ar(newar)}
    cross=sorted((dict(pin=k,old_ns=nn(u[k]),new_ns=nn(v[k])) for k in u if u[k]>=0>v[k]),key=lambda q:(q['new_ns'],q['pin']))
    for q in cross:q['physical_alias']=sorted(K[a][q['pin']])
    R[a]=dict(old=prev,new=now,observed_overload=downstream,
        timed_setup_endpoint_count=len(v),same_pin_12ns_10ns_pass_to_fail=len(cross),
        same_pin_12ns_10ns_pass_to_fail_worst_10=cross[:10],
        setup_10ns_still_violating_count=sum(s<0 for s in v.values()),checkpoint=done[a])
lab=(old/'proof/inputs/cells-ss.lib').read_text()
nor=re.split(r'(?m)^  cell \(NOR2X1\) \{\n',lab)[1].split('\n  cell (',1)[0]
lim=one(r'max_capacitance\s*:\s*('+N+r');',nor)
limit=one(r'default_max_transition\s*:\s*('+N+r');',lab)
print(json.dumps(dict(scope='10 ns ideal placement-estimated RC, original 12 ns synthesis, mixed Liberty, no signoff',
    NOR2X1_output_max_cap_pF=float(lim),default_max_transition_ns=float(limit),arms=R,
    clock_endpoint_alias_comparison_D1_vs_A=pair(X['A'],X['D1'],K['A'],K['D1'])),indent=2,sort_keys=True))
