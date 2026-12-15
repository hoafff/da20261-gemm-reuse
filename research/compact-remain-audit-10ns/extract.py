"""Read exact internal placement logs. Produces only reduced measurements, no CAD."""
import sys
if not __debug__: raise RuntimeError("Assertions required")
from pathlib import Path
import hashlib, re,json,collections,zipfile
import os
os.chdir(sys.argv[1])
z=zipfile.ZipFile(next(Path('.').glob('*.zip'))); sha=lambda x:hashlib.sha256(x).hexdigest()
assert sha(z.read('SHA256SUMS'))=='145cc0c6c6aa89c135ca08ae018a59758eb0a0b4f59015164f37235dd956e480'
for l in z.read("SHA256SUMS").decode().splitlines():
 h,k=l.split();assert sha(z.read(k))==h
dec=json.loads(z.read("decision.json"));mm=json.loads(z.read("map-gate.json"));arms={}
report={'evidence':{},'note':'Diagnostic only. Different layouts, pre-route, ideal 10ns, mixed PVT. Same reported pin does not imply same transition or common delay cause.'}
for arm in ('A','D1base','D1local'):
 if arm=='A':
  root=Path('../timing100-diagnostic-plan-v1');S0=Path('../compact-samegroup-history-fullsoc-map-v1')
  x=(root/'evidence.json').read_bytes();assert sha(x)=='994d7cd3f5e57791be348f373d87daa96c064bd53941126ce94573d76d2d29fc'
  y=(root/'observed/preflight.json').read_bytes();assert sha(y)=='b6324955c870471bc43893f6e27d93d30267a570f81b68e1afc7c8a7677aa6c9'
  z0=(S0/'package/evidence.json').read_bytes();assert sha(z0)==json.loads(y)['mapping_evidence_sha256']
  raw=(root/'observed/A.log').read_bytes();graph=(S0/'mapped/A/netlist.json').read_bytes()
  assert sha(raw)==json.loads(x)['arms']['A']['checkpoint']['log_sha256'];assert sha(graph) in z0.decode()
 else:
  raw=Path(f"physical/trial/{arm}/rc.log").read_bytes();graph=Path(f"mapped/{arm}/netlist.json").read_bytes()
  assert sha(raw)==dec['arms'][arm]['log_sha256'];assert sha(graph)==mm['arms'][arm]['mapped_meta']['graph_sha256']
 S=raw.decode(); O=S.split('GLOBAL_RULE_CHECKS\n')[1]; sv,cv=O.split('max capacitance\n')
 def loadviol(x):return {q[0]:q[1:3] for q in map(str.split,x.splitlines()) if len(q)==5 and q[4]=='(VIOLATED)'}
 slew,cap=loadviol(sv),loadviol(cv);G=json.loads(graph)['modules']['r4_soc'];N=collections.defaultdict(set)
 for n,w in G['netnames'].items():
  if n.startswith('$') or w['hide_name'] or re.fullmatch('(_[0-9]+_|inst_[0-9]+)',n):continue
  for i,b in enumerate(w['bits']):
   if not isinstance(b,int):continue
   off=w.get('offset',0)+(len(w['bits'])-1-i if w.get('upto',0) else i);N[b].add(n if len(w['bits'])==1 else f'{n}[{off}]')
 def role(pin):
  inst,pin1=pin.rsplit('/',1);c=G['cells'].get(inst)
  if not c or 'DFF' not in c['type']:return [pin]
  return sorted(N[c['connections']['Q'][0]],key=lambda s:(len(s),s))
 paths={};blocks=re.split(r'^PATH (\S+)\n',S.split('TREE_NET ',1)[0],flags=re.M)[1:]
 for k,t in zip(blocks[::2],blocks[1::2]):
  if 'No paths found.' in t: continue
  if not re.search('Path Type: max',t):continue
  data=t.split('data arrival time')[0];arr=float(data.split()[-1]);launch=float(re.findall(r'(\d+\.\d+) +clock clk \(',data)[0]);E=[line.split() for line in data.splitlines() if re.search(r'\s[\^v] \S+/\S+ \(\S+\)$',line)]
  ps=[(e[-2].replace('\\',''),e[-1][1:-1],float(e[-6]),float(e[-5]),float(e[-4]), int(e[0]) if len(e)==8 else None) for e in E[1:]]
  assert abs(sum(u[3] for u in ps)+launch-arr)<.001
  paths[k]=ps
 arms[arm]=(paths,cap,slew,role,G,N,S)
 target=report['evidence'][arm]={'sha256_log':sha(raw),'sha256_graph':sha(graph),'paths':{}}
 slots={}
 for ep,sl in re.findall(r'^CENSUS (\S+) ([^\s]+)$',S,re.M):
  ep=ep.replace('\\','');sl=float(sl)
  if '/' not in ep:continue
  for nm in role(ep):
   if re.fullmatch(r'core\.(accum\[\d+\]|remain)\[\d+\]',nm):
    if nm in slots:raise ValueError('duplicate alias')
    slots[nm]=(ep,sl)
 expect={f'core.accum[{r}][{j}]' for r in range(16) for j in range(128)} | {f'core.remain[{j}]' for j in range(128)}
 assert set(slots)==expect and len(set(p for p,_ in slots.values()))==2176
 target['census']=[[nm,slots[nm][0],slots[nm][1]] for nm in sorted(slots)]
 for k in ('setup','accQ_accD','regQ_opD','p0Q_regD','p1Q_regD','regQ_p1D','regQ_p0D'):
  ps=paths[k];entry=target['paths'][k]={'start':role(ps[0][0]),'end':role(ps[-1][0]),'points':[]}
  entry['slack_ns']=json.loads(x)['arms']['A']['new']['paths'][k]['slack'] if arm=='A' else dec['arms'][arm]['paths_ns'][k]['slack']
  for e in ps:
   n,cell,sl,d,tm,fo=e
   entry['points'].append([n,fo,d,sl,[float(x) for x in cap[n]] if n in cap else None])
 target['point_fields']=['reported pin','fanout','delay increment ns','path slew ns','global max cap limit/observed pF if violating']
print(json.dumps(report,sort_keys=True,separators=(',',':')))

