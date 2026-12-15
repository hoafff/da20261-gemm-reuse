#!/usr/bin/env python3
"""Independent audit for DA20261 standalone mapped trial. No full SoC synthesis here."""
from pathlib import Path
import hashlib, json, re, subprocess, sys, tempfile
from collections import Counter, defaultdict

def need(x,why):
    if not x: raise ValueError(why)

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def tops(p,name='r4_standalone'): return json.loads(p.read_text())['modules'][name]

def net(t,n): return t['netnames'][n]['bits']

def qmap(t):
    f={}
    for name,c in t['cells'].items():
        if 'DFF' not in c['type']: continue
        q,=c['connections']['Q']
        need(q not in f and isinstance(q,int),'unpaired state or duplicate driver '+name)
        f[q]=c
    return f

def aliases(t,ff):
    a=defaultdict(set)
    for n,p in t['netnames'].items():
        if p['hide_name']: continue
        for i,b in enumerate(p['bits']):
            if b in ff:
                need(not p.get('upto',False),'unexpected ascending state alias '+n)
                a[b].add((n,i+p.get('offset',0)))
    return a

def pair(e,r):
    ef,rf=qmap(e),qmap(r)
    ea,ra=aliases(e,ef),aliases(r,rf)
    byname={k:x for x,v in ea.items() for k in v}
    correspond={}
    for q in rf:
        keys={byname[t] for t in ra[q] if t in byname}
        need(len(keys)==1,'ambiguous/unmatched mapped Q '+str(q))
        src,=keys
        need(src not in correspond,'duplicate state match')
        correspond[src]=q
    need(len(ef)==len(correspond)==len(rf)==7534,'state count mismatch')
    types={'$_DFF_PN0_':'DFFRX1','$_DFFE_PN0P_':'DFFRX1',
           '$_DFF_PN1_':'DFFSX1','$_DFFE_PN1P_':'DFFSX1','$_DFFE_PN1N_':'DFFSX1',
           '$_DFF_P_':'DFFX1','$_DFFE_PP_':'DFFX1','$_SDFFCE_PN0P_':'DFFX1'}
    counts=Counter(); controls=Counter()
    eroot={net(e,n)[0]:n for n in ('sys_rst_n','boot_rst_n','boot_run')}
    for a,b in correspond.items():
        k,l=ef[a]['type'],rf[b]['type']
        need(types[k]==l,'flop type '+k+' -> '+l)
        counts[k,l]+=1
        x,y=ef[a]['connections'],rf[b]['connections']
        need(x['C']==net(e,'clk') and y['CK']==net(r,'clk'),'clock')
        if l!='DFFX1':
            root=eroot[x['R'][0]]
            need(y['RN' if l=='DFFRX1' else 'SN']==net(r,root),'async control '+root)
            controls[root]+=1
    need(controls=={'sys_rst_n':2,'boot_rst_n':145,'boot_run':3065},'reset populations')
    init={k:d for k,d in e['netnames'].items() if 'init' in d['attributes']}
    need(len(init)==32 and all('u_register_file.r_regs[' in n and d['attributes']['init']=='0'*32 and
         all(ef[b]['type']=='$_DFFE_PP_' for b in d['bits']) for n,d in init.items()),'expected GPR initialization')
    need(not any('init' in d['attributes'] for d in r['netnames'].values()),'unexpected mapped initial state')
    used={i for c in r['cells'].values() for k,v in c['connections'].items()
          if c['port_directions'][k]=='input' for i in v}
    qn={c['connections']['QN'][0] for c in rf.values()}
    need(len(qn)==7534 and not set(rf)&qn and len(qn&used)==846,'complement usage')
    print('State bijection 7534/7534; unique aliases (name, index); CK=clk; used QN=846')
    for k,v in sorted(counts.items()): print('%s -> %s: %d'%(*k,v))
    print('Asynchronous controls',sorted(controls.items()))
    print('GPR comparison assumes related initial Q, not power-up equivalence: source 1024 init=0; raw netlist 0 init.')
    return correspond

