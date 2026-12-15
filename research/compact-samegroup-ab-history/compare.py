#!/usr/bin/env python3
"""Complete crossing census for the matched C→D screen; exact accepted notes vs per-endpoint."""
from pathlib import Path
import json,hashlib,re,sys
P,H=map(Path,sys.argv[1:3])  # published-study root (including proof/); new-study root
B=P/'proof/serial'
C=P/'proof/overlap'
D=H/'map/history'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(x,m):
    if not x:raise ValueError(m)
need(sha(P/'evidence.json')=='65281920e51cb008610e8e4debfa0d4c3d77195122bd635b4d0ca444f146a5f6','reviewed mapped baseline')
need(sha(P/'endpoint-evidence.json')=='c4a3645deac2adee55287b5b01458e8e66fec379410031e9fe3e2788a5c6d19e','reviewed census')
need(sha(P/'check_census.py')=='1aeeb6527b86fba39308201a6076529374ecd7cd6c67554acdc6d5059ff959c7','exact census parser')
need(sha(P/'reduce.py')=='60db7dcde5dc32b9aef169604baabd48d2cc7b1cd1293a40765ab9e1e417298b','exact path parser')
for n in ('map-template.ys','screen.tcl','census.tcl'):
    need(sha(P/n)==sha(H/n),'identical map template/constraint script '+n)
code=(P/'check_census.py').read_text().split('A,B,C=(arm(x)')[0]
def subset(raw,root,stop,fn,arm):
    old=sys.argv[1];sys.argv[1]=str(root)
    ctx={}
    try:
        exec(compile(raw.split(stop)[0],fn,'exec'),ctx)
        return ctx['arm' if fn=='census' else 'one'](arm)
    finally:sys.argv[1]=old
u,v=(subset(code,q.parent,'A,B,C=(arm(x)','census',q.name) for q in (C,D))
red=(P/'reduce.py').read_text()
b,c,d=(subset(red,q.parent,'a,b,c=[one','reduce',q.name) for q in (B,C,D))
old=json.loads((P/'evidence.json').read_text())
oldt=json.loads((P/'endpoint-evidence.json').read_text())
need(old['serial']==b and old['overlap']==c,'raw B/C exactly published aggregate')
need(oldt['arms']['overlap']['artifact_hashes']==u['artifact_hashes'],'raw C census exactly published')
same=('top_ports','macro_ports','std_lib','source','yosys','template','macro_count','mapping_script_sha256')
need(all(c[k]==d[k] for k in same),'same timing configuration and SRAM/port shape')
need({k for k,vv in c['source_inputs'].items() if vv!=d['source_inputs'][k]}=={'r4_core.sv'},'only tested document differs')
need(not (u['timed_unlabeled'] or v['timed_unlabeled']),'unlabeled timed endpoint')
def matchids(x,es):
    # Exact, entire public alias set to avoid relying on one potentially ambiguous name.
    # State replacement is not logically equivalent Q outside group; direct check below.
    out={}
    for e in es:
        ss=x['identity'][e]
        clean=frozenset(k for k in ss if not re.fullmatch(r'Q:ab_b_after\[\d+\]',k))
        need(clean and clean not in out,'canonical alias unique '+e)
        out[clean]=e
    return out
def name_endpoint(s,q,src,old):
    e=next(iter(s['owner']['Q:'+q]))
    g=json.loads((src/'mapped.json').read_text())['modules']['r4_core']
    ff=g['cells'][e.removesuffix('/D')]
    need(ff['type']=='DFFRX1' and ff['connections']['Q']==g['netnames'][q]['bits']
         and ff['connections']['CK']==g['ports']['clk']['bits'] and ff['connections']['RN']==g['ports']['rst_n']['bits'],q+' raw FF pin binding')
    if not old:
        need(ff['connections']['D']==g['netnames']['ab_group']['bits'],'raw D matches exactly ab_group')
    return e
ep_C=name_endpoint(u,'a_started',C,True)
ep_D=name_endpoint(v,'ab_group_q',D,False)
x=matchids(u,set(u['slack'])-{ep_C});y=matchids(v,set(v['slack'])-{ep_D})
cmp=[]
for k in x.keys()&y.keys():
    e1,e2=x[k],y[k]
    z1,z2=u['slack'][e1],v['slack'][e2]
    cmp.append(dict(names=sorted(k),c_pin=e1,d_pin=e2,c_ns=z1,d_ns=z2,delta_ns=round(z2-z1,8)))
loss=[dict(names=sorted(k),c_pin=x[k],c_ns=u['slack'][x[k]]) for k in x.keys()-y.keys()]
gain=[dict(names=sorted(k),d_pin=y[k],d_ns=v['slack'][y[k]]) for k in y.keys()-x.keys()]
cross=sorted((q for q in cmp if q['c_ns']>=0 and q['d_ns']<0),key=lambda q:q['d_ns'])
samepar={k:round(d['timing'][k]['slack_ns']-r['slack_ns'],6)
         for k,r in c['timing'].items() if r is not None and d['timing'][k] is not None}
area=100*(d['stdcell_area_um2']/b['stdcell_area_um2']-1)
results=dict(profile='paired core-only diagnostic; 9T and SRAM22 mixed, no wire/pads/real board',
    shape=dict(serial_um2=b['stdcell_area_um2'],old_c_um2=c['stdcell_area_um2'],history_um2=d['stdcell_area_um2'],
    old_ff=c['ff'],history_ff=d['ff'],macro_count=d['macro_count'],area_uplift_over_serial_pct=area),
    scheduler=dict(old_ep=ep_C,new_ep=ep_D,old_slack_ns=u['slack'][ep_C],new_slack_ns=v['slack'][ep_D]),
    common=dict(old_c=len(u['slack']),history=len(v['slack']),matched=len(cmp),common_new_failing=cross,
       worsened=sum(q['delta_ns']<0 for q in cmp),tied=sum(q['delta_ns']==0 for q in cmp),improved=sum(q['delta_ns']>0 for q in cmp),
       worst_delta=min(cmp,key=lambda q:(q['delta_ns'],q['names'])),missing=loss,extra=gain),
    max_tns_unfiltered_ns={q:z['tns_max_unfiltered_ns'] for q,z in (('serial',b),('old_c',c),('history',d))},
    classes_ns={k:{'old_c':c['timing'][k]['slack_ns'],'history':d['timing'][k]['slack_ns'],'delta':p}
    for k,p in samepar.items()},prior_artifact_c=u['artifact_hashes'],new_artifact_d=v['artifact_hashes'],
    prior_mapped=c['netlist_sha256'],trial_mapped=d['netlist_sha256'],exact_unconstrained=(c['sta_warnings']==d['sta_warnings']))
crit=dict(area=area<=1,ff_and_macro=d['ff']<=c['ff'] and d['macro_count']==1,raw_replacement=u['slack'].get(ep_C) is not None and v['slack'][ep_D]>=0,
          no_lost_or_new_timing=len(cmp)==3663 and not loss and not gain and c['sta_warnings']==d['sta_warnings']
             and all((z is None)==(d['timing'][k] is None) for k,z in c['timing'].items()),
          common_no_crossing=not cross,relative_setup=samepar['setup']>=-.100)
results.update(relative_criteria=crit,relative_screen='PASS' if all(crit.values()) else 'REJECT',
                   absolute_timing='OPEN: synthetic mixed screen; negative setup and removal retained')
print(json.dumps(results,indent=2,sort_keys=True))
