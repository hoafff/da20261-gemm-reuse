"""Read-only object/edge audit. No WNS, placement, signoff, or numeric user envelope."""
import copy,hashlib,json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
from draft import I,S,R,O,MODES,render,template,unique
from synthetic import dummy

HERE=Path(__file__).resolve().parent

def must(ok,why):
    if not ok:raise ValueError(why)

def sha(s):return hashlib.sha256(s).hexdigest()

def provenance():
    d=json.loads((HERE/'sources.json').read_text())
    repo=Path(os.environ['REPO']).resolve()
    for p,j in d['files'].items():
        f=repo/p
        if p=='back-end/constraints/r4_soc.sdc' and not f.exists():f=Path(os.environ['OLD_SDC'])
        raw=f.read_bytes()
        must(sha(raw)==j['sha256'] and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==j['blob'],p)
    rows=(repo/'front-end/standalone/BASE.sha256').read_text().splitlines()
    must(len(rows)==38,'base')
    for row in rows:
        h,p=row.split()
        must(sha((repo/p).read_bytes())==h,p)
    loc={'map':Path(os.environ['MAP']),'views':Path(os.environ['SRAM_VIEWS'])}
    for p,h in d['inputs'].items():
        tag,name=p.split('/',1)
        must(sha((loc[tag]/name).read_bytes())==h,p)
    rec=json.loads((repo/'front-end/standalone/evidence/measurements.json').read_text())
    must([r['netlist'] for r in rec['mapping'] if r['top']=='r4_standalone']==[d['inputs']['map/r4_standalone.v']],'standalone report')
    v=subprocess.check_output(['sta','-version'],text=True).strip()
    must(v=='2.6.0',v)
    print('SOURCE',d['commit'],'published blobs',len(d['files']),'base',len(rows),'map + Liberty inputs',len(d['inputs']),'OpenSTA',v)

def reject(call):
    try:call()
    except (TypeError,ValueError,OverflowError):return
    raise ValueError('expected rejection')

def regression(mode):
    # No values leave this test harness. Only the label or phase under test
    # is invalid in each case, so another guard cannot mask a broken check.
    b=dummy(mode)
    b['kind']='EXTERNAL_REVIEW_ONLY'
    for k in b['refs']:b['refs'][k]='Test control: '+k
    must(render(b).startswith('# DRAFT ONLY:'),'control rejected')
    cases=[]
    for k in b['refs']:
        j=copy.deepcopy(b)
        j['refs'][k]=' \t  SyNtHeTiC FIXTURE; NEVER APPLY  \n'
        cases.append((j,'env.refs.'+k))
    if mode=='target12':
        for key,clk in [('tx_phase_fraction','TX'),('rx_phase_fraction','RX')]:
            for bad in [0.9999999999999999,0.999999999,1e-55]:
                j=copy.deepcopy(b);j['clock'][key]=bad
                cases.append((j,'collapsed formatted waveform: '+clk))
        for tx,rx in ((.999,.001),(.001,.999)):
            j=copy.deepcopy(b)
            j['clock'].update(tx_phase_fraction=tx,rx_phase_fraction=rx)
            waves=re.findall(r'create_clock -name (TX|RX) -period (\S+) -waveform [{](\S+) ([^}]+)[}]',render(j))
            must(len(waves)==2 and all(0<float(a)<float(z)<float(t) for _,t,a,z in waves),'valid near-corner')
    with tempfile.TemporaryDirectory() as folder:
        f=Path(folder)/'invalid.json'
        for cfg,reason in cases:
            f.write_text(json.dumps(cfg))
            r=subprocess.run([sys.executable,'-B',str(HERE/'draft.py'),'render',str(f)],
                             text=True,capture_output=True,timeout=10)
            must(r.returncode==1 and r.stdout=='' and r.stderr.startswith('NO SDC: ') and reason in r.stderr,
                 ('CLI failed open or wrong rejection',reason))
    print('REGRESSION',mode,'CLI empty stdout for',len(cases),'isolated failures; stripped labels',
          len(b['refs']),'; collapsed TX/RX',len(cases)-len(b['refs']),'; valid phase pairs',2 if mode=='target12' else 0)

