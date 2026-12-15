#!/usr/bin/env python3
"""Reduction of the single bounded legal A/D0/D1 placement-RC experiment."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,itertools,json,re,sys
R,M=(Path(a).resolve() for a in sys.argv[1:3])
T=R/'trial-v2'
N=('W32on','W23off','W23on')
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,x):
    if not ok:raise ValueError(x)
def read(p):return json.loads(p.read_text())
need(h(M/'evidence.json')=='8cf73c5b81c9885c3c319fb9bba501bf24b2a5c0c6563b1de7820fa52244019d','map evidence changed')
j=read(M/'evidence.json')
S={a['arm']:a for a in j['arm_summaries'] if a['arm'] in N}
place=read(R/'placed-rows.json')
geo=read(T/'geometry.json')
contr=read(T/'connectivity.json')
def stext(p):
    s=p.read_text()
    need(s.count('TIMING_SCREEN_COMPLETE')==1 and '[ERROR ' not in s and not re.search(r'^Error:',s,re.M),'incomplete '+str(p))
    need(s.count('SRAM_ARCS ')==3 and ' 12.00 ' in s and 'ideal clk' in s,'clock or SRAM arc proof omitted')
    return s
def census(s,kind):
    K=kind.upper()
    lines=re.findall(rf'(?m)^CENSUS_{K} (\S+) ([+-]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)$',s)
    ct=re.search(rf'(?m)^CENSUS_{K}_ENTRIES (\d+)$',s)
    need(ct and len(lines)==int(ct[1]) and s.count(f'CENSUS_{K}_COMPLETE')==1,'incomplete endpoint capture '+kind)
    d=dict((n.replace('\\',''),float(v)) for n,v in lines)
    need(len(d)==len(lines) and 7000<=len(lines)<14000,'timed unique endpoint count '+kind)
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
    rc_unannot=re.search(r'(?m)^Found (\d+) unannotated drivers\.$',prefix)
    rc_part=re.search(r'(?m)^Found (\d+) partially unannotated drivers\.$',prefix)
    need(rc_unannot is not None and rc_part is not None,'exact RC annotation diagnostics')
    out={'rc_annotation_report':{'unannotated_drivers':int(rc_unannot[1]),'partially_unannotated_drivers':int(rc_part[1])},
         'log_sha256':h(p),'paths':paths,'max_delay_tns_unfiltered_ns':float(tm[0]),'uncovered':ws,
         'uncovered_constraint_classes':constraint_classes(a,ws),'report_warnings_raw':re.findall(r'(?m)^Warning: .*$',prefix),'reset_electrical':roll(local),'chip_electrical':roll(glob)}
    if stage=='trial':
        eff,stat=endpoint_struct(a)
        sides={}
        for k in ('setup','hold'):
            sc=census(s,k)
            need(abs(min(sc.values())-paths[k]['slack_ns'])<1e-5,'verify worst clock '+k+' endpoint slack')
            need(not (set(sc)-set(eff)),'timed other than mapped D/port/macro '+k)
            if a.endswith('on'):
                ff=S[a]['history_state'][0]['inst']
                ep=ff+'/D'
                need(eff[ep]=={'Q:core.ab_group_q'} and abs(sc[ep]-paths['history_'+k]['slack_ns'])<=1e-5
                    and paths['history_'+k]['endpoint'].startswith(ff+' '),'raw history '+k+' pin and slack')
            else:need('history_'+k not in paths,'unexpected history')
            sides[k]=(sc,{kk:eff[kk] for kk in sc},stat)
        return out,sides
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
    c={k:correlate(cs[a][k],cs[b][k]) for k in ('setup','hold')}
    for k,v in c.items():
        v['new_unpaired_negative']=[q for q in v['new_timed_unmatched'] if q['slack_ns']<0]
        v['old_unpaired_count']=len(v['old_timed_unmatched'])
        v['new_unpaired_count']=len(v['new_timed_unmatched'])
        need(v['common']>0,'resolved pairs missing '+k)
    dh={k:round(y['paths'][k]['slack_ns']-x['paths'][k]['slack_ns'],6) for k in labels}
    sn=('regQ_opD','opQ_regD','regQ_p0D','p0Q_regD','regQ_p1D','p1Q_regD')
    g=dict(unchanged_uncovered_classes=(x['uncovered_constraint_classes']==y['uncovered_constraint_classes']),
       all_resolved_common_setup_hold_no_passing_to_failing=all(q['passed_to_failed']==0 for q in c.values()),
       no_unresolved_new_negative_endpoint=not any(q['new_unpaired_negative'] for q in c.values()),
       global_setup_hold_within_minus_point_one_ns=min(dh['setup'],dh['hold'])>=-.100,
       all_matched_sram_groups_within_minus_point_one_ns=all(dh[k]>=-.100 for k in sn),
       history_setup_hold_nonnegative=all(z['paths']['history_'+kk]['slack_ns']>=0 for z in (x,y)
          if 'history_setup' in z['paths'] for kk in ('setup','hold')),
       after_reset_tree_rule_clear=all(all(t['violation_pin_count']==0 for t in entries[z]['after']['reset_electrical'].values()) for z in (a,b)))
    return dict(census=c,after_delta_ns=dh,criteria=g,accept_relative=all(g.values()),
          most_negative_sram_delta_keys=sorted(k for k in sn if dh[k]<-.100),
          named_history_paths={k:entries[k]['after']['paths']['history_setup'] for k in (a,b) if 'history_setup' in entries[k]['after']['paths']})
absolute={a:{'all_four_clock_and_reset_slacks_nonnegative':all(entries[a]['after']['paths'][k]['slack_ns']>=0 for k in ('setup','hold','recovery','removal')),
             'has_uncovered_or_unsupported_boundary':bool(entries[a]['after']['uncovered_constraint_classes'])}
          for a in N}
out=dict(stage='one matched reset-only legal placement estimated RC screen, not timing closure, CTS or routing',
        arms=entries,absolute=absolute,
        W23on_vs_W32on=compare('W32on','W23on'),W23on_vs_W23off=compare('W23off','W23on'))
print(json.dumps(out,indent=2,sort_keys=True))
