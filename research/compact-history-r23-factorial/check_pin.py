#!/usr/bin/env python3
"""Read-only independent reduction of fixed pin-fed 2×2 evidence."""
from pathlib import Path
from hashlib import sha256
import collections,itertools,json,re,sys
H=Path(__file__).resolve().parent
R,P,Q=(Path(v).resolve() for v in sys.argv[1:4])
G=[(8,8,64),(8,32,64),(1,10,32),(7,16,73),(16,25,65),(1,1,1),(7,16,74),(1,7,3),(7,1,3)]
GA={'-'.join(map(str,x)):x for x in G}
E={'pos':(1,1,128),'neg':(1,1,128),'mixed':(3,5,128),'odd':(7,16,73),'wide':(16,25,65)}
ARMS=('W32off','W32on','W23off','W23on')
def h(p):return sha256(p.read_bytes()).hexdigest()
def need(x,s):
    if not x:raise ValueError(s)
def stamped(name,sha):
    p=H/'monitors'/name;need(h(p)==sha,'pinned independent oracle '+name);return p.read_text()
i=stamped('verify_integrated.py','14b2791afb090e5de5ba85570892a048b70e573e4016159199ba503072da2c64').split('\nresults=[]')[0]
n=stamped('verify.py','40f61af8789284fe2840b54f6fbe984b2ab124059af438ed59f77acd9bb9edd7').split('\nsummaries={}')[0]
oldargv=sys.argv.copy();sys.argv[1]=str(R)
I={};N={}
exec(compile(i,'public-transport.py','exec'),I)
n=n.replace("fixture=ROOT/'images'/name","fixture=ROOT/('geom' if name in GEOMETRIC else 'images')/name")
exec(compile(n,'public-signed.py','exec'),N)
sys.argv=oldargv
N['GEOMETRIC']=set(GA);N['J'].update(GA)
cases={**{k:[k] for k in GA},'reboot':['pos','neg','odd'],'mixed':['mixed'],'wide':['wide']}
def log_sections(p,prefix):
    return N['sections'](p.read_text().splitlines(),prefix)
class Text:
    def __init__(self,lines):self.l=lines
    def read_text(self):return '\n'.join(self.l)+'\n'
for k in GA:
    for f in ('demo0.bin','demo0.mem','demo0.frame'):
        need(h(R/'geom'/k/f)==h(P/k/f),('exact saved D image',k,f))
for k in E:
    for f in ('demo0.bin','demo0.mem','demo0.frame'):
        need(h(R/'images'/k/f)==h(Q/'images'/k/f),('exact saved signed image',k,f))
results={a:{} for a in ARMS};cases_parity=collections.defaultdict(dict)
for a in ARMS:
    on=a.endswith('on')
    role='overlap' if on else 'serial'
    for batch,labels in cases.items():
        p=R/a/batch
        phase=log_sections(p/'phase.trace','START ')
        mem=log_sections(p/'memory.trace','LAUNCH')
        event=log_sections(p/'events.trace','START')
        log=(p/'run.log').read_text()
        pin=re.findall(r'^PIN_BITS ([01]{65})$',log,re.M)
        pack=re.findall(r'^PACK_CHECK written=(\d+) held=(\d+) active=(\d+)$',log,re.M)
        order=re.findall(r'^PASS_FRAME (\d+)$',log,re.M)
        need(len(phase)==len(mem)==len(event)==len(pin)==len(pack)==len(labels) and order==list(map(str,range(len(labels)))),'exact frame count/order')
        for k,t,e,m,x,packstats in zip(labels,phase,event,mem,pin,pack,strict=True):
            f=R/('geom' if k in GA else 'images')/k
            mb=(f/'demo0.bin').read_bytes()
            sh=GA.get(k,E.get(k))
            box={'phase.trace':t,'memory.trace':m}
            class Trial:
                def __truediv__(self,key):
                    return Text(box[key])
            v,ap,bp,cp,keys=I['spec'](*sh,mb)
            cyc,dma,g,_=I['check_phase'](Trial(),role,keys)
            memstats=I['check_mem'](Trial(),mb,v,ap,bp,cp,dma)
            rec,active=N['check'](k,t,e,x)
            packn,packh,act=map(int,packstats)
            need(cyc==rec['cycles'] and packn==rec['dma_c'] and act==rec['commits'] and memstats['c_cpu_readbacks']==packn,'independent event/pack/traffic agreement')
            states={int(l.split()[0]):int(l.split()[1]) for l in t[1:-2]}
            hold_state=collections.Counter(states[int(l.split()[1])-rec['prefix_event_cycle_index_offset']]
                for l in e if l.startswith('OUT ') and l.split()[2]=='0')
            need(sum(hold_state.values())==rec['held_edges'],'aligned output hold counts')
            rec.update(groups=g,memory=memstats,
                    pack_enqueues=packn,pack_input_hold_edges=packh,output_held_while_pack=hold_state[8],
                    qualified_phase_sha256=sha256(repr(active).encode()).hexdigest(),
                    events_sha256=sha256(('\n'.join(e)+'\n').encode()).hexdigest(),
                    memory_sha256=sha256(('\n'.join(m)+'\n').encode()).hexdigest())
            results[a][k]=rec
            if a.startswith('W32') and k in GA:
                old=P/role/k
                oldt=(old/'phase.trace').read_text().splitlines()
                olde=(old/'memory.trace').read_text().splitlines()
                oldpin=re.findall(r'^PIN_BITS ([01]{65})$',(old/'run.log').read_text(),re.M)
                need(t==oldt and m==olde and [x]==oldpin,'exact tenable D published controls '+a+'/'+k)
            # P0 monitor writes idle wdata for reads; accept/retire identity masks only that don't-care data.
            seq=[]
            for l in m:
                v=l.split()
                if v[0]=='D' and v[2]=='0':v[4]='unused'
                seq.append(tuple(v))
            # Native arithmetic checks already used every update/delta and packet.
            cases_parity[k][a]=(active,e,seq,x,packstats)
