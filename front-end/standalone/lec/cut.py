"""Combinational cut equivalence on the *entire* pre-ABC technology-independent
digital state vs deserialized cells. Same uninterpreted SRAM response per pin.
Run inside mapping directory after extraction; no user settings/assumptions."""
from pathlib import Path
import hashlib
import json
from collections import Counter
import re


def check(x, msg):
    if not x:
        raise ValueError(msg)


def load(path):
    return json.loads(Path(path).read_text())['modules']['r4_standalone']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


ff = {'$_DFF_P_':('free', 'C', ''), '$_DFF_PN0_':('clear','C','R'), '$_DFF_PN1_':('preset','C','R'),
      'DFFX1': ('free', 'CK',''), 'DFFRX1': ('clear','CK','RN'), 'DFFSX1': ('preset','CK','SN')}
mem = {'sram22_128x32m4w8':1, 'sky130_sram_2kbyte_1rw1r_32x512_8':8}
table = {'$_AND_':('AB','11 1'), '$_OR_':('AB','1- 1\n-1 1'),
         '$_XOR_':('AB','01 1\n10 1'), '$_NOT_':('A','0 1'),
         '$_MUX_':('ABS','1-0 1\n-11 1')}


def check_ff():
    # Read the actual ff() and Q, QN pin declarations. Do not flatten with
    # ambiguous independent Q and QN flops in reader-specific library models.
    lib=Path('ss.lib').read_text()
    for name in ('DFFX1','DFFRX1','DFFSX1'):
        group=lib.split(f'  cell ({name}) {{',1)[1].split('\n  cell (',1)[0]
        for pin,fun in [('Q','IQ'),('QN','IQN')]:
            item=group.split('    pin ('+pin+') {',1)[1].split('\n    }',1)[0]
            check(re.findall(r'^      function : "(.*)";',item,re.M)==[fun],pin)
        body=group.split('    ff (IQ,IQN) {',1)[1].split('\n    }',1)[0]
        clauses=dict(re.findall(r'(\w+) : "(.*?)";',body))
        clauses.pop('power_down_function',None)
        expected=dict(clocked_on='CK',next_state='D')
        kind,_,ctrl=ff[name]
        if ctrl: expected[kind]='!'+ctrl
        check(clauses==expected, (name,clauses,expected))


def aliases(m):
    q={c['connections']['Q'][0]:set() for c in m['cells'].values() if c['type'] in ff}
    check(len(q)==sum(c['type'] in ff for c in m['cells'].values())==7534, 'Q count')
    for name,n in m['netnames'].items():
        if name.startswith('$'):
            continue
        for i,bit in enumerate(n['bits']):
            if bit in q:
                check(not n.get('upto',0), 'unexpected reversed bus: '+name)
                q[bit].add((name,i+n.get('offset',0)))
    return q


def pairing(a,b):
    x,y=aliases(a),aliases(b)
    rev={k:q for q,v in y.items() for k in v}
    pair=[]
    for q,v in x.items():
        names=sorted(v.intersection(rev.keys()))
        check(len({rev[k] for k in names})==1,('missing/ambiguous aliases',q,names))
        pair.append((names[0],q,rev[names[0]]))
    check(len({v for _,_,v in pair})==len(pair),'not bijective')
    pair.sort()
    lines=[f'{i} {n}[{j}] {q} {r}\n' for i,((n,j),q,r) in enumerate(pair)]
    Path('state-pairs.txt').write_text(''.join(lines))
    return [{q[k]:i for i,q in enumerate(pair)} for k in (1,2)]


