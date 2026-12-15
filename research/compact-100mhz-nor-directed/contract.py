#!/usr/bin/env python3
"""Check that only one named net has been replaced by a bounded buffer tree."""
import sys,json,re,hashlib,collections
from pathlib import Path
P,prior,place,lib=(Path(x) for x in sys.argv[1:5])
a=sys.argv[5]
A=json.loads(Path(sys.argv[6]).read_text())[a]
K=json.loads(Path(sys.argv[7]).read_text())['arms'][a]
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(x,m):
    if not x:raise ValueError(m)
need(h(prior/'trial.odb')==K['odb'],'exact baseline post-reset')
need(h(prior/'verified-tree.txt')==K['tree'],'frozen reset tree list')
need(h(lib)=='fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42','Liberty SS')
types=('BUFX2','BUFX4','BUFX8','BUFX16','CLKBUFX2','CLKBUFX4','CLKBUFX8')
t=lib.read_text()
allowed={}
for cell in types:
    m=re.search(r'(?ms)^  cell \('+cell+r'\) \{\n(.*?)(?=^  cell|\Z)',t)
    if m and re.search(r'(?ms)^    pin \(Y\) \{\n.*?^      function : "A";',m[1]):
        allowed[cell]=float(re.search(r'(?m)^\s*area : ([.0-9]+);',m[1])[1])
positions=lambda f:{n:tuple(z) for n,*z in (l.split('\t') for l in f.read_text().splitlines())}
def pins(f):
    out={}
    for row in f.read_text().splitlines():
        n,m,leaf,d,s,v=row.split('\t')
        k=(n,leaf)
        need(k not in out,'unique pin')
        out[k]=(m,d,s,v)
    return out
q1=pins(P/'base-pins.tsv');q2=pins(P/'trial-pins.tsv')
r1=positions(P/'base-places.tsv');r2=positions(P/'trial-places.tsv')
need(q1==pins(prior/'trial-pins.tsv') and r1==positions(prior/'trial-places.tsv'),'unchanged re-read baseline')
pr1=(P/'base-ports.tsv').read_bytes();pr2=(P/'trial-ports.tsv').read_bytes()
need(pr1==pr2==(prior/'trial-ports.tsv').read_bytes(),'top pins unchanged')
need(set(q1)<=set(q2) and set(r1)<=set(r2),'old pins removed')
need(all(v[:3]==q2[k][:3] for k,v in q1.items()),'preexisting cell master/pin changed')
need((P/'base-die.tsv').read_bytes()==(P/'trial-die.tsv').read_bytes(),'die geometry changed')
need((P/'base-rows.tsv').read_bytes()==(P/'trial-rows.tsv').read_bytes()==(place/'rows.tsv').read_bytes(),'rows differ')
net=A['net']
src=(A['driver'],'Y')
sinks={k for k,v in q1.items() if v[-1]==net and k!=src}
need(q1[src]==q2[src]==('NOR2X1','OUTPUT','SIGNAL',net) and len(sinks)==A['sink_count'],'only target original driver/sinks')
need(all(q1[k][-1]==q2[k][-1] for k in set(q1)-sinks),'existing unrelated connectivity changed')
new=set(r2)-set(r1)
need(1<=len(new)<=64,'new cells exceeds budget')
branch={}
each_input=[]
newpins=collections.defaultdict(list)
for kk,vv in q2.items():
    if kk[0] in new:newpins[kk[0]].append((kk[1],vv[-1]))
for n in new:
    need(r2[n][0] in allowed,'only known noninverting buffers added')
    qi=q2[n,'A'];qo=q2[n,'Y']
    need(qi[1]=='INPUT' and qo[1]=='OUTPUT' and qi[-1] not in ('NULL',qo[-1]) and
         qo[-1] not in ('NULL',net) and qo[-1] not in branch,'new buffer pin semantics')
    need(all(leaf in ('A','Y') or wire=='NULL' for leaf,wire in newpins[n]),'unexpected new pin connection')
    branch[qo[-1]]=qi[-1];each_input.append(qi[-1])
