#!/usr/bin/env python3
"""Audit generated cutpoint tables against independent JSON parsing, not a second CEC."""
from pathlib import Path
from itertools import product
from functools import lru_cache
from collections import Counter
import hashlib,sys,json

def need(x,m):
    if not x:raise ValueError(m)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

@lru_cache(None)
def verify_truth(kind,data):
    order,fn={
       '$_MUX_':('ABS',lambda a,b,s:b if s else a),
       '$_AND_':('AB',lambda a,b:a&b),
       '$_OR_':('AB',lambda a,b:a|b),
       '$_XOR_':('AB',lambda a,b:a^b),
       '$_NOT_':('A',lambda a:1-a)}[kind]
    for v in product([0,1],repeat=len(order)):
        lit=False
        for row in data:
            cubes,mode=row.split()
            need(mode=='1' and len(cubes)==len(order),'unrecognized BLIF format')
            lit|=all(c=='-' or c==str(val) for c,val in zip(cubes,v))
        need(lit==fn(*v),'truth mismatch '+kind)
    return order

def read(path):
    bits={};pins={'inputs':set(),'outputs':set()};current=None
    with path.open() as f:
        for l in f:
            t=l.strip().split()
            if t[0] in ['.inputs','.outputs']:
                pin=pins[t[0][1:]]
                need(len(t)==2 and t[1] not in pin,'duplicate pin')
                pin.add(t[1])
            elif t[0]=='.names':
                current=t[-1]
                need(current not in bits,'multiple drivers')
                bits[current]=(tuple(t[1:-1]),[])
            elif t[0] in ('.model','.end'):continue
            else:
                bits[current][1].append(' '.join(t))
    return pins,bits

def audit(m,arm,pairs):
    src=m/(arm+'.json'); target=m/(arm+'.blif')
    t=json.loads(src.read_text())['modules']['r4_standalone']
    pins,bits=read(target)
    inp,out={},{}
    def alias(name,idx):
        n=t['netnames'][name]
        need(not n.get('upto',False),'ascending range')
        j=idx-n.get('offset',0)
        need(0<=j<len(n['bits']),'out of range')
        return n['bits'][j]
    def direction(name,way,signals):
        for j,q in enumerate(signals):
            key=f'{name}_{j}'
            table=inp if way=='input' else out
            need(key not in table,'duplicate connection')
            table[key]='n'+str(q)
    index={}
    for i,(s,q1,q2) in enumerate(pairs):
        q=q1 if arm=='gold' else q2
        name,idx=s[:-1].rsplit('[',1)
        need(q not in index and q==alias(name,int(idx)),'invalid pair file '+s)
        index[q]=i
    need(len(index)==7534,'state population')
    for n,port in t['ports'].items():
        direction('pin_'+n,port['direction'],port['bits'])
    need(bits.pop('n0')==((),[]) and bits.pop('n1')==((),['1']),'BLIF constants')
    def buf(driver,load,polarity=1):
        need(bits.pop(load)==((driver,),[str(polarity)+' 1']),'wrong pin '+load)
    traits={};unknown=[];macro=Counter();ngate=0;inv=0
    for name,c in t['cells'].items():
        kind=c['type'];cc=c['connections']
        if kind=='$scopeinfo':continue
        if 'sram' in kind:
            macro[kind]+=1
            for k,vals in cc.items():
                way='input' if k.startswith('dout') else 'output'
                need(c['port_directions'][k]!=way,'incorrect macro orientation')
                direction(name+'_'+k,way,vals)
        elif 'DFF' in kind:
            k=index[cc['Q'][0]]
            need(k not in traits,'FF collision')
            a,p,r={'$_DFF_P_':('plain','C',None),'$_DFF_PN0_':('clear','C','R'),
                   '$_DFF_PN1_':('preset','C','R'),'DFFX1':('plain','CK',None),
                   'DFFRX1':('clear','CK','RN'),'DFFSX1':('preset','CK','SN')}[kind]
            traits[k]=a
            direction(f'ff{k}Q','input',cc['Q'])
            direction(f'ff{k}D','output',cc['D'])
            direction(f'ff{k}C','output',cc[p])
            if r:direction(f'ff{k}R','output',cc[r])
            if 'QN' in cc:buf('n'+str(cc['Q'][0]),'n'+str(cc['QN'][0]),0);inv+=1
        else:
            srcs,truth=bits.pop('n'+str(cc['Y'][0]))
            order=verify_truth(kind,tuple(truth))
            need(len(srcs)==len(order) and set(cc)==set(order+'Y'),'arity')
            for pin,v in zip(order,srcs):
                bit,=cc[pin]
                if bit=='x':
                    need(kind=='$_MUX_' and pin in 'AB' and v.startswith('ux'),'unresolved X')
                    unknown.append(v)
                else:need(v=='n'+str(bit),'misrouted BLIF internal')
            ngate+=1
    for k,v in inp.items():buf(k,v)
    for k,v in out.items():buf(v,k)
    ux={f'ux{i}' for i in range(203)}
    need((not unknown if arm=='gate' else len(unknown)==203 and set(unknown)==ux),'unknown coverage')
    need(len(out)==18806 and len(inp)==len(set(inp.values()))==8082,'coverage')
    need(pins==dict(inputs=set(inp)|ux,outputs=set(out)) and not bits,'unaccounted pins or logic')
    need(len(traits)==7534 and sum(macro.values())==9,'state or macro omission')
    print(arm,'logic',ngate,'QN inverters',inv,'independent mux X',len(unknown),'FF',len(traits),
          'cut inputs',len(inp),'cut outputs',len(out))
    print(sha(src),src.name)
    print(sha(target),target.name)
    return pins,traits,macro

def main(m):
    p=m/'state-pairs.txt'
    pairs=[]
    for n,t in enumerate(p.read_text().splitlines()):
        i,alias,a,b=t.split()
        need(int(i)==n,'pair order')
        pairs.append((alias,int(a),int(b)))
    print(sha(p),p.name)
    need(audit(m,'gold',pairs)==audit(m,'gate',pairs),'arm mismatch')
    print('BLIF correspondence PASS. No verdict about Boolean equivalence without a solver result.')
if __name__=='__main__':main(Path(sys.argv[1]))
