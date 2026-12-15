"""Read ONLY the pre-existing D1base placement and SHA-pinned native artifacts.
Never simulate a modified mapping. No raw Liberty text is emitted.
Run: python3 -B inspect_select.py PATH_TO_COMPACT_LOCAL_REMAIN_TIMING100_V1
"""
from pathlib import Path
import sys,collections,functools,re,json,hashlib,math
from decimal import Decimal as D
if not __debug__: raise ValueError('need asserts enabled')
root=Path(sys.argv[1])
sha=lambda b:hashlib.sha256(b).hexdigest()
hashes={}
def checked(rel,digest):
 data=(root/rel).read_bytes()
 assert sha(data)==digest,rel
 hashes[rel]=digest
 return data.decode()
S=checked("physical/trial/D1base/rc.log","e53d12242a2a0484d7c2e74090b65a3979586fc07674d355217d5749c0a36ef1")
lib=checked("physical/inputs/cells-ss.lib","fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42")
g=json.loads(checked("mapped/D1base/netlist.json","7b85c5731a28a59ed78f8092111b89b97c269b82c1c766e293f650adc51968b2"))['modules']['r4_soc']
core=checked("mapped/D1base/rtl/compact/r4_core.sv","af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f")
dot=checked("mapped/D1base/rtl/gemm/compute/r4_dot4.sv","4fa8f92df31451d5ea2f8623827fc190d650c0e584c64b7936059db9564b1061")
assert 'capacitive_load_unit (1,pf);' in lib and 'clk                      10.00' in S
LC={u.partition(')')[0]:u for u in lib.split('\n  cell (')[1:]}
def pin(cell,p):
 return next(u for u in LC[cell].split('\n    pin (')[1:] if u.partition(')')[0]==p)
def attr(s,n):
 return D(re.search(r'\b'+n+r'\s*:\s*([\d.]+);',s).group(1))
def load(c,p):
 s=pin(c,p)
 fields=('capacitance','rise_capacitance','fall_capacitance')
 scalar=tuple(attr(s,f) for f in fields)
 number=r'(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
 endpoints=[]
 for f in fields[1:]:
  matches=re.findall(r'\b'+f+r'_range\s*\(\s*('+number+r')\s*,\s*('+number+r')\s*\)\s*;',s)
  assert len(matches)==1,(c,p,f)
  lo,hi=map(D,matches[0])
  assert D(0)<=lo<=hi,(c,p,f)
  endpoints.extend((lo,hi))
 assert len(endpoints)==4 and all(x>=D(0) for x in scalar)
 return min(scalar),min((*scalar,*endpoints))
# Evaluate the actual cell output functions in this pinned Liberty. They are sums
# of products with scalar pins and literal negation, not arbitrary expressions.
@functools.lru_cache(None)
def terms(cell,p):
 eq=re.search(r'\bfunction\s*:\s*"([^"]+)";',pin(cell,p)).group(1)
 assert re.fullmatch(r'!?(?:[A-Z]\d?)|\(!?[A-Z]\d?(?: \* !?[A-Z]\d?)*\)(?: \+ \(!?[A-Z]\d?(?: \* !?[A-Z]\d?)*\))*',eq),cell
 return [[(p.lstrip('!'),p.startswith('!')) for p in t.strip('()').split(' * ')] for t in eq.split(' + ')]
cells=g['cells']; nets=g['netnames']; reg={};ins={};drv={};used=collections.defaultdict(list)
for n,c in cells.items():
 inp=[]
 for p,vs in c['connections'].items():
  if c['port_directions'][p]=='input':
   for v in vs:
    if type(v)==int:
     inp.append(v);used[v].append((n,p))
 for p,vs in c['connections'].items():
  if c['port_directions'][p]=='output':
   for v in vs:
    if type(v)==int:
     assert v not in drv
     drv[v]=(n,p)
     if 'DFF' in c['type']:reg[v]=c['connections']['Q'][0]
     elif 'sram' not in c['type']:ins[v]=inp
pt=[nets[f'core.p{i}_tag']['bits'][:4] for i in range(2)]
a={b:(j,i) for j in range(16) for i,b in enumerate(nets[f'core.accum[{j}]']['bits'])}
assert len(a)==2048
@functools.lru_cache(None)
def support(v):
 if v in reg:
  q=reg[v]
  if q in a:return 1<<a[q][1],1<<a[q][0],0
  if q in pt[1]:return 0,0,1<<pt[1].index(q)
  return None
 if v not in ins:return None
 x=y=z=0
 for b in ins[v]:
  w=support(b)
  if w is None:return None
  x|=w[0];y|=w[1];z|=w[2]
  if x.bit_count()>1:return None
 return x,y,z
cand=[v for v in ins if support(v) and support(v)[1:]==(65535,15)]
@functools.lru_cache(None)
def tree(v):
 if v in reg:return {v}
 return {v}.union(*(tree(x) for x in ins[v]))
