#!/usr/bin/env python3
"""Once only on each fixed input, reusing exact reference timing receipts."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys
H=Path(__file__).resolve().parent
if len(sys.argv)!=5:raise SystemExit('run.py FROZEN_PLACEMENT EXACT_10NS_DIAGNOSTIC SRAM_VIEWS FRESH_OUT')
P,D,V,O=(Path(x).resolve() for x in sys.argv[1:])
j=lambda p:json.loads(p.read_text())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(p,k):
    s=sha(p)
    if s!=k:raise ValueError(f'wrong SHA {p.name}: {s}')
    return s
def need(ok,msg):
    if not ok:raise ValueError(msg)
check(H/'PREREG.txt','5893d134c73c7d17fc10d0ce4dc255afbda5bb7a73cabf10d9db69d7968d84da')
check(H/'audit.json','c6b57ee0064c508756ea42df7ca5f1dc84c72c67e87692b30c0e0ee09e9331ae')
check(H/'treat.tcl','2b2cc8d083de5eb4e7d35465cf06d865441487db851b5a46f8e9e35cb933d295')
check(H/'contract.py','89e5c89dcf0c0b9897d17795bb4ca69c8229eaa458e99b729d95a2f6286ff5dd')
check(H/'measure.tcl','b23bd40fa8d52c8eb6413b9b88fcaadb662fd3f68f257c267c4a7d10f3f33acf')
check(D/'observed/preflight.json','b6324955c870471bc43893f6e27d93d30267a570f81b68e1afc7c8a7677aa6c9')
check(D/'evidence.json','994d7cd3f5e57791be348f373d87daa96c064bd53941126ce94573d76d2d29fc')
check(D/'observed/completed.json','b38e5236fd88e53e09f82c09c2916016d056fccf46a111fa7f95f6a294389af5')
A,K,C=j(H/'audit.json'),j(D/'observed/preflight.json'),j(D/'observed/completed.json')
I=P/'proof/inputs'
SDC=D/'bundle-r2/r4_soc_100mhz.sdc'
check(SDC,K['sdc_10ns_sha256'])
need(len([l for l in SDC.read_text().splitlines() if l.strip() and not l.lstrip().startswith('#')])==1,'clock-only SDC')
check(P/'sram_arcs.tcl',K['sram_arcs_sha256'])
for p,v in K['libraries_and_LEFs'].items():check((V if '/' in p else I)/p,v)
tool=Path(shutil.which('openroad'))
check(tool,K['openroad_sha256'])
need(subprocess.check_output([tool,'-version'],text=True,timeout=15).strip()==K['openroad'],'one same tool version')
for a in ('A','D1'):
    b=P/'proof/trial-v2'/a
    k=K['arms'][a]
    for name,l in [('trial.odb','odb'),('trial.def','def'),('verified-tree.txt','tree')]:check(b/name,k[l])
    check(D/'observed'/f'{a}.log',C[a]['log_sha256'])
    need(k['odb']==A[a]['exact_post_reset_odb_sha256'] and A[a]['read_only_target_isolation']=='PASS','exact physical baseline')
O.mkdir()
base=[tool,'-no_init','-exit','-threads','1']
def run(cmd,env,limit,out,marker=None):
    with out.open('x') as log:
        subprocess.run(cmd,env=dict(os.environ,**env),stdout=log,stderr=subprocess.STDOUT,timeout=limit,check=True)
    text=out.read_text()
    if marker:
        need(marker in text and not re.search(r'\[ERROR|^Error:',text,re.M),'failed guarded output: '+out.name)
    return text
results={}
for a in ('A','D1'):
    h=O/a;h.mkdir()
    b=P/'proof/trial-v2'/a
    k=K['arms'][a];x=A[a]
    E=dict(RESET_RUN=str(h),RESET_INPUT=str(I),SRAM_VIEWS=str(V),PLACED_ODB=str(b/'trial.odb'),CLOCK_SDC=str(SDC),
        RESET_TREE_NETS=str(b/'verified-tree.txt'),TARGET_NET=x['net'],TARGET_DRIVER=x['driver'],
        TARGET_SINK_COUNT=str(x['sink_count']),RESET_NET_COUNT=str(x['reset_nets']),FROZEN_Q=k['from'].split('/')[0],
        FROZEN_D=k['to'].split('/')[0],SRAM_ARCS_TCL=str(P/'sram_arcs.tcl'),
        INPUT_DB=str(h/'trial.odb'),ROOT_FF=k['root'],HISTORY_PIN=k['history'],SETUP_CENSUS='1',
        OLD_Q=k['from'],OLD_D=k['to'],OLD_THROUGH1=k['through1'],OLD_THROUGH2=k['through2'])
    status=dict()
    step='one_treatment'
    try:
        print(a,step,flush=True)
        s=run(base+[H/'treat.tcl'],E,180,h/'treat.log','DIRECTED_TRIAL_READY')
        status[step]='complete'
        step='structural_guard'
        print(a,step,flush=True)
        s=run([sys.executable,'-B',H/'contract.py',h,b,P/'proof'/a,I/'cells-ss.lib',a,H/'audit.json',
               D/'observed/preflight.json'],{},120,h/'contract.json')
        need(json.loads(s)['contraction']=='PASS','contraction failed')
        status[step]='complete'
        step='one_report'
        print(a,step,flush=True)
        s=run(base+[H/'measure.tcl'],E,240,h/'rc.log','TIMING_SCREEN_COMPLETE')
        need('DIRECTED_LOCAL_NOR_COMPLETE' in s and 'CENSUS_COMPLETE' in s and
             re.findall(r'^clk\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$',s,re.M)==[('10.00','0.00','5.00')],'did not print guarded exact 10ns results')
        status[step]='complete'
    except subprocess.TimeoutExpired as e:
        status[step]='timeout_unknown'
    except (subprocess.CalledProcessError,ValueError) as e:
        status[step]='rejected_no_retry'
        (h/'status.txt').write_text(str(e).replace(str(H),'<scripts>').replace(str(O),'<output>')+'\n')
    finally:
        check(b/'trial.odb',k['odb'])
        check(b/'trial.def',k['def'])
        check(b/'verified-tree.txt',k['tree'])
        check(SDC,K['sdc_10ns_sha256'])
    results[a]={'steps':status,'prior_unmodified':True,'log_sha256':{f.name:sha(f) for f in (h/'rc.log',h/'treat.log',h/'contract.json') if f.exists()}}
    (O/'execution.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
    print(a,status,flush=True)
