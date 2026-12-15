#!/usr/bin/env python3
"""Check parity only on live transactions and independently compute every lane prefix."""
from collections import Counter
from functools import reduce
from hashlib import sha256
import json,operator,re,struct,sys,zlib
from pathlib import Path
J={'pos':(1,1,128),'neg':(1,1,128),'mixed':(3,5,128),'odd':(7,16,73),'wide':(16,25,65)}
RUNS={'reboot':('pos','neg','odd'),'mixed':('mixed',),'wide':('wide',)}
F='t state panel chunk kb rm rn kg hand pop fin re addr rsp rspaddr issue commit dma we byte data keep'.split()
A,B,C=0x1000,0x2000,0x3000
ROOT=Path(sys.argv[1])
def need(ok,what):
    if not ok: raise ValueError(what)
def h(b): return sha256(b).hexdigest()
def sx(v): return v if v<128 else v-256
def sections(lines,prefix):
    out=[]
    for l in lines:
        if l.startswith(prefix): out.append([])
        need(out,'stray sample before launch')
        out[-1].append(l)
    return out

def check(name,trace,events,pin):
    m,n,k=J[name]
    fixture=ROOT/'images'/name
    img=(fixture/'demo0.bin').read_bytes()
    need(len(img)==16384 and img[C:C+4*m*n]==b'\xcc'*(4*m*n),'fixture')
    frame0=struct.pack('<4097I',*(int(x,16) for x in (fixture/'demo0.mem').read_text().splitlines()))
    need(frame0==img+struct.pack('<I',zlib.crc32(img)),'image/frame')
    aa=[sx(v) for v in img[A:A+m*k]];bb=[sx(v) for v in img[B:B+k*n]]
    def elt(i,j,t):return aa[i*k+t]*bb[t*n+j] if i<m and j<n else 0
    exp_c={C+4*(i*n+j):sum(elt(i,j,t) for t in range(k)) for i in range(m) for j in range(n)}
    sxr=reduce(operator.xor,(v&0xffffffff for v in exp_c.values()),0)
    need(len(pin)==65 and int(pin[:32][::-1],2)==0 and int(pin[32:64][::-1],2)==sxr and pin[-1]=='1','pin packet')
    start,*tr,done,ex=trace
    launch=int(re.fullmatch(r'START (\d+)',start)[1])
    done_e,span=map(int,re.fullmatch(r'COMPLETE (\d+) (\d+)',done).groups())
    exit_=int(re.fullmatch(r'EXIT (\d+)',ex)[1])
    need(launch+len(tr)==done_e and len(tr)==span and done_e<exit_,'job boundary')
    found_c={};active=[];phase_counts=Counter(); phase_issue_t=[];phase_commit_t=[]
    for t,line in enumerate(tr):
        row=dict(zip(F,(int(x,16 if v in ('addr','rspaddr','byte','data','keep') else 10)
                        for v,x in zip(F,line.split(),strict=True)),strict=True))
        need(row['t']==t,'cycle identity')
        phase_counts[row['state']]+=1
        if row['issue']:phase_issue_t.append(t)
        if row['commit']:phase_commit_t.append(t)
        if row['dma'] and row['we']:
            a=row['byte'];d=row['data']
            need(a not in found_c and a in exp_c and exp_c[a]&0xffffffff==d,'C physical write')
            found_c[a]=d
        active.append(tuple(row[v] for v in F[:12])+
                      (row['addr'] if row['re'] else None,row['rspaddr'] if row['rsp'] else None,
                       row['issue'],row['commit'],row['byte'] if row['dma'] else None,
                       row['data'] if row['dma'] and row['we'] else None,row['keep'] if row['hand'] else None))
    need(found_c=={a:v&0xffffffff for a,v in exp_c.items()},'complete C physical writes')
    eis=[];ecs=[];out=[];hold_not_ready=0;held=None
    for l in events[1:-1]:
        typ,*s=l.split()
        if typ=='OUT':
            t,ready,last,mask,data=[int(a,16 if j>=3 else 10) for j,a in enumerate(s)]
            need(ready in (0,1) and last in (0,1) and mask==15,'output accepted/held mask')
            pack=(last,mask,data)
            if held is not None: need(t==held[0]+1 and pack==held[1],'held packet/cycle')
            held=None if ready else (t,pack)
            if ready:out.append(pack)
            else:hold_not_ready+=1
        elif typ=='ISSUE':
            record=list(map(int,s));need(len(record)==5,'issue fields');eis.append(record)
        elif typ=='COMMIT':
            record=list(map(int,s));need(len(record)==13,'commit fields');ecs.append(record)
        else:raise ValueError(typ)
    need(events[0]=='START' and events[-1]==f'COMPLETE held={hold_not_ready}' and held is None,'output finalized')
    offset={r[0]-t for r,t in zip(eis,phase_issue_t,strict=True)} | {r[0]-t for r,t in zip(ecs,phase_commit_t,strict=True)}
    need(len(offset)==1 and next(iter(offset)) in (-1,0,1),'passive monitor edge-account alignment')
    offset=next(iter(offset))
    out_expect=[]; tag_expect=[]; expected_prefix=[];expected_deltas=[]
    for i0 in range(0,m,8):
        rm=min(8,m-i0)
        for j0 in range(0,n,8):
            rn=min(8,n-j0)
            panel=i0//8*((n+7)//8)+j0//8
            for t0 in range(0,k,64):
                rk=min(64,k-t0)
                for kb in range(0,rk,4):
                    kg=min(4,rk-kb)
                    for ci in range((rm+1)//2):
                        for cj in range((rn+1)//2):
                            ctx=ci*4+cj
                            coords=[(2*ci+di,2*cj+dj) for di,dj in ((0,0),(0,1),(1,0),(1,1))]
                            tag_expect.append((panel,t0//64,kb,ctx))
                            expected_deltas.append([sum(elt(i0+ii,j0+jj,t) for t in range(t0+kb,t0+kb+kg))
                                                    if ii<rm and jj<rn else 0 for ii,jj in coords])
                            expected_prefix.append([sum(elt(i0+ii,j0+jj,t) for t in range(t0+kb+kg))
                                                    if ii<rm and jj<rn else 0 for ii,jj in coords])
            for i in range(i0,i0+rm):
                for j in range(j0,j0+rn):
                    out_expect.append((int(i==m-1 and j==n-1),15,exp_c[C+4*(i*n+j)]&0xffffffff))
    need(out==out_expect,'ordered native C, keep and last')
    need([tuple(r[1:5]) for r in eis]==tag_expect and [tuple(r[1:5]) for r in ecs]==tag_expect,'context tags')
    need(all(c[0]==i[0]+2 for i,c in zip(eis,ecs,strict=True)), 'issue to commit latency')
    need([r[5:9] for r in ecs]==expected_deltas,'all signed dot inputs')
    need([r[9:13] for r in ecs]==expected_prefix,'all mathematical prefixes')
    bounds=[x for v in expected_prefix for x in v]
    summary=dict(case=name,shape=[m,n,k],cycles=span,issues=len(eis),commits=len(ecs),
                 lane_prefixes=4*len(ecs),prefix_min=min(bounds),prefix_max=max(bounds),
                 native_c=len(out),dma_c=len(found_c),held_edges=hold_not_ready,
                 output=pin,prefix_event_cycle_index_offset=offset,frame_sha256=h(frame0))
    return summary,active

summaries={}
for run,shapes in RUNS.items():
    partial={}
    for pol in ('dual','shared'):
        p=ROOT/pol/run
        stage=sections((p/'phase.trace').read_text().splitlines(),'START ')
        events=sections((p/'events.trace').read_text().splitlines(),'START')
        log=(p/'run.log').read_text()
        pins=re.findall(r'^PIN_BITS ([01]{65})$',log,re.M)
        need(len(stage)==len(events)==len(pins)==len(shapes),'expected boot count')
        need(re.findall(r'^PASS_FRAME (\d+)$',log,re.M)==list(map(str,range(len(shapes)))),'same-DUT frame order')
        partial[pol]=[check(name,t,e,u) for name,t,e,u in zip(shapes,stage,events,pins,strict=True)]
    need(partial['dual']==partial['shared'],'paired parity in phase, valid P0, event and control')
    b=ROOT/'dual'/run/'events.trace'
    c=ROOT/'shared'/run/'events.trace'
    need(b.read_bytes()==c.read_bytes(),'bit-exact emitted event records')
    event_hash=h(b.read_bytes())
    for s,a in partial['dual']:
        s['batch']=run
        s['batch_events_sha256']=event_hash
        s['qualified_phase_sha256']=h(repr(a).encode())
        summaries[s['case']]=s
        print(json.dumps(s,sort_keys=True,separators=(',',':')))

need(summaries['pos']['prefix_max']==2**21,'positive K128 endpoint')
need(summaries['neg']['prefix_min']==-128*128*127,'negative K128 endpoint')
need(summaries['pos']['prefix_max']>2**21-1 and summaries['neg']['prefix_min']>=-(2**21),'22-bit cannot store positive exact endpoint')
need(sum(v['held_edges'] for v in summaries.values())>0,'at least one natural backpressure instance')
print("PASS 5 nominal jobs per arm; same-DUT reboot pos→neg→odd; exact context, C and signed per-lane prefixes.", file=sys.stderr)

