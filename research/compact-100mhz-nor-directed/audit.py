#!/usr/bin/env python3
"""Read-only net identification and bounded structural descendant audit."""
from pathlib import Path
from collections import Counter,defaultdict,deque
import hashlib,json,re,sys
P,M,E=[Path(v).resolve() for v in sys.argv[1:]]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def must(ok,why):
    if not ok:raise ValueError(why)
j=lambda p:json.loads(p.read_text())
pref=j(E/'observed/preflight.json'); done=j(E/'observed/completed.json')
assert sha(E/'evidence.json')=='994d7cd3f5e57791be348f373d87daa96c064bd53941126ce94573d76d2d29fc'
R={}
for a,n,dr,sinkcount,nreset in [('A','_017479_','_054638_',128,126),('D1','_029758_','_069496_',115,120)]:
 p=P/'proof/trial-v2'/a
 k=pref['arms'][a]
 for f,label in [('trial.odb','odb'),('trial.def','def'),('verified-tree.txt','tree')]:
    must(sha(p/f)==k[label],'trial checkpoint provenance')
 must(sha(E/'observed'/f'{a}.log')==done[a]['log_sha256'] and k['netlist']==sha(M/a/'r4_soc.v') and sha(M/a/'netlist.json')==j(M/a/'summary.json')['netlist_json_sha256'],'map/log provenance')
 reset=set((p/'verified-tree.txt').read_text().splitlines())
 must(len(reset)==nreset and n not in reset,'separate reset')
 pins=[row.split('\t') for row in (p/'trial-pins.tsv').read_text().splitlines()]
 phys={k[0]:k[1:] for k in (r.split('\t') for r in (p/'trial-places.tsv').read_text().splitlines())}
 rr={l[0] for l in pins if l[-1] in reset}
 raw=[l for l in pins if l[-1]==n]
 must([l for l in raw if l[3]!='INPUT']==[[dr,'NOR2X1','Y','OUTPUT','SIGNAL',n]],'exact one driver')
 sinks={(l[0],l[2]) for l in raw if l[3]=='INPUT' and l[4]=='SIGNAL'}
 must(len(sinks)==sinkcount and len(raw)==sinkcount+1,'all target pins documented')
 must(not ({i for i,k in sinks}|{dr})&rr and all(row.split('\t')[2]!=n for row in (p/'trial-ports.tsv').read_text().splitlines()),'differentiated reset and top IO')
 g=j(M/a/'netlist.json')['modules']['r4_soc'];cells=g['cells']
 bid=cells[dr]['connections']['Y'][0]
 must(g['netnames'][n]['bits']==[bid] and not any(bid in p['bits'] for p in g['ports'].values()),'exact mapped bit, no top port')
 use=defaultdict(set)
 for i,v in cells.items():
  for t,bits in v['connections'].items():
   for bit in bits:
    if isinstance(bit,int) and v['port_directions'][t]=='input':use[bit].add((i,t))
 must(use[bid]==sinks,'macro model exactly same targeted loads and no top clock/reset')
 must(all(not any(k0 in cells[i]['type'] for k0 in ('DFF','LATCH','sram')) for i,k1 in sinks),'no direct sequential/macro load')
 # Follow descendants only through combinational standard cells, stop at FF and macro endpoints.
 seen={bid};todo=deque([bid]);edges=defaultdict(set);terms=defaultdict(set);comb=set()
 outs={bit:{n} for n,p in g['ports'].items() if p['direction']=='output' for bit in p['bits']}
 while todo:
  b=todo.popleft()
  if b in outs:terms['top'].update(outs[b])
  for i,t in use[b]:
   c=cells[i];v=c['type']; ident=(i,t)
   if 'DFF' in v:
    must(t=='D',f'reachable async/clock terminal: {ident}')
    terms['ff_d'].add(ident)
   elif v.startswith(('sky130_sram_','sram22_')):
    must(not re.fullmatch(r'clk[01]?|rstb',t),f'reachable macro async/clock terminal: {ident}')
    terms['macro_data'].add(ident)
   else:
    must('LATCH' not in v and 'SRAM' not in v and 'DFF' not in v,f'unexpected unknown/sequential type {v}')
    comb.add(i)
    co=[u for k,bs in c['connections'].items() if c['port_directions'][k]=='output' for u in bs if isinstance(u,int)]
    edges[b].update(co)
    for ck in co:
     if ck not in seen:seen.add(ck);todo.append(ck)
 indeg=Counter(u for vs in edges.values() for u in vs)
 q=deque(k for k in seen if indeg[k]==0);count=0
 while q:
  b=q.popleft();count+=1
  for c in edges[b]:
   indeg[c]-=1
   if indeg[c]==0:q.append(c)
 must(count==len(seen),'reachable combinational feedback')
 inpnet={}
 for pin,bb in cells[dr]['connections'].items():
  if pin not in ('A','B'):continue
  found=[v[-1] for v in pins if v[0]==dr and v[2]==pin]
  must(len(found)==len(bb)==1 and found[0] not in reset,'target NOR input net frozen/reset hazard')
  inpnet[pin]=found[0]
 txt=(E/'observed'/f'{a}.log').read_text();through=txt.split('\nPATH original_through_setup\n',1)[1].split('\ntns ',1)[0]
 must(all(x in through for x in (k['from'],k['to'],dr+'/Y')),'fixed old directed path')
 xvals=[int(phys[i][3]) for i,t in sinks];yvals=[int(phys[i][4]) for i,t in sinks]
 R[a]={'net':n,'driver':dr,'driver_input_nets':inpnet,'mapped_bit':bid,'sink_count':sinkcount,
  'target_sink_list_sha256':hashlib.sha256(('\n'.join('/'.join(v) for v in sorted(sinks))+'\n').encode()).hexdigest(),
  'direct_load_in_reset_tree_count':0,'reset_nets':nreset,'reset_instances':len(rr),'endpoint_from':k['from'],'endpoint_to':k['to'],
  'sink_driver_box_min_coordinates_DBU':[min(xvals),min(yvals),max(xvals),max(yvals)],
  'sink_master_counts':dict(Counter(l[1] for l in raw if l[3]=='INPUT')),
  'transitive_comb_cells':len(comb),'transitive_bits':len(seen),'terminal_counts':{t:len(vv) for t,vv in terms.items()},
  'terminal_top_names':sorted(terms['top']),'terminal_macros':[list(t) for t in sorted(terms['macro_data'])],
  'exact_post_reset_odb_sha256':k['odb'],'read_only_target_isolation':'PASS'}
print(json.dumps(R,sort_keys=True,indent=2))
