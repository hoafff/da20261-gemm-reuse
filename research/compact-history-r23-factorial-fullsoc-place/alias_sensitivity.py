#!/usr/bin/env python3
"""Offline sign/alias sensitivity only; no new OpenROAD run or new gate."""
from pathlib import Path
from decimal import Decimal
import json,re,sys
H=Path(__file__).resolve().parent
# Reuse the exact parser of clock censuses/normalized pin names, not simulated metrics.
raw=(H/'reduce.py').read_text().split('entries={};cs={}')[0]
exec(compile(raw,'reduce.py','exec'))
pat=re.compile(r'Q:core\.accum\[(\d+)\]\[(\d+)\]')
def more(a,width,sense,kind):
    g=read(M/a/'netlist.json')['modules']['r4_soc']
    arrays={k:len(v['bits']) for k,v in g['netnames'].items() if re.fullmatch(r'core\.accum\[\d+\]',k)}
    assert len(arrays)==16 and set(arrays.values())=={4*width}
    sc=census(stext(T/a/'rc.log'),sense);known,const=endpoint_struct(a)
    out={}
    for e,slack in sc.items():
        tags=known[e];extra={q:pat.fullmatch(q) for q in tags if pat.fullmatch(q)}
        if kind=='exclude_acc' and extra:continue
        new=tags-extra.keys()
        for q,mt in extra.items():
            ctx,bit=map(int,mt.groups())
            lane,sub=divmod(bit,width)
            assert ctx<16 and lane<4
            if sub<23:new.add(f'Q:accum_role[{ctx}][{lane}][{sub}]')
        out[e]=new
    return ({e:sc[e] for e in out},out,const)
result={}
for kind in ('role_normalized','exclude_acc'):
    xx={}
    for k in ('setup','hold'):
        e=correlate(more('W32on',32,k,kind),more('W23on',23,k,kind))
        tx={q:e[q] for q in ('common','old_timed','new_timed','passed_to_failed','common_regressed','worst_delta')}
        tx['old_unpaired']=len(e['old_timed_unmatched']);tx['new_unpaired']=len(e['new_timed_unmatched'])
        xx[k]=tx
    result[kind]=xx
def areas(arm):
    p=R/arm;r=T/arm
    fixed={l.split('\t')[0] for l in (p/'macros.tsv').read_text().splitlines()}
    assert len(fixed)==9
    g={'std_including_physical_tie':0,'fixed_macro':0}
    for ln in (r/'trial-places.tsv').read_text().splitlines():
        n,master,state,o,*xy=ln.split('\t')
        x,y,i,j=map(int,xy)
        assert i>x and j>y
        g['fixed_macro' if n in fixed else 'std_including_physical_tie']+=(i-x)*(j-y)
    return {q:str(Decimal(v)/1000000) for q,v in g.items()}
result['pre_route_box_area_um2_after_reset_by_kind']={a:areas(a) for a in N}
result['notes']='Width-normalize source accumulator context, lane declaration ordinal and bit within lane; drop high R32 bits not present in R23. Structural role comparison, not LEC. Exclusion preserves all other matched endpoints. Decisions from original preregistered comparisons unchanged; no new physical run.'
print(json.dumps(result,sort_keys=True,indent=2))