def macro(t):
    a={k:v for k,v in t['cells'].items() if 'sram' in v['type']}
    expected={'u_soc.core.u_operand.ram':('sram22_128x32m4w8',
                 dict(clk=1,rstb=1,ce=1,we=1,wmask=4,addr=7,din=32,dout=32))}
    for i in range(8):
        expected[f'u_soc.fabric.u_sysram.banks[{i}].ram']=('sky130_sram_2kbyte_1rw1r_32x512_8',
                 dict(clk0=1,csb0=1,web0=1,wmask0=4,addr0=9,din0=32,dout0=32,clk1=1,csb1=1,addr1=9,dout1=32))
    need(a.keys()==expected.keys(),'instance names')
    seen=set(); stimuli=0
    for k,c in a.items():
        name,p=expected[k]; conn=c['connections']
        need(c['type']==name and {n:len(v) for n,v in conn.items()}==p,'pin widths '+k)
        for pin,bits in conn.items():
            if pin.startswith('clk'):need(bits==net(t,'clk'),'macro clock')
            if pin=='rstb':need(bits==['1'],'SRAM22 reset')
            out=pin.startswith('dout')
            need(c['port_directions'][pin]==('output' if out else 'input'),'direction')
            if out: seen.update(bits)
            else: stimuli+=len(bits)
    need(len(seen)==544 and stimuli==519,'macro coverage')
    return a

def libfunctions(m,r):
    lib=(m/'ss.lib').read_text()
    blocks={s.split(')',1)[0]:s for s in lib.split('\n  cell (')[1:]}
    funcs={}
    for name in sorted({c['type'] for c in r['cells'].values()}):
        if 'sram' in name: continue
        s=blocks[name]
        functions=re.findall(r'\n      function : "([^"]+)";',s)
        if 'DFF' in name:
            extra={'DFFRX1':{'clear':'!RN'},'DFFSX1':{'preset':'!SN'},'DFFX1':{}}[name]
            traits=dict(re.findall(r'\n      (clocked_on|next_state|clear|preset) : "([^"]+)";',s))
            need('ff (IQ,IQN)' in s and traits==dict(clocked_on='CK',next_state='D',**extra) and
                 functions==['IQ','IQN'] and re.findall(r'\n    pin \((\w+)\)',s)[:2]==['Q','QN'],'Liberty '+name)
            continue
        f,=functions
        need(re.fullmatch(r'[A-Z0-9() +*!]+',f),'unexpected expression')
        funcs[name]=f.translate(str.maketrans('!+*','~|&'))
    print('Liberty: 3 FF definitions validated,',len(funcs),'combinational functions read directly.')
    return funcs

def single(p): return p[0]

