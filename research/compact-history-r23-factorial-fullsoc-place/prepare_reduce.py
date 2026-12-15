#!/usr/bin/env python3
from pathlib import Path
from hashlib import sha256
import sys
p=Path(sys.argv[1]);q=Path(sys.argv[2])
raw=p.read_bytes();assert sha256(raw).hexdigest()=='ab2b74cf4302c7440ee19dac2e8865ff1add493b29383430dcd7fb80d04df124'
s=raw.decode()
def r(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b)
r("N=('A','D0','D1')","N=('W32on','W23off','W23on')")
r('5c0c354e16181113142f69673946ab0972851169c61060df86782b27bc98da23',
  '8cf73c5b81c9885c3c319fb9bba501bf24b2a5c0c6563b1de7820fa52244019d')
r("S={a['arm']:a for a in j['arm_summaries']}","S={a['arm']:a for a in j['arm_summaries'] if a['arm'] in N}")
a=s.index('def census(s):');b=s.index('labels=',a)
s=s[:a]+'''def census(s,kind):
    K=kind.upper()
    lines=re.findall(rf'(?m)^CENSUS_{K} (\\S+) ([+-]?\\d+(?:\\.\\d+)?(?:[Ee][+-]?\\d+)?)$',s)
    ct=re.search(rf'(?m)^CENSUS_{K}_ENTRIES (\\d+)$',s)
    need(ct and len(lines)==int(ct[1]) and s.count(f'CENSUS_{K}_COMPLETE')==1,'incomplete endpoint capture '+kind)
    d=dict((n.replace('\\\\',''),float(v)) for n,v in lines)
    need(len(d)==len(lines) and 7000<=len(lines)<14000,'timed unique endpoint count '+kind)
    return d
'''+s[b:]
a=s.index("    if stage=='trial':");b=s.index('def correlate',a)
s=s[:a]+'''    if stage=='trial':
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
'''+s[b:]
a=s.index('def compare(a,b):')
s=s[:a]+'''def compare(a,b):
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
'''
with q.open('x') as f:f.write(s)