def test_schema(mode):
    b=dummy(mode)
    reject(lambda:render(template(mode)))
    reject(lambda:render(b))
    reject(lambda:json.loads('{"mode":"x","mode":"y"}',object_pairs_hook=unique))
    def walk(g,prefix=()):
        for k,v in g.items():
            p=prefix+(k,)
            if type(v)==dict:yield from walk(v,p)
            else:yield p
    missing=0;invalid=0
    for p in walk(b):
        j=copy.deepcopy(b);u=j
        for t in p[:-1]:u=u[t]
        old=u.pop(p[-1])
        reject(lambda:render(j,True));missing+=1
        if type(old) in (float,int):
            for bad in (True,'12',float('nan'),float('inf')):
                u[p[-1]]=bad
                reject(lambda:render(j,True));invalid+=1
    for k,v in [('tx_phase_fraction',1),('C_max_ns',.001),('period_slow_ns',1),
                ('high_required_ns',1e3),('reset_low_guaranteed_ns',1),('pulse_guard_ns',0)]:
        j=copy.deepcopy(b);j['clock'][k]=v
        reject(lambda:render(j,True));invalid+=1
    if mode=='kiwi16':
        j=copy.deepcopy(b);j['clock']['rx_phase_fraction']=.5
        reject(lambda:render(j,True));invalid+=1
    j=copy.deepcopy(b);j['inputs']['x']={}
    reject(lambda:render(j,True))
    print('SCHEMA',mode,'blank, synthetic-through-public-CLI, duplicate-key, extra-port rejected; missing leaf',missing,'bad number/bound/phase',invalid)

def audit(b,log):
    name=b['mode']
    ports={**{n:'input' for n in (*S,'clk')},**{n:'output' for n in O}}
    must(log.count('BOUNDARY BEGIN')==log.count('BOUNDARY END')==1 and 'Error:' not in log,'STA incomplete')
    must(' time 1ns' in log and ' capacitance 1pF' in log,'units')
    actual=re.findall(r'^PORT (\S+) (\S+)$',log,re.M)
    must(len(actual)==11 and dict(actual)==ports,'port identity')
    must(dict(re.findall(r'^CENSUS (\S+) (\d+)$',log,re.M))=={'-clock_pins':'7551','-async_pins':'3212'},'register census')
    expected={'-no_input_delay':[], '-no_output_delay':['irq_gemm'],'-multiple_clock':[],'-no_clock':[],
              '-unconstrained_endpoints':['irq_gemm','_104690_/D','u_soc.core.u_operand.ram/rstb'],'-loops':[],'-generated_clocks':[]}
    checks={n:[l.strip() for l in lines.splitlines() if l.strip() and not l.startswith('Warning:')]
            for n,lines in re.findall(r'^CHECK (\S+)\n(.*?)^ENDCHECK',log,re.M|re.S)}
    must(checks==expected and log.count('Warning:')==2,checks)
    print('PORTS 11/11; clock pins 7551; IRQ load-only, no host capture; unrestrained: irq_gemm _104690_/D u_soc.core.u_operand.ram/rstb')
    names={}
    for p,k,n,t in re.findall(r'^ENDPOINT (\S+) (min|max) (\d+) (.*)$',log,re.M):
        items=set(t.split(',')) if t else set()
        must(len(items)==int(n) and (p,k) not in names,'cardinality')
        names[p,k]=items
    sets={'ext_rst':2,'boot_rst':145,'boot_run_rst':3065,'load_data':58,'load_valid':161,**{p:1 for p in R},'irq_gemm':0}
    must(len(names)==len(sets)*2,'panels')
    for p,n in sets.items():
        must(len(names[p,'min'])==n and names[p,'min']==names[p,'max'],p)
        if p in R:must(names[p,'min']=={p},'return alias')
    all_async=set(re.search(r'^ALL_ASYNC (.+)$',log,re.M)[1].split(','))
    reset_union=set().union(*(names[p,'min'] for p in ('ext_rst','boot_rst','boot_run_rst')))
    must(len(all_async)==3212 and reset_union==all_async and names['ext_rst','min']=={'_104690_/RN','_104691_/RN'},'async pin loss')
    for p,ms in [('load_data',['din0[31]']),('load_valid',['csb0','web0'])]:
        exp={f'u_soc.fabric.u_sysram.banks[{j}].ram/{n}' for j in range(8) for n in ms}
        must({v for v in names[p,'min'] if not re.fullmatch(r'_\d+_/D',v)}==exp,'missing bank')
    print('MIN=MAX identities:',', '.join(f'{p}:{n}' for p,n in sets.items()))
    print('ASYNC union 3212/3212; OpenRAM all 8 banks csb0, web0, din0[31]; FF-D 145 valid / 50 data')
    # Verify actual launch/capture clocks, edges, arrival offsets, and uncertainty signs.
    c=b['clock'];t=c['period_fast_ns'];tx=t*c['tx_phase_fraction'];rx=t*c['rx_phase_fraction']
    ext={'sys_rst_n':'sys_rst_n','load_data':'load_data','load_valid':'load_valid',
         'sram_data':'load_data','sram_web0':'load_valid','sram_csb0':'load_valid'}
    observed=set()
    for p,k,lines in re.findall(r'^EDGE (\S+) (min|max)\n(.*?)^ENDEDGE',log,re.M|re.S):
        must((p,k) not in observed,'duplicate edge panel')
        observed.add((p,k))
        h=k=='min'
        edges=re.findall(r'^\s*([-\d.]+)\s+[-\d.]+\s+clock (\w+) \((rise|fall) edge\)',lines,re.M)
        if p in ext:
            pair=[(tx,'TX','rise'),(0 if h else t,'ASIC','rise')];g='inbound'
            d=b['inputs'][ext[p]]['D_'+k+'_ns']-c['C_'+('max' if h else 'min')+'_ns']
        elif p in R:
            pair=[(t if h else 0,'ASIC','rise'),(rx,'RX','rise')];g='outbound'
            r=b['outputs'][p];d=-c['C_'+k+'_ns']-r['P_'+k+'_ns']+(r['H_F_ns'] if h else -r['S_F_ns'])
        else:
            fall=p=='sram_return'
            pair=[(t*c['source_high_fraction'] if fall else 0,'ASIC','fall' if fall else 'rise'),
                  (0 if h else t,'ASIC','rise')];g='internal'
        must(len(edges)==2 and all(abs(float(a)-b0)<.001 and (clk,edge)==(n,e)
             for (a,clk,edge),(b0,n,e) in zip(edges,pair)),(p,k,edges,pair))
        if g!='internal':
            delay=re.findall(r'^\s*([-\d.]+)\s+[-\d.]+\s+(?:[\^v] )?(?:input|output) external delay$',lines,re.M)
            must(len(delay)==1 and abs(float(delay[0])-d)<.001,(p,k,d,delay))
        unc=re.findall(r'^\s*([-\d.]+)\s+[-\d.]+\s+(?:inter-)?clock uncertainty$',lines,re.M)
        budget=b['uncertainty_ns'][g]['hold' if h else 'setup']*(1 if h else -1)
        must(len(unc)==1 and abs(float(unc[0])-budget)<.001,(p,k,unc,budget))
        if p in ('sys_rst_n','boot_rst','boot_run_rst'):
            must(('library removal time' if h else 'library recovery time') in lines,(p,k,'no recovery/removal'))
        if p in ('sram_web0','sram_csb0','sram_data'):
            must(('library hold time' if h else 'library setup time') in lines and 'banks[0].ram/clk0' in lines,'macro')
    must(observed=={(n,k) for n in [*ext,*R,'boot_rst','boot_run_rst','sram_return'] for k in ('min','max')},'edge coverage')
    print(f'EDGES {len(observed)} panels checked; virtual TX @{tx:.6f}, RX @{rx:.6f} ns. Inbound setup/hold {t-tx:.6f}/{tx:.6f}; outbound {rx:.6f}/{t-rx:.6f} ns, before offsets. Bank0 P0 capture rise, Q launch fall.')
    print('Recovery/removal exemplars 3/3 sources. No timing decision.')