def proof(m,r,l,funcs,macros,out):
    # Current mapped Q and external pins are unconstrained. RTL phase is
    # the binary translation of valid mapped one-hot phase. No other
    # reachable-state assumptions (including boot_run) are imposed.
    wire=[]; sources=set(); seen=set(); missing=0
    ff=qmap(r); lf=qmap(l)
    for n,d in [('boot_sync',['1']),('boot_rst_n',net(r,'boot_sync'))]:
        c=ff[net(r,n)[0]]
        need(c['type']=='DFFRX1' and c['connections']['RN']==net(r,'sys_rst_n') and c['connections']['D']==d,'sync chain')
    need(net(r,'boot_run')==net(r,'u_soc.rst_n'),'release')
    gateout={}; qn={}
    for c in r['cells'].values():
        cc=c['connections']
        if 'DFF' in c['type']: qn[single(cc['QN'])]=single(cc['Q'])
        elif 'sram' not in c['type']: gateout[single(cc['Y'])]=c
    ins={single(v['bits']) for v in r['ports'].values() if v['direction']=='input'}
    primary={b for c in macros.values() for p,v in c['connections'].items() if p.startswith('dout') for b in v}
    need(not (primary & (set(ff)|ins)) and len(ins)==4,'free source aliases')
    primary|=set(ff)|ins
    def var(s): sources.add(s); return s
    aux=set(net(r,'load_data')+net(r,'load_valid'))
    for b,c in ff.items():
        if c['connections'].get('RN',c['connections'].get('SN',[]))==net(r,'boot_rst_n'):
            aux.add(b)
    aux.remove(net(r,'boot_run')[0])
    need(len(aux)==146,'auxiliary state count')
    impact={}
    def affected(b):
        if b in primary or not isinstance(b,int):return b in aux
        if b in qn:return qn[b] in aux
        if b not in impact:
            impact[b]=any(affected(v[0]) for p,v in gateout[b]['connections'].items() if p!='Y')
        return impact[b]
    def gate(b,side='g'):
        if side=='h' and not affected(b):side='g'
        if b in ('0','1'):return "1'b"+b
        need(isinstance(b,int),'unsupported gate constant')
        if b in primary:
            if b in aux and side=='h':return var('alt'+str(b))
            return var('q'+str(b))
        if b in qn:return '~'+gate(qn[b],side)
        w=side+str(b)
        if w not in seen:
            seen.add(w)
            c=gateout[b]; cc=c['connections']
            formula=funcs[c['type']]
            need(set(re.findall(r'[A-Z]\d*',formula))==set(cc)-{'Y'},'gate inputs')
            y=re.sub(r'[A-Z]\d*',lambda x:gate(single(cc[x.group()]),side),formula)
            wire.append('wire '+w+' = '+y+';')
        return w
    def gs(n): return [gate(b) for b in net(r,n)]
    def vec(v):return '{'+','.join(reversed(v))+'}'
    phases=[0,8,4,2,6,1,5,3,7] # index of mapped hot bit -> source enum value
    s=re.search(r'Recoding FSM [^\n]*u_boot\.phase[^\n]*\n[^\n]*\n((?:  [01]{4} -> [-1]{9}\n)+)',(m/'early.log').read_text())
    need(s is not None and [int(a,2) for a,b in sorted(re.findall(r'([01]{4}) -> ([-1]{9})',s[1]),key=lambda z:z[1][::-1].index('1'))]==phases,'phase provenance')
    phase=gs('u_boot.phase')
    valid=' | '.join(f"({vec(phase)} == 9'd{1<<i})" for i in range(9))
    wire.append('wire valid = '+valid+';')
    srcbits={}; nextchecks=[]; witness={}; nff=0; cared=set()
    for name in ['bit_index','boot_addr','boot_error','boot_run','boot_timeout','crc','expected','phase','shift','wait_count']:
        q=net(l,name); mapped=net(r,'u_boot.'+name)
        for i,b in enumerate(q):
            cell=lf[b]; cc=cell['connections']
            need(cell['type']=='$_ALDFF_PN_' and cc['C']==net(l,'clk') and cc['L']==net(l,'rst_n') and cc['AD'][0] in ['0','1'],'loader type')
            if name=='phase':
                need(cc['AD']==['0'],'phase reset')
                srcbits[b]='('+'|'.join(phase[j] for j,p in enumerate(phases) if (p>>i)&1)+')'
            else:
                srcbits[b]=gate(mapped[i])
        for i,b in enumerate(mapped):
            reg=ff[b]; p=reg['connections']
            rs=i==0 if name=='phase' else lf[q[i]]['connections']['AD']==['1']
            pin='SN' if rs else 'RN'
            need(reg['type']==('DFFSX1' if rs else 'DFFRX1') and p[pin]==net(r,'boot_rst_n'),'mapped loader traits')
            nff+=1; cared.add(b)
    need(nff==145 and len(cared)==145 and set(lf)==set(srcbits),'loader state accounting')
    for name,p in l['ports'].items():
        if p['direction']=='input':
            v=gs('boot_rst_n' if name=='rst_n' else name)
            need(len(v)==len(p['bits']),'input width')
            srcbits.update(zip(p['bits'],v))
    rtlout={single(c['connections']['Y']):c for c in l['cells'].values() if 'DFF' not in c['type']}
    def rtl(b):
        nonlocal missing
        if b in srcbits: return srcbits[b]
        if b in ['0','1']: return "1'b"+b
        if b=='x':
            missing+=1
            return var('dontcare'+str(missing))
        w='l'+str(b)
        if w not in seen:
            seen.add(w)
            c=rtlout[b]
            p={k:rtl(single(v)) for k,v in c['connections'].items() if k!='Y'}
            form={'$_AND_':'A & B','$_OR_':'A | B','$_XOR_':'A ^ B','$_NOT_':'~A','$_MUX_':'S ? B : A'}[c['type']]
            wire.append('wire '+w+' = '+re.sub('[ABS]',lambda x:p[x.group()],form)+';')
        return w
    def rs(n): return [rtl(b) for b in net(l,n)]
    def difference(a,b): return f'(({a}) != ({b}))'
    for name in ['bit_index','boot_addr','boot_error','boot_run','boot_timeout','crc','expected','phase','shift','wait_count']:
        reference=[rtl(single(lf[b]['connections']['D'])) for b in net(l,name)]
        if name=='phase':
            onehot_bad=f"({vec(reference)} > 4'd8)"
            reference=[f"({vec(reference)} == 4'd{p})" for p in phases]
        actual=[gate(single(ff[b]['connections']['D'])) for b in net(r,'u_boot.'+name)]
        need(len(reference)==len(actual),'proof width')
        nextchecks.extend(difference(x,y) for x,y in zip(reference,actual))
        if name in ('boot_run','crc','phase'):witness['wrong_'+name]=difference('~'+actual[0],reference[0])
    need(len(nextchecks)==145,'state checks')
    exported=[]
    for name in ['load_ready','boot_run','boot_error','boot_timeout','boot_addr','boot_wdata']:
        exported.extend(difference(x,y) for x,y in zip(rs(name),gs(name)))
    need(len(exported)==48,'loader aliases')
    wire.append("wire loader_bad = "+' | '.join(nextchecks+exported+[onehot_bad])+';')
    # Prove both raw memory return multiplexing and the loader side of the
    # fabric at actual gate pins; do not assume a software-initialized array.
    startup=[]; isolation=[]; back=[]
    suffix='u_soc.fabric.u_sysram.'
    banks=[macros[suffix+f'banks[{i}].ram']['connections'] for i in range(8)]
    ce=rs('boot_ce')[0]; we=rs('boot_we')[0]; adr=rs('boot_addr'); din=rs('boot_wdata')
    bank=vec(adr[9:]); run=gs('boot_run')[0]
    for i,cc in enumerate(banks):
        expected={'csb0':[f"~({ce} & ({bank} == 3'd{i}))"],'web0':['~'+we],
                  'wmask0':["1'b1"]*4,'addr0':adr[:9],'din0':din,'csb1':["1'b1"]}
        for p,v in expected.items():
            startup.extend(difference(gate(x),y) for x,y in zip(cc[p],v))
        witness[f'csb{i}']=difference(gate(single(cc['csb0'])),f"~({ce} & ({bank} == 3'd{(i+1)%8}))")
    need(len(startup)==384,'startup endpoints')
    test=banks[0]
    witness.update(write=difference(gate(single(test['web0'])),we),
                   first_address=difference(gate(test['addr0'][0]),adr[1]),
                   high_data=difference(gate(test['din0'][31]),din[30]),
                   fetch=difference(gate(single(test['csb1'])),"1'b0"))
    def gn(n):return gs(suffix+n)
    def d(n):return [gate(single(ff[b]['connections']['D'])) for b in net(r,suffix+n)]
    read=gn('read0')[0]; rb=gn('bank0')
    startup.append(difference(d('read0')[0],f'{ce} & ~{we}'))
    for i in range(3):
        startup.append(difference(d('bank0')[i],f'({ce} & ~{we}) ? {adr[9+i]} : {rb[i]}'))
    held=gn('held0')
    ret=gs('boot_rdata'); hold_d=d('held0')
    for j in range(32):
        words=' | '.join(f"(({vec(rb)} == 3'd{i}) & {gate(b['dout0'][j])})" for i,b in enumerate(banks))
        choice=f'{read} ? ({words}) : {held[j]}'
        back.extend([difference(ret[j],choice),difference(hold_d[j],choice)])
    witness['wrong_return']=difference(ret[0],ret[1])
    for c in macros.values():
        for p,v in c['connections'].items():
            if c['port_directions'][p]=='input':
                isolation.extend(difference(gate(b),gate(b,'h')) for b in v if affected(b))
    cut_mem=len(isolation)
    outside=[c['connections']['D'][0] for b,c in ff.items() if b not in cared]
    need(len(outside)==7389,'non-loader D count')
    isolation.extend(difference(gate(b),gate(b,'h')) for b in outside if affected(b))
    cut_d=len(isolation)-cut_mem
    outside_pins=[net(r,n)[0] for n in ('irq_gemm','result_valid','result_data')]
    isolation.extend(difference(gate(b),gate(b,'h')) for b in outside_pins if affected(b))
    cut_p=len(isolation)-cut_mem-cut_d
    print(f'RUN isolation of 144 loader Q (excluding boot_run) + load_data/load_valid: potentially dependent pins {cut_mem}/519, FF D {cut_d}/7389, result+IRQ {cut_p}/3. Remaining endpoints excluded by structural independence.')
    wire.append('wire start_bad = '+ ' | '.join(startup)+';')
    wire.append('wire back_bad = '+ ' | '.join(back)+';')
    wire.append('wire iso_bad = '+ ' | '.join(isolation)+';')
    wire.append(f'assign bad = (valid & loader_bad) | (valid & ~{run} & start_bad) | back_bad | ({run} & iso_bad);')
    # Mutated predicates, not physical circuit mutations. Fixed legal states imply no
    # vacuity; for the csb swap require specifically a physical WRITE to this bank.
    for name,expr in witness.items():
        cond='valid'
        if name.startswith('csb'): cond+=f" & ~{run} & {ce} & {we} & ({bank} == 3'd{name[3:]})"
        elif name=='fetch': cond+=f" & ~{run}"
        elif name in ('write','high_data','first_address'): cond+=f" & ~{run} & {ce} & {we}"
        elif name=='wrong_return':cond+=f' & {read}'
        wire.append(f'assign probe_{name}= ({cond}) & ({expr});')
    # Demonstrate each legal state under the checker, including RUN and FAIL.
    for i in range(9):
        wire.append(f"assign state{i}=({vec(phase)} == 9'd{1<<i});")
    probes=['probe_'+n for n in witness]+['state'+str(i) for i in range(9)]
    header='module audit('+', '.join('input '+x for x in sorted(sources))+', output bad, '+', '.join('output '+v for v in probes)+');'
    (out/'audit.v').write_text('\n'.join([header]+wire+['endmodule','']))
    print('SAT model FF: 140 binary RTL -> 145 mapped; phase ordering:',phases,'free RTL mux X inputs:',missing)
    print('SAT compared: D=145, named loader outputs='+str(len(exported))+', boot-side macro pins=384, read/bank D=4, return mux/hold D=64, RUN host-isolation macro pins=519.')
    commands=['read_verilog audit.v','hierarchy -check -top audit','prep -top audit','check -assert',
              'sat -verify -prove bad 0 -show bad -timeout 90']
    commands+=['sat -falsify -prove '+n+' 0 -show '+n+' -timeout 30 audit/w:'+n+' %cie*' for n in probes]
    (out/'audit.ys').write_text('\n'.join(commands)+'\n')
    yosys(['audit.ys'],out,'audit.log')
    log=(out/'audit.log').read_text()
    need(log.count('SAT proof finished - no model found: SUCCESS!')==1 and log.count('SAT proof finished - model found: FAIL!')==len(probes),'SAT result count')
    print('SAT UNSAT for combined mismatch including legal-state closure; SAT witnesses for',len(witness),'deliberate checker perturbations + nine phase codes.')
    print(sha(out/'audit.v'),'generated miter (Verilog)')
    print(sha(out/'audit.ys'),'generated SAT commands')
    print('Perturbations:',', '.join(witness))
    print('Not a proof of arbitrary RTL outside the loader, startup GPR equivalence, memory internals, timing, reset integrity or silicon.')

