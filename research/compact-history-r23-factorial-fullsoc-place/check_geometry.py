#!/usr/bin/env python3
from pathlib import Path
import itertools,json,re,sys
R=Path(sys.argv[1]); placed=sys.argv[2]=='--placed'
arms=('W32on','W23off','W23on')
def need(x,why):
    if not x:raise ValueError(why)
def read(f,n):
    a=[l.split('\t') for l in f.read_text().splitlines()]
    need(a and all(len(x)==n for x in a),'bad geometry fields '+f.name)
    return a
def overlap(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
def inside(a,b):
    return a[0]>=b[0] and a[1]>=b[1] and a[2]<=b[2] and a[3]<=b[3] and a[2]>a[0] and a[3]>a[1]
def hbox(a):return (a[0]-10000,a[1]-10000,a[2]+10000,a[3]+10000)
def bxy(row):return tuple(map(int,row))
def area(a):return (a[2]-a[0])*(a[3]-a[1])
patterns={}
result={}
for a in arms:
    p=R/a
    q=(p/'floor.tcl.log').read_text()
    core=bxy(re.search(r'^CHECK CORE (\d+) (\d+) (\d+) (\d+)$',q,re.M).groups())
    die=bxy(re.search(r'^CHECK DIE (\d+) (\d+) (\d+) (\d+)$',q,re.M).groups())
    need(die==(0,0,3000000,1550000) and inside(core,die),'die/core provenance')
    need(all(x>=30000 for x in (core[0],core[1],die[2]-core[2],die[3]-core[3])),'margin <30um')
    macros=read(p/'macros.tsv',8)
    pins=read(p/'macro-pins.tsv',5)
    rows=read(p/'rows.tsv',6)
    ports=read(p/'ports.tsv',6)
    need(len(macros)==9 and len(pins)==1081 and len(ports)==3,'geometry inventories')
    need(len({(x[0],x[2]) for x in pins})==1081 and all(int(x[4])>0 for x in pins),'pin shapes')
    boxes={}
    halo={}
    banks=set()
    for name,master,orientation,*raw,status in macros:
        xy=bxy(raw)
        need(status=='LOCKED' and inside(hbox(xy),core),'macro halo outside core')
        if master=='sram22_128x32m4w8':
            exp=(68000,676130,68000+416760,676130+224320)
            need(orientation=='R0' and xy==exp,'operand box/orientation')
        elif master=='sky130_sram_2kbyte_1rw1r_32x512_8':
            i=int(re.search(r'banks\[(\d+)\]',name.replace('\\',''))[1])
            need(i not in banks and i<8,'bank identity')
            banks.add(i)
            x=(64+728*(i%4))*1000;y=(76 if i<4 else 1044)*1000
            need(orientation==('MX' if i<4 else 'R0') and xy==(x,y,x+683100,y+416540),'system box/orientation')
        else:raise ValueError('unexpected macro')
        boxes[name]=(xy,orientation)
        halo[name]=hbox(xy)
    need(banks==set(range(8)) and all(not overlap(x,y) for x,y in itertools.combinations(halo.values(),2)),'macro halo overlap')
    rows_area=0
    for _,*raw,o in rows:
        xy=bxy(raw)
        need(inside(xy,core) and not any(overlap(xy,x) for x in halo.values()),'row/halo geometry')
        rows_area+=area(xy)
    pin_boxes={}
    for name,layer,*raw in ports:
        xy=bxy(raw)
        need(inside(xy,die) and layer=='met3','trial signal port geometry')
        need((name=='irq_gemm' and xy[2]==die[2]) or (name in ('clk','sys_rst_n') and xy[0]==die[0]),'expected boundary')
        pin_boxes[name]=xy
    if not placed:
        patterns[a]=(sorted(macros),sorted(pins),sorted(rows),sorted(ports),core,die)
    data=dict(core_dbu=core,die_dbu=die,macro_count=9,macro_signal_pins=1063,macro_pg_no_grid_pins=18,rows_count=len(rows),row_area_um2=rows_area/1e6)
    if placed:
        n=0; nmacro=0
        for name,master,kind,status,o,*raw in read(p/'instances.tsv',9):
            xy=bxy(raw)
            if kind=='BLOCK':
                need((xy,o)==boxes[name] and status=='LOCKED','fixed macro moved')
                nmacro+=1
            else:
                need(status=='PLACED' and inside(xy,core) and not any(overlap(xy,z) for z in halo.values()),'cell/halo geometry '+name)
                n+=1
        need(n>50000 and nmacro==9,'placement inventory')
        q=(p/'place-only.tcl.log').read_text()
        need(q.count('GEOMETRY_PLACEMENT_COMPLETE')==1 and not re.search(r'\[ERROR ',q),'placement completion')
        data['placed_stdcells_including_physical_ties']=n
    result[a]=data
if not placed:need(patterns['W32on']==patterns['W23off']==patterns['W23on'],'arms geometry/pin/row mismatch')
print(('PLACED_OK' if placed else 'FLOORPLAN_PAIR_OK')+' '+json.dumps(result,sort_keys=True))