def nodes(m,qidx,n_ff=7534):
    inp,out,attrs={}, {}, {}
    helpers=[]
    xcount=0
    usedmem=Counter()

    def bitstr(x):
        check(isinstance(x,int) or x in ['0','1'], ('unexpected bit',x))
        return 'n'+str(x)

    def bind(dic,name,bits):
        for j,b in enumerate(bits):
            key=f'{name}_{j}'
            check(key not in dic, key)
            dic[key]=bitstr(b)

    for name,item in m['ports'].items():
        bind(inp if item['direction']=='input' else out, 'pin_'+name,item['bits'])
    check(len(inp)==4 and len(out)==7,'top pins')
    for name,c in m['cells'].items():
        t=c['type']
        pins=c['connections']
        if t in ff:
            kind,ck,rst=ff[t]
            check(all(len(v)==1 for v in pins.values()) and
                  set(pins)=={'Q','D',ck}|({'QN'} if 'QN' in pins else set())|({rst} if rst else set()),(name,pins))
            q=pins['Q'][0]
            k=f'ff{qidx[q]}'
            attrs[k]=kind
            bind(inp,k+'Q',[q])
            bind(out,k+'D',pins['D'])
            bind(out,k+'C',pins[ck])
            if rst:
                bind(out,k+'R',pins[rst])
            if 'QN' in pins:
                helpers.append(f".names {bitstr(q)} {bitstr(pins['QN'][0])}\n0 1\n")
        elif t in mem:
            usedmem[t]+=1
            check(set(c['port_directions'])==set(pins),'missing port')
            attrs[name]=t
            for p,bits in pins.items():
                d=c['port_directions'][p]
                check(d in ('input','output'), 'IO direction')
                bind(inp if d=='output' else out, name+'_'+p,bits)
        elif t in table:
            letters,lit=table[t]
            check(set(pins)==set(letters+'Y') and all(len(v)==1 for v in pins.values()), (name,t))
            bits=[]
            for p in letters:
                b=pins[p][0]
                if b=='x':
                    check(t=='$_MUX_' and p in ('A','B'),'unknown not data arm')
                    bits.append('ux'+str(xcount))
                    xcount+=1
                else:
                    bits.append(bitstr(b))
            helpers.append('.names '+' '.join(bits+[bitstr(pins['Y'][0])])+'\n'+lit+'\n')
        elif t != '$scopeinfo':
            raise ValueError((name,t))
    check(dict(usedmem)==mem, 'SRAM census')
    check(len(inp)==len(set(inp.values()))==4+n_ff+544,'unmatched Q/memory cut')
    return inp,out,attrs,helpers,xcount


def write(path,net,unknowns):
    inp,out,_,helpers,_=net
    with open(path,'w') as f:
        f.write('.model comb\n')
        for name in sorted(inp):
            f.write('.inputs '+name+'\n')
        for j in range(unknowns):
            f.write(f'.inputs ux{j}\n')
        for name in sorted(out):
            f.write('.outputs '+name+'\n')
        f.write('.names n0\n.names n1\n1\n')
        for name in sorted(inp):
            f.write(f'.names {name} {inp[name]}\n1 1\n')
        f.writelines(helpers)
        for name in sorted(out):
            f.write(f'.names {out[name]} {name}\n1 1\n')
        f.write('.end\n')


def main():
    summary=json.loads(Path('summary.json').read_text())
    check(summary['netlist']==sha('r4_standalone.v') and summary['ss_lib']==sha('ss.lib'),'input SHA')
    check(summary['script']==sha('mapping.ys'), 'mapping script SHA')
    check_ff()
    a,b=load('gold.json'),load('gate.json')
    x,y=pairing(a,b)
    gold,gate=nodes(a,x),nodes(b,y)
    check(gold[0].keys()==gate[0].keys() and gold[1].keys()==gate[1].keys() and gold[2]==gate[2],
          'port, instance or reset correspondence')
    check(gold[-1]==203 and gate[-1]==0,'unexpected internal X count')
    print(f'CUT state={len(x)} matched_inputs={len(gold[0])} compared_outputs={len(gold[1])} extra_undef={gold[-1]}')
    write('gold.blif',gold,gold[-1])
    write('gate.blif',gate,gold[-1])
    print('Pair file',sha('state-pairs.txt'))
    for name in ('mapping.ys','r4_standalone.v','ss.lib','early.json','gold.json','gate.json',
                 'gold.blif','gate.blif','state-pairs.txt'):
        print(sha(name),'',name)
if __name__=='__main__':
    main()
