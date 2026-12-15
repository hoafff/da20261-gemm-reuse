#!/usr/bin/env python3
"""Prove connectivity equality after contracting only inserted Liberty noninverting reset buffers."""
from pathlib import Path
from collections import defaultdict,Counter
import json,sys,hashlib,re

D=Path(sys.argv[1]);lib=Path(sys.argv[2]);pair_place=Path(sys.argv[3])
notion=lib.read_text()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
need(sha(lib)=='fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42','exact Liberty')
p=pair_place/'sealed-contract.json'
lock=json.loads(p.read_text())
need([lock[a]['reset_sinks'] for a in ('W32on','W23off','W23on')]==[3018,2996,2998],'locked mapped original sink counts')
cfg={a:(lock[a]['placed_odb_sha256'],lock[a]['reset_sinks']) for a in ('W32on','W23off','W23on')}
# Accept only explicit single-input noninverting BUF cells with output Y=A.
cand=('BUFX2','BUFX4','BUFX8','BUFX16','CLKBUFX2','CLKBUFX4','CLKBUFX8')
buf_caps={}
for cell in cand:
    m=re.search(r'(?ms)^  cell \('+cell+r'\) \{\n(.*?)(?=^  cell|\Z)',notion)
    if not m:continue
    text=m[1]
    old=re.search(r'(?ms)^    pin \(Y\) \{\n.*?^      function : "([^"]+)";',text)
    if old and old[1]=='A' and re.search(r'(?m)^    pin \(A\)',text):
        buf_caps[cell]=float(re.search(r'(?m)^\s*area : ([.0-9]+);',text)[1])
def read(p):
    q=p.read_text().splitlines()
    d={}
    for l in q:
        n,m,p,direction,sig,net=l.split('\t')
        k=(n,p)
        need(k not in d,'unique pin')
        d[k]=(m,direction,sig,net)
    return d
def pos(p):
    return {k:tuple(v) for k,*v in (l.split('\t') for l in p.read_text().splitlines())}
out={}
for arm,(pin,fanout) in cfg.items():
    root=D/arm
    need(sha(pair_place/arm/'placed.odb')==pin,'baseline placement')
    before=read(root/'base-pins.tsv'); after=read(root/'trial-pins.tsv')
    basepos=pos(root/'base-places.tsv');trialpos=pos(root/'trial-places.tsv')
    need((root/'base-ports.tsv').read_bytes()==(root/'trial-ports.tsv').read_bytes(),'port mapping/geometry changed')
    need(set(before)<=set(after) and set(basepos)<=set(trialpos),'existing pins/instances deleted')
    need(all(before[k][:3]==after[k][:3] for k in before),'existing cell master/pin semantics changed')
    macro={line.split('\t')[0] for line in (pair_place/arm/'macros.tsv').read_text().splitlines()}
    need(len(macro)==9 and all(basepos[n]==trialpos[n] for n in macro),'macro moved')
    for n,row in basepos.items():
        if n not in macro:need(trialpos[n][1]=='PLACED','old cell no longer legal')
    new=set(trialpos)-set(basepos)
    need(1<=len(new)<=256,'buffer budget')
    old_inputs={k for k,(m,o,s,v) in before.items() if v=='rst_n' and o=='INPUT'}
    old_outputs={k for k,(m,o,s,v) in before.items() if v=='rst_n' and o=='OUTPUT'}
    need(len(old_inputs)==fanout and len(old_outputs)==1,'expected root pitch')
    source=next(iter(old_outputs))
    need(before[source][0]=='DFFRX1' and source[1]=='Q' and after[source][-1]=='rst_n','original synchronizer driver retained')
    maps={};iports={}
    for n in new:
        k=trialpos[n][0]
        need(k in buf_caps,'not an allowed noninverting BUF '+k)
        a=after[n,'A'];y=after[n,'Y']
        need(a[1]=='INPUT' and y[1]=='OUTPUT' and a[3] not in (y[3],'NULL') and
             y[3] not in ('rst_n','NULL'),'buffer i/o topology')
        need(y[3] not in maps,'two new drivers')
        maps[y[3]]=a[3]
        iports[n]=a[3]
    tree={'rst_n',*maps.keys()}
    depths={}
    for start in maps.keys():
        seen=set()
        cur=start
        while cur!='rst_n':
            need(cur in maps and cur not in seen,'cycle or detached buffer')
            seen.add(cur)
            cur=maps[cur]
        depths[start]=len(seen)
    touched={k for k in before if before[k][-1]!=after[k][-1]}
    need(touched<=old_inputs,'non-reset connectivity changed')
    need(all(after[k][-1] in tree for k in old_inputs),'original reset sink lost')
    need(all(k==source or k in old_inputs for k in before if after[k][-1] in tree),'new non-reset sink')
    need(not any(after[k][1]=='OUTPUT' and k!=source for k in before if after[k][-1] in tree),'existing unrelated driver')
    netloads=Counter(after[k][-1] for k in old_inputs)
    netloads.update(iports.values())
    need(set(netloads)==tree and all(n>0 for n in netloads.values()),'dead inserted branch')
    for p in set(after)-set(before):
        need(p[0] in new and (p[1] in ('A','Y') or after[p][-1]=='NULL'),'unexpected pin on inserted buffer')
    pg=[p for p in set(after)-set(before) if after[p][2] in ('POWER','GROUND')]
    need(all(after[p][-1]=='NULL' for p in pg),'PG intent changed')
    need(max(netloads.values())<=32,'post-reset fanout bound failed; no timing credit')
    bytype=Counter(trialpos[n][0] for n in new)
    classloads=Counter(before[p][2] for p in old_inputs)
    moves=sum(trialpos[n][3:]!=basepos[n][3:] for n in basepos)
    flips=sum(trialpos[n][2]!=basepos[n][2] for n in basepos)
    out[arm]=dict(base_odb=pin,trial_odb=sha(root/'trial.odb'),replaced=0,extra_buffer_count=len(new),
                  buffer_type_counts=bytype,buffer_liberty_area_um2=sum(buf_caps[n]*k for n,k in bytype.items()),
                  tree_nets=len(tree),root_pin=source,reset_sinks=len(old_inputs),reset_signals=classloads,
                  original_sink_pins_rewired=len(touched),max_pin_fanout=max(netloads.values()),root_fanout=netloads['rst_n'],
                  maximum_buffer_depth=max(depths.values()),existing_bboxes_changed=moves,existing_orientations_changed=flips,netlist_contraction='PASS')
    (root/'verified-tree.txt').write_text('\n'.join(sorted(tree))+'\n')
print(json.dumps(out,indent=2,sort_keys=True))

