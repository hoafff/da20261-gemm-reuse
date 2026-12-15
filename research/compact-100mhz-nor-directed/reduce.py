#!/usr/bin/env python3
"""Read-only gate on exact prior/repaired logs and signed structural receipt."""
from pathlib import Path
from decimal import Decimal as D
import hashlib,json,re,sys
H=Path(__file__).resolve().parent
D0,R=(Path(x).resolve() for x in sys.argv[1:])
def h(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(p.read_text())
def need(b,s):
    if not b:raise ValueError(s)
def one(p,s,f=re.M):
    v=re.findall(p,s,f)
    need(len(v)==1,'not one '+p)
    return v[0]
def q(x):return round(float(x),8)
N=r'[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?'
C=j(D0/'observed/completed.json');A=j(H/'audit.json');E=j(R/'execution.json')
mustsha='994d7cd3f5e57791be348f373d87daa96c064bd53941126ce94573d76d2d29fc'
need(h(D0/'evidence.json')==mustsha,'exact baseline timing summary')
L=j(D0/'evidence.json')
P=('regQ_opD','opQ_regD','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
protected=('recovery','removal')+P+tuple(x+'_hold' for x in P)
def read_log(path,sha,arm,treated):
    need(h(path)==sha,'exact timing transcript')
    s=path.read_text()
    need(s.count('TIMING_SCREEN_COMPLETE')==s.count('CENSUS_COMPLETE')==1,'complete timing')
    need(one(r'^clk\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$',s)==('10.00','0.00','5.00'),'fixed 10ns report')
    h0,*pairs=re.split(r'^PATH (\S+)\n',s.split('TREE_NET ',1)[0],flags=re.M)
    P0=dict(zip(pairs[::2],pairs[1::2],strict=True))
    vals={}
    for k,t in P0.items():
        need('No paths found.' not in t,'absent path '+k)
        vals[k]=dict(slack=D(one(r'^\s*('+N+r')\s+slack \((?:MET|VIOLATED)\)\s*$',t)),
            from_=one(r'^Startpoint: ([^\n]+)$',t),to=one(r'^Endpoint: ([^\n]+)$',t),
            group=one(r'^Path Group: ([^\n]+)$',t))
        need(vals[k]['group']==('asynchronous' if k in ('recovery','removal') else 'clk'),'scope of path class')
    sc={p.replace('\\',''):D(v) for p,v in re.findall(r'^CENSUS (\S+) ('+N+r')$',s,re.M)}
    need(len(sc)==int(one(r'^CENSUS_ENTRIES (\d+)$',s)) and len(sc)>=7000,'endpoint inventory no truncation')
    need(abs(min(sc.values())-vals['setup']['slack'])<D('0.00001'),'WNS vs census')
    inp=one(r'^Found (\d+) unannotated drivers\.\nFound (\d+) partially unannotated drivers\.',h0)
    tree=s.split('TREE_NET ',1)[1].split('GLOBAL_RULE_CHECKS\n',1)[0]
    glob=s.split('GLOBAL_RULE_CHECKS\n',1)[1].split('DIRECTED_LOCAL_NOR_CHECKS\n',1)[0]
    def vios(u):
        tags={'max slew':{},'max capacitance':{}}
        t=None
        for line in u.splitlines():
            if line in tags:t=line
            r=re.fullmatch(r'(\S+)\s+('+N+r')\s+('+N+r')\s+('+N+r')\s+\(VIOLATED\)',line)
            if r:
                need(t in tags,'unknown electrical violation category')
                k,lim,val,sl=r.groups()
                need(k not in tags[t] or tags[t][k]['limit']==float(lim),'conflicting electrical limit')
                rec=dict(limit=float(lim),value=float(val),slack=float(sl))
                if k not in tags[t] or rec['slack']<tags[t][k]['slack']:tags[t][k]=rec
        return tags
    warn=re.findall(r'^Warning: There (?:is|are) (\d+) ([^.\n]+)\.\n((?:  [^\n]*\n)*)',h0,re.M)
    groups={k:int(v) for k,v in re.findall(r'^PORTS (\S+) (\d+)$',h0,re.M)}
    tns=D(one(r'^tns\s+('+N+r')$',s))
    rows=re.findall(r'^\s*(\d+)\s+('+N+r')\s+('+N+r')\s+('+N+r')\s+('+N+r')\s+[v^] (\S+)\s+\((\S+)\)',P0['original_through_setup'],re.M)
    tgt=A[arm]['driver']+'/Y'
    ti=[i for i,row in enumerate(rows) if row[5]==tgt]
    need(len(ti)==1 and ti[0]>0 and rows[ti[0]][-1]=='NOR2X1','one NOR on directed path')
    ft,cap,slew,inc,arr,pin,cell=rows[ti[0]]
    previous=rows[ti[0]-1]
    target=dict(pin=pin,cap_pF=float(cap),output_slew_ns=float(slew),arc_delay_ns=float(inc),arrival_ns=float(arr),
        target_fanout=int(ft),preceding_cell_output_slew_ns=float(previous[2]),preceding_pin=previous[5])
    local=None
    if treated:
        pins=re.findall(r'^DIRECTED_NOR_PIN (\S+) (\S+)$',s,re.M)
        need(len(pins)==3 and 'DIRECTED_LOCAL_NOR_COMPLETE' in s,'target local electrical reports printed')
        pins=dict(pins)
        need(pins=={A[arm]['driver']+'/'+p:n for p,n in {'Y':A[arm]['net'],**A[arm]['driver_input_nets']}.items()},
             'exact target-side network for report')
        local=dict(pins)
    return vals,sc,groups,warn,list(map(int,inp)),vios(tree),vios(glob),tns,target,local
out={'scope':'directed one-net scratch placement estimate, two arms separately, no route or signoff','arms':{}}
for a,p in E.items():
    dest=R/a
    result={'execution':p,'disposition':'not_scored_incomplete_or_structural_failure'}
    out['arms'][a]=result
    for f,v in p['log_sha256'].items():need(h(dest/f)==v,'exact replay artifact '+f)
    if p['steps'].get('one_report')!='complete':continue
    ks=j(dest/'contract.json')
    need(ks['contraction']=='PASS' and ks['specified_sink_count']==A[a]['sink_count'] and ks['trial_odb']==h(dest/'trial.odb'),'structural closure')
    ov,x,g,w,nb,rt,e,tn,b0,_=read_log(D0/'observed'/f'{a}.log',C[a]['log_sha256'],a,False)
    nv,y,ng,nw,na,nrt,ne,nt,b1,local=read_log(dest/'rc.log',p['log_sha256']['rc.log'],a,True)
    need(set(ov)==set(nv) and set(x)==set(y),'exact analysis checks and endpoint census')
    for k in ov:
        near=L['arms'][a]['new']['paths'][k]
        need(D(str(near['slack']))==ov[k]['slack'],'baseline replay mismatch '+k)
    shifts={k:nv[k]['slack']-ov[k]['slack'] for k in ov}
    common={k:y[k]-x[k] for k in x}
    crossings=sorted(k for k in x if x[k]>=0>y[k])
    worst=min(common,key=lambda k:(common[k],k))
    pinset=set(local)
    local_defects={
      'before':{k:{p:v for p,v in e[k].items() if p in pinset} for k in e},
      'after':{k:{p:v for p,v in ne[k].items() if p in pinset} for k in ne},
    }
    branch_names=set((dest/'verified-target-tree.txt').read_text().splitlines())
    trial_pins={}
    for f in ('base-pins.tsv','trial-pins.tsv'):
        z=set()
        for line in (dest/f).read_text().splitlines():
            i,m,pin,io,kind,net=line.split('\t')
            if net in branch_names:z.add(i+'/'+pin)
        trial_pins['before' if f.startswith('base') else 'after']=z
    branch_counts={l:{k:len(t[k].keys()&trial_pins[l]) for k in t} for l,t in [('before',e),('after',ne)]}
    families=protected+(('history_setup','history_hold') if a=='D1' else ())
    qual={}
    qual['nothing_lost_constraints_fixed']=g==ng and w==nw and not any(nrt.values())
    qual['load_slew_target_output_lower_in_range']=(b1['cap_pF']<b0['cap_pF'] and b1['output_slew_ns']<b0['output_slew_ns'] and
       b1['cap_pF']<=L['NOR2X1_output_max_cap_pF'] and b1['output_slew_ns']<=L['default_max_transition_ns'] and not local_defects['after']['max capacitance'])
    qual['target_slew_local_no_rule_violation']=not local_defects['after']['max slew']
    qual['target_preceding_reported_slew_in_range']=b1['preceding_cell_output_slew_ns']<=L['default_max_transition_ns']
    qual['original_same_QD_and_through_improve_ge_1ns']=all(shifts[k]>=D('1') for k in ('original_same_Q_D_setup','original_through_setup'))
    qual['global_clk_setup_hold_no_regression']=all(shifts[k]>=D('-0.000001') for k in ('setup','hold'))
    qual['no_clock_setup_endpoint_pass_to_fail']=not crossings
    adverse=[k for k in families if shifts[k]<D('-0.001')]
    qual['protected_SRAM_reset_history_no_regression_over_1ps']=not adverse
    result.update(contraction=ks,disposition='PASS_DIAGNOSTIC_ONLY' if all(qual.values()) else 'REJECTED_DIAGNOSTIC',
       gates=qual,failed_gates=sorted(k for k,v in qual.items() if not v),protected_adverse_groups=adverse,
       metrics_ns={k:{'baseline':q(ov[k]['slack']),'trial':q(nv[k]['slack']),'trial_minus_base':q(shifts[k]),
                        'baseline_start':ov[k]['from_'],'baseline_end':ov[k]['to'],
                        'trial_start':nv[k]['from_'],'trial_end':nv[k]['to']} for k in nv},
       local_target_NOR={'before':b0,'after':b1,'rule_violations':local_defects},target_tree_electrical_rule_counts=branch_counts,
       global_rule_pin_counts={l:{k:len(v) for k,v in t.items()} for l,t in [('before',e),('after',ne)]},
       same_pin_endpoint_census=dict(timed=len(x),pass_to_fail=crossings,negative_slack_delta=sum(v<0 for v in common.values()),
                       worst_delta_at=worst,worst_delta_ns=q(common[worst])),
       no_parasitic_coverage_claim=dict(unannotated_before=nb,unannotated_after=na),
       unfiltered_max_delay_TNS_ns=dict(before=q(tn),after=q(nt)))
print(json.dumps(out,indent=2,sort_keys=True))