need(not set(branch).intersection(v[-1] for v in q1.values()),'new output drives old logical net')
levels={}
for k in branch:
    m=k; seen=set()
    while m!=net:
        need(m in branch and m not in seen,'disconnected/cyclic buffer tree')
        seen.add(m);m=branch[m]
    levels[k]=len(seen)
tree={net,*branch}
need(all(q2[k][-1] in tree for k in sinks),'lost original sink')
need(not any(k!=src and k not in sinks and q2[k][-1] in tree for k in q1),'extra preexisting load/driver on tree')
loads=collections.Counter(q2[k][-1] for k in sinks)
loads.update(each_input)
need(set(loads)==tree and all(1<=n<=32 for n in loads.values()),'fanout bound one through 32')
reset_nets=set((prior/'verified-tree.txt').read_text().splitlines())
fixed={k[0] for k,v in q1.items() if v[-1] in reset_nets}
need(len(fixed)==A['reset_instances'],'reset geometry universe')
fixed.update((src[0],A['endpoint_from'].split('/')[0],A['endpoint_to'].split('/')[0]))
macros={l.split('\t')[0] for l in (place/'macros.tsv').read_text().splitlines()}
need(len(macros)==9 and all(r1[k]==r2[k] for k in fixed|macros),'reset, target driver or macro geometry changed')
rows=collections.defaultdict(list)
for raw in (place/'rows.tsv').read_text().splitlines():
    _,x,y,x1,y1,o=raw.split('\t')
    x,y,x1,y1=map(int,(x,y,x1,y1))
    need(y1-y==4140 and (x1-x)%460==0,'site')
    rows[y].append((x,x1,o))
occ=collections.defaultdict(list)
moves=[];orientation_changes=0
for k,z in r2.items():
    m,status,ori,*bounds=z
    x,y,x1,y1=map(int,bounds)
    if k in macros:continue
    need(status=='PLACED' and y1-y==4140 and x1>x and (x1-x)%460==0,'STD placement status/width')
    found=[b for b in rows[y] if b[0]<=x and x1<=b[1] and (x-b[0])%460==0]
    need(len(found)==1 and ori in {'R0':{'R0','MY'},'MX':{'MX','R180'}}[found[0][2]],'legal row/rail')
    occ[y].append((x,x1))
    if k in r1 and z!=r1[k]:
        ob=tuple(map(int,r1[k][3:]))
        moves.append((abs(x-ob[0]),abs(y-ob[1])))
        orientation_changes+=int(ori!=r1[k][2])
need(len(moves)<=256 and all(max(x)<=25000 for x in moves),'existing-cell movement budget')
for x in occ.values():
    q=sorted(x);need(all(a[1]<=b[0] for a,b in zip(q,q[1:])),'no row overlap')
cs=collections.Counter(r2[k][0] for k in new)
result=dict(trial_odb=h(P/'trial.odb'),root=src,target=net,contraction='PASS',specified_sink_count=len(sinks),
            existing_masters_changed=0,reset_geometry_preserved_instances=A['reset_instances'], all_frozen_original_instances=len(fixed),
            extra_buffer_count=len(new),buffer_counts=cs,buffer_area_um2=sum(allowed[k]*n for k,n in cs.items()),
            root_fanout=loads[net],max_branch_fanout=max(loads.values()),max_buffer_levels=max(levels.values()),
            old_geometry_changed=len(moves),max_old_displacement_um_per_axis=[
                max((p[i] for p in moves),default=0)/1000 for i in (0,1)],old_orientation_changes=orientation_changes,
            standard_cells_legal=sum(len(x) for x in occ.values()),fixed_macros=len(macros))
(P/'verified-target-tree.txt').write_text('\n'.join(sorted(tree))+'\n')
print(json.dumps(result,sort_keys=True,indent=2))