def yosys(args,cwd,log):
    with open(cwd/log,'w') as f:
        res=subprocess.run(['yosys','-Q',*args],cwd=cwd,stdout=f,stderr=subprocess.STDOUT)
    if res.returncode:
        print('\n'.join((cwd/log).read_text().splitlines()[-35:]))
        raise ValueError('Yosys error '+log)

def run(m,out):
    # Use black-box .lib import *only*, not flattened IQ/IQN symbolic states.
    for f,h in [('r4_standalone.v','7c223b56a450f1af5c67c015384b04dc2cd4727a0746141f88f22e82529f70d7'),
                ('ss.lib','fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42'),
                ('extra/r4_serial_boot.sv','0b6ffe04ed49964726e869f02aaa381d64e87d5334435b3e69924f19d841571c'),
                ('extra/r4_standalone.sv','dddf6c954e8d7ebb6a0354edf3d5caa69b252829533304dcc638deaa01094842'),
                ('mapping.ys','90af062a90e28372662305e21c80f7a1fe1cca88cb013610bd10b3d17777aa4e')]:
        need(sha(m/f)==h,'unsupported input '+f)
        print(h,f)
    print('tool:',subprocess.check_output(['yosys','-V'],text=True).strip())
    need((m/'mapping.ys').read_text().splitlines()[:5]==(m/'early.ys').read_text().splitlines()[:5],'early vs mapping script')
    print('early source',sha(m/'early.json'))
    for n in ('ss.lib','sram22_128x32m4w8.v','sky130_sram_2kbyte_1rw1r_32x512_8.v','r4_standalone.v','extra/r4_serial_boot.sv'):
        (out/Path(n).name).symlink_to(m/n)
    yosys(['-p','read_liberty -lib ss.lib; read_verilog -lib sram22_128x32m4w8.v sky130_sram_2kbyte_1rw1r_32x512_8.v; read_verilog r4_standalone.v; hierarchy -check -top r4_standalone; check -assert; write_json raw.json'],out,'raw.log')
    yosys(['-m','slang','-p','read_slang --top r4_serial_boot r4_serial_boot.sv; hierarchy -check -top r4_serial_boot; proc; opt_clean; techmap; dffunmap; techmap; opt_clean; check -assert; write_json rtl.json'],out,'rtl.log')
    e=tops(m/'early.json'); r=tops(out/'raw.json'); l=tops(out/'rtl.json','r4_serial_boot')
    need({n:(v['direction'],len(v['bits'])) for n,v in e['ports'].items()}==
         {n:(v['direction'],len(v['bits'])) for n,v in r['ports'].items()} and len(r['ports'])==11,'ports')
    pair(e,r)
    macro(e); ma=macro(r)
    print('Verified 9 black boxes, 544 distinct outputs and 519 inputs incl. clocks and reset. Four PI and seven PO.')
    funcs=libfunctions(m,r)
    proof(m,r,l,funcs,ma,out)

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='standalone-lec-') as folder:
        run(Path(sys.argv[1]).resolve(),Path(folder))