T=set().union(*[tree(v) for v in cand])
# Bit-parallel exact truth table: 65536 possible 16-bit column vectors for
# every selector position. Repeated once per context value.
full=(1<<65536)-1
patterns=[sum(1<<j for j in range(65536) if (j>>i)&1) for i in range(16)]
polar={q:set([0,1]) for q in cand}
for ctx in range(16):
 @functools.lru_cache(None)
 def value(v):
  n,p=drv[v]
  c=cells[n]
  if v in reg:
   assert p in ('Q','QN')
   b=reg[v]
   y=patterns[a[b][0]] if b in a else (full if ctx&(1<<pt[1].index(b)) else 0)
   return y if p=='Q' else full^y
  out=0
  for term in terms(c['type'],p):
   prod=full
   for name,inv in term:
    d=c['connections'][name];assert len(d)==1 and type(d[0])==int
    prod &= value(d[0])^(full if inv else 0)
   out|=prod
  return out
 for v in cand:
  res=value(v)
  polar[v] &= {pol for pol in (0,1) if res==patterns[ctx]^(full if pol else 0)}
 value.cache_clear()
good=[v for v in cand if len(polar[v])==1]
covered={support(v)[0].bit_length()-1 for v in good}
assert good
tv=set().union(*[tree(v) for v in good]); nodes={drv[v][0] for v in tv if v not in reg}
C={p:float(sl) for p,sl in re.findall('^CENSUS (\\S+) (\\S+)$',S,re.M)}
assert len(C)==7817
rr=S.split('GLOBAL_RULE_CHECKS\n')[1]
def readviol(x):return {q[0]:q[1:3] for q in map(str.split,x.splitlines()) if len(q)==5 and q[4]=='(VIOLATED)'}
slew,cap=map(readviol,rr.split('max capacitance\n'))
rec=[]
for i,(b0,b1) in enumerate(zip(*pt)):
 n0,p0=drv[b0];n1,p1=drv[b1]
 assert p0==p1=='Q'
 s0=cells[n0]['type'];s1=cells[n1]['type']; assert s0==s1=='DFFRX1'
 mt=[(n,p) for n,p in used[b1] if n in nodes]
 assert not set(n for n,p in mt).intersection(n for n,p in used[b0])
 limit=attr(pin(s0,p0),'max_capacitance')
 # One unit of load per direct sink pin, no wires, existing p0 loads,
 # unclassified select outputs, or rebuffering of this exact network.
 assert len(mt)==len(set(mt))
 cap_pairs=[load(cells[n]['type'],p) for n,p in mt]
 scalar_only=sum((pair[0] for pair in cap_pairs),D(0))
 m=sum((pair[1] for pair in cap_pairs),D(0))
 assert m<=scalar_only
 rec.append({'ctx_bit':i,'Q_cells':[n0,n1],'Q_actual_pin_fanouts':[len(used[b0]),len(used[b1])],
 'setup_D_slack_ns':[C[n0+'/D'],C[n1+'/D']],
 'Q_reported_slew_viol_ns':[slew.get(n+'/Q') for n in [n0,n1]],
 'Q_reported_cap_viol_pF':[cap.get(n+'/Q') for n in [n0,n1]],
 'Q_p1_structural_selector_sinks':len(mt),
 'Q_p1_cone_min_scalar_only_pin_sum_pF':str(scalar_only),
 'Q_p1_cone_min_scalar_and_range_pin_sum_pF':str(m),
 'DFFRX1_Q_cap_limit_pF':str(limit),
 'ideal_zero_wire_scalar_only_vs_limit':round(float(scalar_only/limit),4),
 'ideal_zero_wire_scalar_and_range_vs_limit':round(float(m/limit),4),
 'ideal_min_same_cap_driver_count_scalar_and_range':math.ceil(m/limit)})
# Pin-by-pin path segment up to first proven select cut, only for recorded path.
x=S.partition('PATH exact_tag2_to_remain98\n')[2].split('data arrival time')[0]
ep=x.partition('Endpoint: ')[2].split(' ')[0]
assert ep in cells and cells[ep]['connections']['Q'][0]==nets['core.remain']['bits'][98]
seq=[]
for line in x.splitlines():
 if not re.search(r'[\^v] \S+/\S+ \(\S+\)$',line):continue
 e=line.split();n,p=e[-2].split('/')
 if p=='CK':continue
 b=cells[n]['connections'][p][0]
 seq.append(dict(pin=e[-2],arrival_ns=float(e[-4]),delay_ns=float(e[-5]),slew_ns=float(e[-6]),fanout=int(e[0]) if len(e)==8 else None))
 if b in good:break
assert b in good and seq[0]['pin']==drv[pt[1][2]][0]+'/Q'
out={'inputs_sha256':hashes,'existing_setup_path_to_remain_98_until_selector_only':seq,
     'path_select_flattened_column':support(b)[0].bit_length()-1,'path_select_polarity':next(iter(polar[b])),
     'observed_structural_outputs':len(cand),'proved_functional_outputs':len(good),
     'proved_unique_of_128':len(covered),'unclassified_columns':sorted(set(range(128))-covered),
     'tag_summary':rec,
     'schema':'prefix-c-snapshot-physical-v2',
     'range_aware_policy':'Sum per direct selected sink pin of min(capacitance, rise_capacitance, fall_capacitance, both rise_range endpoints, both fall_range endpoints), in the single pinned Liberty. Both range pairs required per counted sink.',
     'caveat':'Measured paths from original D1base only. D pin slack is NOT Q launch slack. Capacitance bound over the listed Liberty fields is for direct transfer preserving this exact selected network and Q driver, not a remapped candidate or a timing prediction.'}
print(json.dumps(out,sort_keys=True,indent=2))