# Earlier stand-alone R23-shared control stays independent from the 2x2.
need(h(Q/'r4_core_shared.sv')=='1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b','the original signed control source')
for batch in ('reboot','mixed','wide'):
    a=Q/'shared'/batch;b=R/'W23off'/batch
    need(all(h(a/k)==h(b/k) for k in ('phase.trace','events.trace')) and
        re.findall(r'^PIN_BITS ([01]{65})$',(a/'run.log').read_text(),re.M)==re.findall(r'^PIN_BITS ([01]{65})$',(b/'run.log').read_text(),re.M),
        'signed original R23-shared saved evidence '+batch)
for label,q in cases_parity.items():
    for aa,bb in (('W32off','W23off'),('W32on','W23on')):
        need(q[aa]==q[bb],f'width factor changed qualified observable transaction at {label}/{aa} vs {bb}')
for arm,v in results.items():
    need(v['pos']['prefix_max']==2097152 and v['neg']['prefix_min']==-2080768,'exact K128 signed extremal outputs')
    need(sum(z['output_held_while_pack'] for n,z in v.items() if n in E)>0,'held PACK output evidence')
for k in cases_parity:
    need(results['W32off'][k]['output']==results['W32on'][k]['output'],'flag does not affect arithmetic pin')
batches={}
for a,x in results.items():
    for suite,names in [('geom',GA),('signed',E)]:
        v=[x[t] for t in names]
        batches.setdefault(a,{})[suite]=dict(nominal_jobs=len(v),C=sum(z['native_c'] for z in v),commit_tags=sum(z['commits'] for z in v),
             lane_deltas=sum(z['lane_prefixes'] for z in v),prefixes=sum(z['lane_prefixes'] for z in v),
             dma_retired=sum(z['memory']['dma_retired'] for z in v),p0_a=sum(z['memory']['p0_a'] for z in v),p0_b=sum(z['memory']['p0_b'] for z in v),
             output_held=sum(z['held_edges'] for z in v),output_held_while_pack=sum(z['output_held_while_pack'] for z in v),
             pack_full_hold=sum(z['pack_input_hold_edges'] for z in v))
result=dict(scope='same-phase width parity plus signed/input/retire oracle for all 56 pin jobs; no PPA, no fault injection, not LEC',
     total_pin_jobs=56,d_width_parity=True,saved_original_r23off_matched=True,summary=batches,cases=results,
     enabled_join_cases={a:{k:sum(z['groups'].get(k,0) for z in results[a].values()) for k in ('a_first','b_first','tie')} for a in ('W32on','W23on')})
print(json.dumps(result,sort_keys=True,indent=2))
