#!/usr/bin/env python3
"""Reduce measured clk/explicit-reset/macro paths and apply frozen directed decision."""
from pathlib import Path
import hashlib,json,re,sys,decimal
R=Path(sys.argv[1])
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(y,s):
    if not y:raise ValueError(s)
paths_required=('setup','hold','same_endpoint','target_through_endpoint','recovery','removal',
                'accQ_accD','regQ_opD','opQ_regD','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
hold_guards=('setup','hold','recovery','removal','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
st=decimal.Decimal
def report(file):
    t=file.read_text()
    need(t.count('TIMING_SCREEN_COMPLETE')==1 and '[ERROR ' not in t and not re.search(r'^Error:',t,re.M),'timing report incomplete')
    need(t.count('SRAM_ARCS ')==3 and 'clk                      12.00' in t and
         re.search(r'^TREE_NETS_CHECKED 123$',t,re.M),'same arcs/clock/entire reset tree')
    split=re.split(r'(?m)^PATH (\S+)\n',t)
    d={}
    for k,s in zip(split[1::2],split[2::2],strict=True):
        if k not in paths_required:continue
        # Clock paths explicit -path_group filter; each grouping has one report.
        ss=re.findall(r'^Startpoint: (.*)$',s,re.M);ee=re.findall(r'^Endpoint: (.*)$',s,re.M)
        group=re.findall(r'^Path Group: (.*)$',s,re.M)
        ws=re.findall(r'^\s*([+-]?\d+\.\d+)\s+slack \((?:VIOLATED|MET)\)',s,re.M)
        need(len(ss)==len(ee)==len(group)==len(ws)==1,'path absent or ambiguous '+k)
        need(group[0]==('asynchronous' if k in ('recovery','removal') else 'clk'),'incorrect path group '+k)
        d[k]=dict(start=ss[0],end=ee[0],group=group[0],slack_ns=float(ws[0]))
    need(set(d)==set(paths_required),'path set')
    for p in ('same_endpoint','target_through_endpoint'):
        need(d[p]['start'].startswith('_097402_ ') and d[p]['end'].startswith('_098675_ '),'same-source/counter D pair')
    l=re.search(r'(?ms)^DIRECTED_ELECTRICAL_BEGIN\n(.*?)^DIRECTED_ELECTRICAL_END$',t)[1]
    curr=None; E={}
    for line in l.splitlines():
        if line in ('max slew','max capacitance'):
            curr=line;E[curr]=[]
        m=re.fullmatch(r'(\S+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+\((MET|VIOLATED)\)',line)
        if m:
            need(curr,'electrical table without rule header')
            pin,lim,actual,slack,status=m.groups()
            E[curr].append(dict(pin=pin,limit=float(lim),actual=float(actual),slack=float(slack),status=status))
    need(set(E)=={'max slew','max capacitance'} and all(E.values()),'target electrical rows absent')
    cap=max(E['max capacitance'],key=lambda a:a['actual'])
    slew=max(E['max slew'],key=lambda a:a['actual'])
    need(cap['pin']=='_066244_/Y','correct driver electrical check')
    tree_text=re.search(r'(?ms)^TREE_NET .*?^TREE_NETS_CHECKED 123$',t)[0]
    need('(VIOLATED)' not in tree_text,'reset electrical violations found; archive evidence and no accept')
    tns=float(re.search(r'(?m)^tns\s+([+-]?\d+\.\d+)',t)[1])
    return dict(paths=d,static_cap_pf=cap,max_target_net_slew_ns=slew,reset_tree_rule_violations=0,
                total_negative_slack_max_unfiltered_ns=tns,log_sha256=h(file))
a=report(R/'baseline.log');b=report(R/(sys.argv[2] if len(sys.argv)>2 else 'treated.log'))
geo=json.loads((R/'connectivity.json').read_text())
need(geo['contraction']=='PASS','not isolated')
def d(k):return st(str(b['paths'][k]['slack_ns']))-st(str(a['paths'][k]['slack_ns']))
deltas={k:float(d(k)) for k in paths_required}
cap_limits=b['static_cap_pf']['actual']<=0.0848777 and b['static_cap_pf']['actual']<a['static_cap_pf']['actual']
slew_limits=b['max_target_net_slew_ns']['actual']<=2.0 and b['max_target_net_slew_ns']['actual']<a['max_target_net_slew_ns']['actual']
guard=dict(target_cap_improved_and_within_liberty=cap_limits,
            target_max_slew_improved_and_within_2_ns=slew_limits,
            same_source_to_same_d_improves_ge_1ns=d('same_endpoint')>=st('1.0'),
            other_path_groups_not_worse_by_more_than_0p001ns=all(d(k)>=st('-0.001') for k in hold_guards))
failures={k:float(d(k)) for k in hold_guards if d(k)<st('-0.001')}
out=dict(verdict=('PASS' if all(guard.values()) else 'REJECT'),gates=guard,protected_slack_regressions_ns=failures,
         baseline=a,treated=b,slack_delta_ns=deltas,connectivity=geo,prereg_sha256=h(R/'PREREG.txt'))
print(json.dumps(out,sort_keys=True,indent=2))

