#!/usr/bin/env python3
"""Independent LEF-site/row and no-overlap verifier for legalized snapshots."""
from pathlib import Path
import sys,json,re,collections,hashlib
R=Path(sys.argv[1])
SITE=(460,4140) # verified CoreSite in the exact tech LEF, 1000 DBU/um
def need(ok,x):
    if not ok:raise ValueError(x)
def h(path):return hashlib.sha256(path.read_bytes()).hexdigest()
out={}
for arm in ('W32on','W23off','W23on'):
    p=R/arm
    rows_by_y=collections.defaultdict(list)
    for row in (p/'rows.tsv').read_text().splitlines():
        _,*s,orient=row.split('\t')
        x0,y0,x1,y1=map(int,s)
        need(y1-y0==SITE[1] and (x1-x0)%SITE[0]==0,'row grid')
        rows_by_y[y0].append((x0,x1,orient))
    fixed=(p/'macros.tsv').read_text().splitlines()
    expect=5   # output positional columns below
    handles=collections.defaultdict(list); placed=0; tie=0; nmacro=0
    for r in (p/'instances.tsv').read_text().splitlines():
        name,master,kind,status,orientation,*s=r.split('\t')
        x0,y0,x1,y1=map(int,s)
        if kind=='BLOCK':
            nmacro+=1
            need(status=='LOCKED' and '\t'.join((name,master,orientation,*s,'LOCKED')) in fixed,'macro moved')
            continue
        need(kind.startswith('CORE') and status=='PLACED','non-placer cell '+name)
        need(y1-y0==SITE[1] and (x1-x0)%SITE[0]==0,'single-height explicit scope')
        row_matches=[z for z in rows_by_y[y0] if z[0]<=x0 and x1<=z[1] and (x0-z[0])%SITE[0]==0]
        need(len(row_matches)==1,'not on legal row sites '+name)
        # Symmetry about Y permits MY/R180 row mirrors without changing the rail orientation.
        supported={'R0':{'R0','MY'},'MX':{'MX','R180'}}
        need(row_matches[0][2] in supported and orientation in supported[row_matches[0][2]],'incompatible row rail orientation')
        handles[y0].append((x0,x1))
        placed+=1
        if master in ('TIEHI','TIELO'):tie+=1
    need(nmacro==9 and tie>=2,'tie/macro check')
    for y,r in handles.items():
        s=sorted(r)
        need(all(a[1]<=b[0] for a,b in zip(s,s[1:])),'cell-site overlap at row '+str(y))
    t=(p/'place-only.tcl.log').read_text()
    def take(pat):
        r=re.findall(pat,t,re.M)
        need(len(r)==1,'expected single metric '+pat)
        return float(r[0])
    note={
        'mapped_cells':placed-tie,'physical_ties':tie,'legal_stdcells':placed,
        'used_y_rows':len(handles),'fixed_macros':nmacro,
        'global_placer_density_overflow_not_routing':take(r'^\[NesterovSolve\] Finished with Overflow:\s+([0-9.]+)'),
        'legal_hpwl_um':take(r'^legalized HPWL\s+([0-9.]+)\s+u'),
        'pre_legal_hpwl_um':take(r'^original HPWL\s+([0-9.]+)\s+u'),
        'dpl_max_displacement_um':take(r'^max displacement\s+([0-9.]+)\s+u'),
        'reset_iterms_including_driver':int(take(r'^CHECK rst_n_net_ITerms_after\s+([0-9.]+)')),
        'floorplan_odb_sha256':h(p/'floorplan.odb'),'placed_odb_sha256':h(p/'placed.odb'),
        'placed_def_sha256':h(p/'placed.def'),'positions_sha256':h(p/'instances.tsv')}
    out[arm]=note
need([out[x]['mapped_cells'] for x in ('W32on','W23off','W23on')]==[56211,52244,52715],'exact A/D0/D1 map sizes')
print(json.dumps(out,sort_keys=True,indent=2))

