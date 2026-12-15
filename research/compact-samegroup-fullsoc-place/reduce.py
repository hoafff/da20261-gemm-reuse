#!/usr/bin/env python3
"""Reduction of the single bounded legal A/D0/D1 placement-RC experiment."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,itertools,json,re,sys
R,M=(Path(a).resolve() for a in sys.argv[1:3])
T=R/'trial-v2'
N=('A','D0','D1')
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,x):
    if not ok:raise ValueError(x)
def read(p):return json.loads(p.read_text())
need(h(M/'evidence.json')=='5c0c354e16181113142f69673946ab0972851169c61060df86782b27bc98da23','map evidence changed')
j=read(M/'evidence.json')
S={a['arm']:a for a in j['arm_summaries']}
place=read(R/'placed-rows.json')
geo=read(T/'geometry.json')
contr=read(T/'connectivity.json')
def stext(p):
    s=p.read_text()
    need(s.count('TIMING_SCREEN_COMPLETE')==1 and '[ERROR ' not in s and not re.search(r'^Error:',s,re.M),'incomplete '+str(p))
    need(s.count('SRAM_ARCS ')==3 and ' 12.00 ' in s and 'ideal clk' in s,'clock or SRAM arc proof omitted')
    return s
def census(s):
    lines=re.findall(r'(?m)^CENSUS (\S+) ([+-]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)$',s)
    ct=re.search(r'(?m)^CENSUS_ENTRIES (\d+)$',s)
    need(ct and len(lines)==int(ct[1]) and s.count('CENSUS_COMPLETE')==1,'incomplete endpoint capture')
    d=dict((n.replace('\\',''),float(v)) for n,v in lines)
    need(len(d)==len(lines) and 7000<=len(lines)<14000,'timed unique endpoint count')
    return d
labels=('setup','hold','recovery','removal','accQ_accD','regQ_opD','opQ_regD','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
def path_sets(s):
    a,*blocks=re.split(r'(?m)^PATH (\S+)\n',s.split('TREE_NET ',1)[0])
    d={}
    for l,b in zip(blocks[::2],blocks[1::2],strict=True):
        st=re.findall(r'(?m)^Startpoint: (.*)$',b)
        ep=re.findall(r'(?m)^Endpoint: (.*)$',b)
        pg=re.findall(r'(?m)^Path Group: (.*)$',b)
        sl=re.findall(r'(?m)^\s*([+-]?\d+\.\d+)\s+slack \((?:MET|VIOLATED)\)',b)
        need(len(st)==len(ep)==len(pg)==len(sl)==1,'missing or extra '+l)
        need(pg[0]==('asynchronous' if l in ('recovery','removal') else 'clk'),'report group '+l)
        d[l]={'slack_ns':float(sl[0]),'start':st[0],'endpoint':ep[0],'path_group':pg[0]}
    need(set(d)==set(labels) or set(d)==set(labels+('history_setup','history_hold')),'missing timed class')
    return a,d
def electrical(s):
    out={'max slew':{},'max capacitance':{}}
    tag=None
    for line in s.splitlines():
        if line in out:tag=line
        m=re.fullmatch(r'(\S+)\s+([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s+\(VIOLATED\)',line)
        if not m:continue
        n,lim,actual,sl=m.groups()
        need(tag and float(sl)<0,'electrical unscoped')
        rec={'at':n,'limit':float(lim),'actual':float(actual),'slack':float(sl)}
        if n not in out[tag] or float(sl)<out[tag][n]['slack']:out[tag][n]=rec
    return out
def roll(x):
    return {k:{'violation_pin_count':len(v),'worst':min(v.values(),key=lambda c:c['slack']) if v else None}
            for k,v in x.items()}
def endpoint_struct(a):
    q=M/a/'netlist.json'
    need(h(q)==S[a]['netlist_json_sha256'],'canonical mapped graph')
    g=read(q)['modules']['r4_soc'];nn=g['netnames']
    def literal(n,v,i):
        off=v.get('offset',0)+(len(v['bits'])-1-i if v.get('upto',0) else i)
        return n if len(v['bits'])==1 else f'{n}[{off}]'
    alias=defaultdict(set)
    for n,v in nn.items():
        if n.startswith('$') or v.get('hide_name',0) or re.fullmatch(r'(?:_\d+_|inst_\d+)',n):continue
        for i,b in enumerate(v['bits']):
            if isinstance(b,int):alias[b].add('Q:'+literal(n,v,i))
    known={}
    static={}
    for n,c in g['cells'].items():
        if 'DFF' in c['type']:
            p=c['connections'].get('Q')
            need(p and len(p)==1,'sequential clock data mapping')
            known[n+'/D']=alias[p[0]].copy()
        elif c['type'].startswith(('sram22_','sky130_sram_')):
            for k,bits in c['connections'].items():
                if c['port_directions'][k]!='input' or k in ('clk','clk0','clk1'):continue
                for i,b in enumerate(bits):
                    leaf=n+'/'+k+(f'[{i}]' if len(bits)>1 else '')
                    known[leaf]={'SRAM:'+leaf}
                    if isinstance(b,str):static[leaf]=b
    for k,p in g['ports'].items():
        if p['direction']!='output':continue
        for i,b in enumerate(p['bits']):
            leaf=literal(k,p,i)
            known[leaf]={'PORT:'+leaf}
            if isinstance(b,str):static[leaf]=b
    return known,static
def constraint_classes(arm,warnings):
    # Canonicalize only the generated name of the first reset synchronizer FF.
    # Derive from exact mapped net alias + binding, not a guessed equivalence.
    g=read(M/arm/'netlist.json')['modules']['r4_soc']
    first=g['netnames']['rst_sync']['bits']
    raw=g['ports']['sys_rst_n']['bits']
    cand=[n for n,c in g['cells'].items() if c['type']=='DFFRX1' and c['connections'].get('Q')==first]
    need(len(cand)==1,'exact first synchronizer')
    c=g['cells'][cand[0]]['connections']
    need(c['RN']==raw and c['CK']==g['ports']['clk']['bits'] and c['D']==['1'],'constant first synchronizer D')
    return {k:{'count':x['count'],'endpoints':sorted('rst_sync.D(constant 1)' if ep==cand[0]+'/D' else ep
             for ep in x['endpoints'])} for k,x in warnings.items()}
def full(a,p,stage,trees):
    s=stext(p);tidx=s.index('TREE_NET ');gidx=s.index('GLOBAL_RULE_CHECKS')
    prefix,paths=path_sets(s)
    q=T/a/f'{stage}-pins.tsv'
    pins={f'{n}/{b}' for n,_,b,_,_,wire in (l.split('\t') for l in q.read_text().splitlines()) if wire in trees}
    tree_txt=s[tidx:gidx]
    need(set(re.findall(r'(?m)^TREE_NET (.*)$',tree_txt))==set(trees) and
         int(re.search(r'(?m)^TREE_NETS_CHECKED (\d+)$',tree_txt)[1])==len(trees),'physical tree exact')
    local=electrical(tree_txt);glob=electrical(s[gidx:])
    for k in local:need(set(local[k])==set(glob[k])&pins,'local vs full table inconsistent')
    tm=re.findall(r'(?m)^tns ([+-]?\d+\.\d+)$',s)
    # OpenSTA emits padded scalar result; use table-independent decimal if spaces differ.
    if not tm:tm=re.findall(r'(?m)^tns\s+([+-]?\d+\.\d+)$',s)
    need(len(tm)==1,'have one unfiltered TNS')
    qw=re.findall(r'(?m)^Warning: There (?:is|are) (\d+) ([^.\n]+)\.\n((?:  [^\n]*\n)*)',prefix)
    ws={label:{'count':int(n),'endpoints':sorted(x.strip() for x in pins.splitlines())}
         for n,label,pins in qw}
    need(all('no clock' not in k and 'multiple clock' not in k for k in ws),'ambiguous endpoint clock')
    out={'log_sha256':h(p),'paths':paths,'max_delay_tns_unfiltered_ns':float(tm[0]),'uncovered':ws,
         'uncovered_constraint_classes':constraint_classes(a,ws),'report_warnings_raw':re.findall(r'(?m)^Warning: .*$',prefix),'reset_electrical':roll(local),'chip_electrical':roll(glob)}
    if stage=='trial':
        sc=census(s)
        need(abs(min(sc.values())-paths['setup']['slack_ns'])<1e-5,'verify worst clock endpoint slack')
        eff,stat=endpoint_struct(a)
        need(not (set(sc)-set(eff)),'timed other than mapped D/port/macro')
        if a=='D1':
            ff=S[a]['history_state'][0]['inst']
            ep=ff+'/D'
            need(eff[ep]=={'Q:core.ab_group_q'} and
               abs(sc[ep]-paths['history_setup']['slack_ns'])<=1e-5 and paths['history_setup']['endpoint'].startswith(ff+' '),
               'raw history proof and direct scheduler slack')
        else:need('history_setup' not in paths,'unexpected history')
        return out,(sc,{k:eff[k] for k in sc},stat)
    return out,None
def correlate(uv,vv):
    x,X,_=uv;y,Y,_=vv
    ax=defaultdict(set);by=defaultdict(set)
    for p,ns in X.items():
        for n in ns:ax[n].add(p)
    for p,ns in Y.items():
        for n in ns:by[n].add(p)
    f=defaultdict(set);g=defaultdict(set)
    for n in ax.keys()&by.keys():
        if len(ax[n])==len(by[n])==1:
            i=next(iter(ax[n]));j=next(iter(by[n]));f[i].add(j);g[j].add(i)
    pairs={a:next(iter(b)) for a,b in f.items() if len(b)==1 and len(g[next(iter(b))])==1}
    def rec(i,j):
        return {'before_pin':i,'after_pin':j,'names':sorted(X[i]&Y[j]),'before_ns':x[i],'after_ns':y[j],
                'delta_ns':round(y[j]-x[i],8)}
    pv=[rec(i,j) for i,j in pairs.items()]
    cros=sorted((p for p in pv if p['before_ns']>=0 and p['after_ns']<0),key=lambda z:(z['after_ns'],z['after_pin']))
    return {'common':len(pairs),'old_timed':len(x),'new_timed':len(y),
            'old_timed_unmatched':[dict(pin=k,names=sorted(X[k]),slack_ns=x[k]) for k in sorted(set(x)-pairs.keys())],
            'new_timed_unmatched':[dict(pin=k,names=sorted(Y[k]),slack_ns=y[k]) for k in sorted(set(y)-set(pairs.values()))],
            'passed_to_failed':len(cros),'passed_to_failed_worst_10':cros[:10],
            'common_regressed':sum(z['delta_ns']<0 for z in pv),
            'worst_delta':min(pv,key=lambda z:(z['delta_ns'],z['after_pin']))}
entries={};cs={}
for a in N:
    q=T/a
    ini,_=full(a,R/f'base-{a}-rc.log','base',['rst_n'])
    fin,cs[a]=full(a,q/'rc.log','trial',(q/'verified-tree.txt').read_text().splitlines())
    need(ini['uncovered_constraint_classes']==fin['uncovered_constraint_classes'],'same boundary inventory before and after '+a)
    geometry=geo[a]
    evidence=contr[a]
    need(evidence['netlist_contraction']=='PASS' and evidence['replaced']==0 and evidence['max_pin_fanout']<=32 and
         int(evidence['extra_buffer_count'])+int(place[a]['legal_stdcells'])==geometry['legalized_standard_cells_incl_ties_and_buffers'],
         'accepted only structurally legal treatment')
    delta={k:round(fin['paths'][k]['slack_ns']-ini['paths'][k]['slack_ns'],6) for k in ini['paths']}
    entries[a]={'before':ini,'after':fin,'placement':place[a],'trial_rows':geometry,'contraction':evidence,'delta_after_minus_before_ns':delta}
def compare(a,b):
    x=entries[a]['after'];y=entries[b]['after']
    s=correlate(cs[a],cs[b])
    dh={k:round(y['paths'][k]['slack_ns']-x['paths'][k]['slack_ns'],6) for k in labels}
    s['history_replacement_only_unmatched']=(not s['old_timed_unmatched'] and len(s['new_timed_unmatched'])==1 and
        s['new_timed_unmatched'][0]['names']==['Q:core.ab_group_q'])
    z=dict(setup_wns=dh['setup']>=-.100,uncovered_manifest=(x['uncovered_constraint_classes']==y['uncovered_constraint_classes']),
       no_proven_new_common_setup_fail=(s['passed_to_failed']==0),complete_common_alias_match_except_history=s['history_replacement_only_unmatched'],
       history_setup_nonnegative=y['paths']['history_setup']['slack_ns']>=0,
       after_reset_rules_clear=all(all(v['violation_pin_count']==0 for v in row['after']['reset_electrical'].values()) for row in (entries[a],entries[b])))
    return dict(common_setup=s,delta_ns=dh,criteria=z,criteria_all_pass=all(z.values()))
csum={}
for a in N:
    x=entries[a]
    csum[a]={'core_clock_groups_nonnegative':all(x['after']['paths'][k]['slack_ns']>=0 for k in ('setup','hold','recovery','removal')),
        'complete_boundary':not bool(x['after']['uncovered']),
        'clear_reset_tree':all(v['violation_pin_count']==0 for v in x['after']['reset_electrical'].values())}
p={'stage':'legally placed reset-only mixed view RC diagnostic only, ideal clock, no route/CTS/IR, no physical closure',
   'arms':entries,'D1_vs_D0':compare('D0','D1'),'D1_vs_A':compare('A','D1'),'pass_aligned_absolute':csum}
print(json.dumps(p,indent=2,sort_keys=True))
