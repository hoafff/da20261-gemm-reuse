from pathlib import Path
import argparse,collections,copy,json,re

if not __debug__:
    raise SystemExit("assert checks must remain enabled")
p = argparse.ArgumentParser()
p.add_argument("--machine", required=True, type=Path)
p.add_argument("--liberty", required=True, type=Path)
args = p.parse_args()

def load(s): return json.loads(Path(s).read_text())['modules']
G=load('rtl-elaborated.json')['rawq_u']; X=load('gate-exact.json')['rawq_u']
S=load(args.machine)['rawq_u']
L=load('official-functions.json')
def public(p): return {n:{k:v for k,v in b.items() if k!='attributes'} for n,b in p.items() if not b.get('hide_name')}
def graph(m): return m['ports'], {n:{k:v for k,v in c.items() if k!='attributes'} for n,c in m['cells'].items()},public(m['netnames'])
assert graph(X)==graph(S),'unmatched exact mapped verilog graph vs seal'
assert not G.get('memories') and not X.get('memories')
assert not any('init' in n.get('attributes',{}) for m in (G,X) for n in m['netnames'].values())
for k in G['ports']:
 g,x=G['ports'][k],X['ports'][k]
 assert (g['direction'],len(g['bits']),g.get('offset'),g.get('upto'),g.get('signed'))==(x['direction'],len(x['bits']),x.get('offset'),x.get('upto'),x.get('signed')),k
assert G['ports'].keys()==X['ports'].keys()
assert len(G['ports'])==29 and sum(len(a['bits']) for a in G['ports'].values() if a['direction']=='input')==158
assert sum(len(a['bits']) for a in G['ports'].values() if a['direction']=='output')==61

# Function completeness: each used cell has exact modeled ports, no opacity.
# CLKBUFX2 legitimately aliases Y=A through a port wire without a primitive.
allowed={'$_NOT_','$_AND_','$_OR_','$_XOR_','$_MUX_','$_XNOR_','$_NAND_','$_NOR_'}
types=collections.Counter(c['type'] for c in X['cells'].values())
for t in types:
 c=L[t];n=c['attributes']
 assert not (n.get('blackbox','0').strip('0') or n.get('whitebox','0').strip('0')),(t,n)
 assert not c.get('memories')
 if t=='DFFX1': continue
 src={b for p in c['ports'].values() if p['direction']=='input' for b in p['bits']}
 dest={b for z in c['cells'].values() for p,v in z['connections'].items() if z['port_directions'][p]=='output' for b in v}
 assert all(z['type'] in allowed for z in c['cells'].values()),(t,c['cells'])
 assert all(b in src|dest or b in ('0','1') for a in c['ports'].values() if a['direction']=='output' for b in a['bits'])
 for z in c['cells'].values():
  assert all(b in src|dest or b in ('0','1') for p,v in z['connections'].items() if z['port_directions'][p]=='input' for b in v)
for c in X['cells'].values():
 f=L[c['type']]['ports']
 assert c['connections'].keys()==f.keys()
 for pin in f:
  assert c['port_directions'][pin]==f[pin]['direction'] and len(c['connections'][pin])==len(f[pin]['bits'])

# Check raw Liberty FF declaration and both structural output models.
lib=args.liberty.read_text()
raw=lib.split('  cell (DFFX1) {',1)[1].split('\n  cell (',1)[0]
flop=re.findall(r'ff \(IQ,IQN\) \{([^}]+)\}',raw)
assert len(flop)==1 and re.search(r'(?m)^\s*clocked_on : "CK";',flop[0]) and re.search(r'(?m)^\s*next_state : "D";',flop[0])
assert not re.search(r'(?m)^\s*(clear|preset|clear_preset_var[12]|clocked_on_also)\b',flop[0])
for p,iq in [('Q','IQ'),('QN','IQN')]:
 segment=raw.split(f'pin ({p}) {{',1)[1].split('    pin (',1)[0]
 assert re.search(r'(?m)^\s*function : "'+iq+r'";',segment)
dff=L['DFFX1']; p={k:v['bits'] for k,v in dff['ports'].items()}
ds=[c['connections'] for c in dff['cells'].values() if c['type']=='$_DFF_P_']
ns=[c['connections'] for c in dff['cells'].values() if c['type']=='$_NOT_']
assert len(dff['cells'])==3 and len(ds)==2 and len(ns)==1 and all(d['C']==p['CK'] and d['D']==p['D'] for d in ds)
assert len({v['Q'][0] for v in ds})==2 and p['Q'] in [v['Q'] for v in ds] and ns[0]['Y']==p['QN'] and ns[0]['A'] in [v['Q'] for v in ds] and ns[0]['A']!=p['Q']

ORDER=[('seen_epoch',1),('full',1),('epoch_q',8),('word_q',6),('lane_q',2),('partial',24),
 ('prod_r',49),('prod_m',31),('remain',5),('sh_q',4),('out_epoch',8),('out_word',6),('out_data',32),
 ('active',1),('busy',1),('fault_event',1),('faulted',1),('killed',1)]
