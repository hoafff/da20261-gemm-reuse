#!/usr/bin/env python3
"""Evaluate signed, preregistered comparable core-mapping deltas."""
from pathlib import Path
from decimal import Decimal as D
from hashlib import sha256
import json,re,sys
P=Path(sys.argv[1])
g=('setup','hold','recovery','removal','reg_reg','data_reg','reg_out','data_out','reg_sram','sram_reg','sram_out','data_sram')
def need(x,s):
    if not x:raise ValueError(s)
def sha(f):return sha256(f.read_bytes()).hexdigest()
def one(name):
    d=P/name
    j=json.loads((d/'summary.json').read_text())
    need(j['netlist_sha256']==sha(d/'mapped.v'),'exact serialized mapped arm')
    t=(d/'sta.log').read_text()
    need(t.count('CORE_SCREEN_COMPLETE')==1 and 'SRAM_ARC_PINS 46_D 32_Q' in t and not re.search(r'^Error:',t,re.M),'incomplete STA')
    prefix,*rr=re.split(r'(?m)^PATH (\S+)\n',t)
    counts={k:int(v) for k,v in re.findall(r'^GROUP_PINS (\w+) (\d+)$',prefix,re.M)}
    need(counts['opD']==46 and counts['opQ']==32 and counts['ck']==1 and counts['regD']==j['ff'],'timing graph inventory')
    warnings={}
    for label,k,pins in re.findall(r'(?m)^Warning: There (?:is|are) (\d+) ([^\n]+)\.\n((?:  [^\n]+\n)*)',prefix):
        warnings[k]=dict(count=int(label),pins=pins.split())
    need(not any('missing set_' in k or 'no clock' in k for k in warnings),'clock or constraints missing')
    paths={}
    for name,txt in zip(rr[::2],rr[1::2],strict=True):
        if 'No paths found.' in txt:
            paths[name]=None;continue
        def one_rx(rx):
            x=re.findall(rx,txt,re.M);need(len(x)==1,'path cardinality '+name);return x[0]
        paths[name]=dict(slack_ns=float(one_rx(r'^\s*([+-]?\d+\.\d+)\s+slack \((?:MET|VIOLATED)\)')),
                         start=one_rx(r'^Startpoint: (.*)$'),end=one_rx(r'^Endpoint: (.*)$'),
                         group=one_rx(r'^Path Group: (.*)$'))
        need(paths[name]['group']==('asynchronous' if name in ('recovery','removal') else 'core_clk'),'setup/recovery split')
    need(tuple(paths)==g and all(paths[k] is not None for k in ('setup','hold','removal','recovery','reg_sram','sram_reg')),'critical group inventory')
    tns=re.findall(r'^tns\s+([+-]?\d+\.\d+)$',t,re.M);need(len(tns)==1,'unfiltered TNS')
    j.update(timing=paths,sta_warnings=warnings,path_pin_counts=counts,
             sta_log_sha256=sha(d/'sta.log'),tns_max_unfiltered_ns=float(tns[0]))
    return j
def f(x):return D(str(x))
def calc(a,b):
    paths={k:float(f(b['timing'][k]['slack_ns'])-f(a['timing'][k]['slack_ns']))
           for k in g if a['timing'][k] is not None and b['timing'][k] is not None}
    rel=100*(f(b['stdcell_area_um2'])-f(a['stdcell_area_um2']))/f(a['stdcell_area_um2'])
    newly_bad=[k for k in g if k not in ('hold','recovery','removal') and b['timing'][k] is not None
               and (a['timing'][k] is None or a['timing'][k]['slack_ns']>=0) and b['timing'][k]['slack_ns']<0]
    newly_cut=[k for k in g if a['timing'][k] is not None and b['timing'][k] is None]
    return dict(standard_cell_area_ratio_percent=float(rel),ff_delta=b['ff']-a['ff'],slack_delta_ns=paths,
                area_gate=rel<=D('1.00'),setup_wns_gate=f(paths['setup'])>=D('-0.100'),
                newly_failing_setup_classes=newly_bad,newly_cut_classes=newly_cut,
                exact_opensta_unconstrained_endpoint_list=a['sta_warnings']==b['sta_warnings'])
a,b,c=[one(x) for x in ('reference','serial','overlap')]
for k in ('top_ports','macro_ports','std_lib','source','yosys','template'):
    need(a[k]==b[k]==c[k],'controlled comparison '+k)
ab=calc(a,b);ac=calc(a,c);bc=calc(b,c)
def passgate(r):return r['area_gate'] and r['setup_wns_gate'] and not r['newly_failing_setup_classes'] and not r['newly_cut_classes'] and r['exact_opensta_unconstrained_endpoint_list']
out=dict(reference=a,serial=b,overlap=c,serial_vs_reference=ab,overlap_vs_reference=ac,overlap_vs_serial=bc,
         diagnostic_primary_gate='PASS' if passgate(bc) else 'REJECT',crosscheck_vs_unchanged_reference='PASS' if passgate(ac) else 'REJECT')
print(json.dumps(out,sort_keys=True,indent=2))

