#!/usr/bin/env python3
"""Check replay structure, named comparisons, DMA counts and held-out labels."""
import csv
import json
from pathlib import Path
import sys

R=Path(sys.argv[1])
OUT=Path(sys.argv[2]) if len(sys.argv)==3 else None
F=["batch","arm","fc2_accelerator_launches","batches","images","labels_equal_oracle",
   "correct_vs_dataset","preprocess","fc1","activation","fc2","label","total","fc1_dma","fc2_dma","firmware_sha256"]
FW=[
    "a04bd9b3c91f5dae249651929cfa3c748d2d14137e7d7443eab4b265900a71d7",
    "2cdb0fe05d631a7977593af11010e24471bd00116bb93f03990ec54eafaca847",
    "cb87a0990d5242d209dbec2b4d89f695fefed99c0bf0b30a1540fef6f24cad49",
    "b8309d2b5c4ce38e190af29c85615b34b1ef025d70f8c1eb257f9c57c194cc82",
]
def check(ok,what):
    if not ok: raise ValueError(what)
def hash_text(s):
    check(len(s)==64 and all(c in '0123456789abcdef' for c in s),'sha form')
    return s
rows=[]; seen=[]
for p in [R/'report-1.json',R/'report-32.json']:
    if not p.exists(): continue
    k=int(p.stem.split('-')[1]);seen.append(k)
    records=json.loads(p.read_text())
    entries=[(v['name'],v['width'],int(v['base'],16),v['fw_sha256']) for v in records]
    expected=[('original',10,0x3000),('relocated',10,0x3c00),('padded',12,0x3c00),('mixed',10,0x3000)]
    check(entries==[(*v,h) for v,h in zip(expected,FW,strict=True)],'reference variants or bit-exact firmware')
    bsize=list(range(0,1797,k))
    for v in records:
        rr=v['rows'];n=v['width'];name=v['name']
        check([(b['start'],b['m']) for b in rr]==[(i,min(k,1797-i)) for i in bsize], 'batch schedule')
        sums={str(i):0 for i in range(2,7)};d1=d2=j2=0
        for b in rr:
            m=b['m'];cols=(m+7)//8
            for h in ['image_sha256','expected_sha256']: hash_text(b[h])
            check(set(b['phase'])==set(sums) and sum(b['phase'].values())==b['cycles'],'phase accounting')
            for key,num in b['phase'].items(): sums[key]+=num
            c1=48*m+512*cols
            cpu_fc2=(name=='mixed' and m==1)
            c2=0 if cpu_fc2 else (8+n)*m+(96 if n==12 else 112)*cols
            check(b['fc']=={'1':[1,1,c1],'2':[int(not cpu_fc2),int(not cpu_fc2),c2]}, 'SoC DMA count or dispatch')
            d1+=c1;d2+=c2;j2+=int(not cpu_fc2)
        total=sum(sums.values())
        check(v['matching_labels']==sum(x['matching_labels'] for x in rr)==1733,'test labels')
        check(v['images']==sum(x['m'] for x in rr)==1797 and v['cycles']==total and v['fc2']==sums['5'],'report reconciliation')
        rows.append([k,name,j2,len(rr),1797,1797,1733,*sums.values(),total,d1,d2,v['fw_sha256']])
    for paired in zip(*(v['rows'] for v in records),strict=True):
        a,b,c,d=paired
        check(a['expected_sha256']==b['expected_sha256']==d['expected_sha256'],'same exact logical tensors')
        check(a['matching_labels']==b['matching_labels']==c['matching_labels']==d['matching_labels'],'same logical cases')
        check(all(a['phase'][i]==b['phase'][i]==c['phase'][i]==d['phase'][i] for i in ['2','4']),'same preprocessing and activation timing')
        check(b['phase']['3']==c['phase']['3'] and b['phase']['6']+1==c['phase']['6'],'matched code side effects')
check(len(seen)>=1,'no full validation files')
if OUT is not None:
    with OUT.open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(F); w.writerows(rows)
for r in rows: print(*r[:15],sep='\t')