def run(mode):
    test_schema(mode)
    regression(mode)
    b=dummy(mode);text=render(b,True)
    must(not any(s in text for s in ('false_path','multicycle','clock_groups','case_analysis','disable_timing')),'exception')
    must('SYNTHETIC_ONLY' in text and text.count('set_load ')==14 and text.count('set_output_delay ')==12
         and text.count('set_input_delay ')==6 and text.count('set_input_transition ')==6,'SDC commands')
    print('SYNTHETIC_ONLY',mode,'SDC SHA256',sha(text.encode()))
    with tempfile.TemporaryDirectory() as d:
        s=Path(d)/'SYNTHETIC_ONLY.sdc'
        s.write_text(text)
        p=subprocess.run(['sta','-no_init','-no_splash','-exit',str(HERE/'probe.tcl')],cwd=d,
            env={**os.environ,'DRAFT_SDC':str(s),'MAP':str(Path(os.environ['MAP']).resolve()),
                 'SRAM_VIEWS':str(Path(os.environ['SRAM_VIEWS']).resolve())},
            text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
        must(p.returncode==0,'STA nonzero exit')
        audit(b,p.stdout)
if __name__=='__main__':
    provenance()
    for m in MODES:run(m)
    print('COMPLETENESS TEST ONLY. No real I/O envelope, slack, pad validation or timing closure.')