assert sum(w for n,w in ORDER)==182
def cut(m,mapped):
 m=copy.deepcopy(m);clock=m['ports']['clk']['bits'];assert len(clock)==1
 q2d={}; invs={}
 for name,c in list(m['cells'].items()):
  t=c['type']; ps=c['connections']
  if t=='$scopeinfo':
   assert not ps and not mapped; del m['cells'][name];continue
  dff='DFFX1' if mapped else '$dff'
  if t!=dff:
   assert not any(b==clock[0] for bs in ps.values() for b in bs),'clock reaches a non-FF cell'
   assert not any(x in t.lower() for x in ('latch','dff','mem')),t
   continue
  assert (ps['CK']==clock and len(ps['Q'])==1) if mapped else (ps['CLK']==clock and int(c['parameters']['CLK_POLARITY'],2)==1)
  assert ps['D'] and len(ps['D'])==len(ps['Q'])
  for q,d in zip(ps['Q'],ps['D']):
   assert isinstance(q,int) and q not in q2d and (isinstance(d,int) or d in ('0','1'))
   q2d[q]=(d,name)
  del m['cells'][name]
  if mapped:
   q,qn=ps['Q'][0],ps['QN'][0]
   assert isinstance(qn,int) and qn not in invs and q!=qn
   invs[qn]=q
   m['cells']['neg_qn_'+name]={'hide_name':0,'type':'$_NOT_','parameters':{},'attributes':{},
    'port_directions':{'A':'input','Y':'output'},'connections':{'A':[q],'Y':[qn]}}
 if mapped:assert len(invs)==182 and not set(invs)&set(q2d)
 q=[]; d=[]; audit={}
 for label,width in ORDER:
  ref='reduction.sh' if mapped and label=='sh_q' and label not in m['netnames'] else label
  qs=m['netnames'][ref]['bits']; assert len(qs)==width, label
  assert not m['netnames'][ref].get('offset') and not m['netnames'][ref].get('upto')
  for i,b in enumerate(qs):
   x,cell=q2d[b]
   audit[f'{label}[{i}]']={'q':b,'d':x,'cell':cell}
   q.append(b); d.append(x)
 assert len(q)==len(set(q))==len(q2d)==182 and set(q)==set(q2d)
 for name,direction,ids in [('state_q','input',q),('state_d','output',d)]:
  assert name not in m['ports'] and name not in m['netnames']
  m['ports'][name]={'direction':direction,'bits':ids}
  m['netnames'][name]={'hide_name':0,'bits':ids,'attributes':{}}
 return m,audit

g,ga=cut(G,False);x,xa=cut(X,True)
data={'modules':{'goldcut':g,'gatecut':x}}
Path('cuts.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
Pa=list(ga)
assert Pa==list(xa)
def sigs(port_name,which):
 return f'{which}_{port_name}' if G['ports'][port_name]['direction']=='output' else port_name
def indices(*prefixes):
 return [i for i,label in enumerate(Pa) if label.split('[')[0] in prefixes]
prod=indices('prod_r');assert len(prod)==49
chs={
 'd_lo':prod[:16], 'd_mid':prod[16:32], 'd_hi':prod[32:],
 'd_operand':indices('prod_m','remain','sh_q'),
 'd_payload':indices('partial','out_data'),
 'd_control':indices('seen_epoch','full','epoch_q','word_q','lane_q','out_epoch','out_word','active','busy','fault_event','faulted','killed'),
}
cover=sum(chs.values(),[])
assert len(cover)==len(set(cover))==182 and set(cover)==set(range(182))
outputs=[n for n,a in G['ports'].items() if a['direction']=='output']
inputs=[n for n,a in G['ports'].items() if a['direction']=='input']
b=lambda n: f'[{len(G["ports"][n]["bits"])-1}:0] ' if len(G["ports"][n]["bits"])>1 else ''
m='module lec(input [181:0] state_q,'+','.join('input '+b(n)+n for n in inputs)+',output '+','.join(['po','reset_state','neg_reset','neg_obs']+list(chs))+');\n'
m+='wire [181:0] gold_d,gate_d;\n'
for n in outputs: m+=f'wire {b(n)}g_{n}, t_{n};\n'
for name,short,long in [('goldcut','g','gold'),('gatecut','t','gate')]:
 m+=f'{name} inst_{short}(.state_q(state_q),.state_d({long}_d),'+','.join(f'.{n}({sigs(n,short)})' for n in G['ports'])+');\n'
m+='assign po = '+ ' && '.join(f'(g_{n}==t_{n})' for n in outputs)+';\n'
m+='assign reset_state = !rst || ((gold_d==182\'d0) && (gate_d==182\'d0));\n'
q0=Pa.index('prod_r[0]')
m+=f'assign neg_reset = !rst || (gold_d[{q0}]==~gate_d[{q0}]);\n'
m+='assign neg_obs = (g_out_commit == ~t_out_commit);\n'
for k,vs in chs.items():
 m+=f'assign {k} = '+' && '.join(f'(gold_d[{i}]==gate_d[{i}])' for i in vs)+';\n'
m+='endmodule\n'
Path('lec.sv').write_text(m)
audit={'cells_exact':len(X['cells']),'type_counts':types,'input_bits':158,'output_bits':61,'state_bits':182,'gold_ports':list(G['ports']),'state_order':Pa,'gold':ga,'gate':xa,'partitions':{k:[Pa[i] for i in v] for k,v in chs.items()},'mut_reset_index':q0}
Path('cut-inventory.json').write_text(json.dumps(audit,indent=2)+'\n')
print(f'EXACT_MATCH mapped graph cells {len(X["cells"])}; used functional types {len(types)}; binary state bits {len(Pa)}; 61 primary outputs')
print('D partitions', {k:len(v) for k,v in chs.items()})
print('Exact DFF CK same clk, QN nominal complement, no extra sequential primitive or init')
