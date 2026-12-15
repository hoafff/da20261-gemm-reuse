#!/usr/bin/env python3
"""Reduce paired full-SoC mapped structure and optional zero-wire screen."""
import hashlib,json,re,sys
from pathlib import Path

root=Path(sys.argv[1])
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(y,s):
    if not y: raise ValueError(s)
def area_arm(arm):
    d=root/arm
    q=json.loads((d/'summary.json').read_text())
    need(h(d/'r4_soc.v')==q['netlist_sha256'],'netlist hash')
    net=json.loads((d/'netlist.json').read_text())['modules']['r4_soc']
    ff_q={b for c in net['cells'].values() if 'DFF' in c['type'] for b in c['connections'].get('Q',[])}
    def count(rex):
        return len({b for k,v in net['netnames'].items() if re.search(rex,k) for b in v['bits'] if b in ff_q})
    aa=count(r'^core\.accum\[')
    fifo=count(r'^core\.outfifo\.data\[')
    dot=count(r'^core\.sums\[')
    need(len(ff_q)==sum(q['ff_counts'].values()),'Q flop correspondence')
    need(aa== (2048 if arm=='r32' else 1472) and dot==72,'exact accumulator/pipeline storage')
    return dict(area_um2=q['stdcell_area_um2'],stdcells=q['stdcell_instances'],ff=len(ff_q),
                accumulator_ff=aa,output_fifo_payload_ff=fifo,dot4_sums_ff=dot,
                other_ff=len(ff_q)-aa-fifo-dot,macros=q['macro_instances'],netlist=q['netlist_sha256'],
                script=q['script_sha256'],core=q['core_sha256'])
def sta_arm(arm):
    d=root/arm
    p=d/'zero-wire.log'
    t=p.read_text()
    need(t.count('SCREEN COMPLETE')==1 and not re.search(r'^Error:',t,re.M),'incomplete timing screen')
    sections=re.split(r'(?m)^PATH (\S+)\n',t)
    paths={}
    for name,body in zip(sections[1::2],sections[2::2],strict=True):
        seq=[]
        for part in re.split(r'(?m)^Startpoint: ',body)[1:]:
            begin=part.splitlines()[0]
            end=re.findall(r'^Endpoint: (.*)$',part,re.M)
            group=re.findall(r'^Path Group: (.*)$',part,re.M)
            slack=re.findall(r'^\s*([+-]?[0-9.]+)\s+slack \((?:MET|VIOLATED)\)',part,re.M)
            need(len(end)==len(slack)==len(group)==1,'bad timing path '+name)
            seq.append(dict(slack_ns=float(slack[0]),start=begin,end=end[0],group=group[0]))
        need(seq,'no timings in group '+name)
        paths[name]=dict(**min(seq,key=lambda x:x['slack_ns']),groups=seq)
    need(len(paths)==12,'path coverage')
    tns=re.findall(r'^tns\s+([+-]?[0-9.]+)',t,re.M)
    need(len(tns)==1,'setup TNS')
    pcount={k:int(v) for k,v in re.findall(r'^PORTS (\w+) (\d+)$',t,re.M)}
    need(pcount['accQ']==pcount['accD']==(2048 if arm=='r32' else 1472),'STA coverage of accumulator')
    cap=re.findall(r'^\s+(\d+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+[0-9.]+\s+\^ \S+/Q \(DFFRX1\)\s*\n\s+rst_n \(net\)',t,re.M)
    need(len(cap)>=2,'reset fanout evidence')
    fa,ca,sl,de=cap[0]
    unc=re.findall(r'^Warning: There (?:is|are) (.*)',t,re.M)
    global_ws=[float(x) for x in re.findall(r'^worst slack\s+([+-]?[0-9.]+)',t,re.M)]
    need(global_ws==[paths['all_max']['slack_ns'],paths['all_min']['slack_ns']],'headline report mismatch')
    return dict(paths=paths,max_delay_tns_ns_unfiltered=float(tns[0]),pin_counts=pcount,unconstrained=unc,
        reset=dict(fanout=int(fa),capacitance_pf=float(ca),slew_ns=float(sl),cq_ns=float(de)),log_sha256=h(p))

a,b=(area_arm(w) for w in ('r32','r23-shared'))
need(a['script']==b['script'],'same mapping recipe')
report=dict(mapping=dict(r32=a,r23_shared=b),delta={k:b[k]-a[k] for k in ('area_um2','stdcells','ff',
            'accumulator_ff','output_fifo_payload_ff','dot4_sums_ff','other_ff')})
if len(sys.argv)>2 and sys.argv[2]=='--sta':
    a,b=(sta_arm(w) for w in ('r32','r23-shared'))
    need(set(a['paths'])==set(b['paths']),'same compared path groups')
    report['mixed_pvt_zero_wire']=dict(r32=a,r23_shared=b,slack_delta_ns={
            k:b['paths'][k]['slack_ns']-a['paths'][k]['slack_ns'] for k in a['paths']})
print(json.dumps(report,sort_keys=True,indent=2))

