"""Standalone digital-boundary SDC draft. Never emits with a missing field."""
import json,math,struct,sys
from pathlib import Path

I=('load_valid','load_data')
S=I+('sys_rst_n',)
R=('load_ready','boot_run','boot_error','boot_timeout','result_valid','result_data')
O=R+('irq_gemm',)
MODES={'target12':12.,'kiwi16':16000/27}
REF=('owner','host_board_revision','clock_source_and_tolerance','cable_and_shifter',
     'pad_package_voltage','pvt_and_derates','reset_release_and_power','irq_load_and_probe',
     'single_boundary_partition','uncertainty_budget','pulse_width_limits')
CLOCK=('period_fast_ns','period_slow_ns','source_high_fraction','tx_phase_fraction','rx_phase_fraction',
       'C_min_ns','C_max_ns','Cf_min_ns','Cf_max_ns','high_required_ns','low_required_ns','pulse_guard_ns',
       'reset_low_guaranteed_ns','reset_low_required_ns')
def template(mode):
    if mode not in MODES:raise ValueError('unknown mode')
    return {'schema':'standalone-draft-1','kind':'EXTERNAL_REVIEW_ONLY','mode':mode,'boundary':'core_port',
        'refs':dict.fromkeys(REF),'clock':dict.fromkeys(CLOCK),
        'uncertainty_ns':{group:dict.fromkeys(('setup','hold')) for group in ('internal','inbound','outbound')},
        'release':'phase_referenced_rise_only','irq':'observation_only',
        'clk':dict.fromkeys(('slew_min_ns','slew_max_ns')),
        'inputs':{p:dict.fromkeys(('D_min_ns','D_max_ns','slew_min_ns','slew_max_ns')) for p in S},
        'outputs':{p:dict.fromkeys(('load_min_pf','load_max_pf')+
            (('P_min_ns','P_max_ns','S_F_ns','H_F_ns') if p in R else ())) for p in O}}

def check(b,synthetic=False):
    if type(b)!=dict or b.get('mode') not in MODES:raise ValueError('mode')
    model=template(b['mode'])
    if synthetic:model['kind']='SYNTHETIC_ONLY'
    defects=[]
    def walk(v,t,path):
        if type(t)==dict:
            if type(v)!=dict or v.keys()!=t.keys():defects.append(path+' missing/extra key');return
            for k,x in t.items():walk(v[k],x,path+'.'+k)
        elif t is not None:
            if t!=v:defects.append(path+' wrong contract')
        elif path.startswith('env.refs.'):
            ref=v.strip().upper() if type(v)==str else ''
            if len(ref)<5 or ref in {'PENDING','UNKNOWN','UNSET','REQUIRED'} or (
                 not synthetic and ref.startswith('SYNTHETIC')):defects.append(path)
        elif type(v) not in (int,float) or not math.isfinite(v) or abs(v)>=1e6 or (
              v<=0 and not path.endswith(('.S_F_ns','.H_F_ns'))):
            defects.append(path)
    walk(b,model,'env')
    if defects:raise ValueError('incomplete or invalid: '+', '.join(defects))
    c=b['clock'];t=c['period_fast_ns'];u=c['period_slow_ns']
    if not t<=MODES[b['mode']]<=u:raise ValueError('clock bounds do not contain reference period')
    for k in ('source_high_fraction','tx_phase_fraction','rx_phase_fraction'):
        if not 0<c[k]<1:raise ValueError('phase or duty')
    if b['mode']=='kiwi16' and [c[k] for k in ('source_high_fraction','tx_phase_fraction','rx_phase_fraction')]!=[.5,.5,7/16]:
        raise ValueError('KIWI phase: use only 8/16,8/16,7/16')
    for g in [c,b['clk'],*b['inputs'].values(),*b['outputs'].values()]:
        for k in g:
            if '_min_' in k and g[k]>g[k.replace('_min_','_max_')]:raise ValueError('reversed bounds: '+k)
    hi=t*c['source_high_fraction']
    high=hi+c['Cf_min_ns']-c['C_max_ns']-c['pulse_guard_ns']
    low=t-hi+c['C_min_ns']-c['Cf_max_ns']-c['pulse_guard_ns']
    if high<c['high_required_ns'] or low<c['low_required_ns']:raise ValueError('pulse envelope')
    if c['reset_low_guaranteed_ns']<max(c['reset_low_required_ns'],2*u):raise ValueError('reset pulse')
    return t,hi

def render(b,synthetic=False):
    t,hi=check(b,synthetic)
    c=b['clock']
    def f(x):return format(x,'.15g')
    tx=t*c['tx_phase_fraction'];rx=t*c['rx_phase_fraction']
    out=['# DRAFT ONLY: '+b['kind']+' / '+b['mode']+' / CORE ports, units ns pF.',
         '# No physical acceptance. Asynchronous assertion & POR separate. IRQ load only.']
    # Only rising edges of TX and RX are referenced. Validate the exact decimal
    # tokens to be emitted, not just the unformatted phase fraction. Reject
    # collapsed edges also under conservative binary32 rounding in ns or s.
    def fp32(x):return struct.unpack('!f',struct.pack('!f',x))[0]
    for name,rise,fall in [('ASIC',0,hi),('TX',tx,(t+tx)/2),('RX',rx,(t+rx)/2)]:
        rs,fs,ts=map(f,(rise,fall,t))
        for convert in (float,fp32,lambda x:fp32(x*1e-9),lambda x:fp32(fp32(x)*1e-9)):
            a,z,period=(convert(float(tok)) for tok in (rs,fs,ts))
            if not ((a==0 if name=='ASIC' else a>0) and a<z<period):
                raise ValueError('collapsed formatted waveform: '+name)
        port=' [get_ports clk]' if name=='ASIC' else ''
        out.append(f'create_clock -name {name} -period {ts} -waveform {{{rs} {fs}}}{port}')
    for d in ('min','max'):
        out.append(f'set_clock_transition -{d} {f(b["clk"]["slew_"+d+"_ns"])} [get_clocks ASIC]')
    for group,a,z in [('internal','ASIC','ASIC'),('inbound','TX','ASIC'),('outbound','ASIC','RX')]:
        for kind,v in b['uncertainty_ns'][group].items():
            out.append(f'set_clock_uncertainty -{kind} -from [get_clocks {a}] -to [get_clocks {z}] {f(v)}')
    for p in S:
        g=b['inputs'][p]
        rise=' -rise' if p=='sys_rst_n' else ''
        for d,j in [('min','max'),('max','min')]:
            slew=g['slew_'+d+'_ns']
            out.append(f'set_input_transition -{d} {f(slew)} [get_ports {p}]')
            x=g['D_'+d+'_ns']-c['C_'+j+'_ns']
            out.append(f'set_input_delay -clock [get_clocks TX]{rise} -{d} {f(x)} [get_ports {p}]')
    for p in O:
        g=b['outputs'][p]
        for d in ('min','max'):
            out.append(f'set_load -{d} {f(g["load_"+d+"_pf"])} [get_ports {p}]')
            if p in R:
                x=c['C_'+d+'_ns']+g['P_'+d+'_ns']+(g['S_F_ns'] if d=='max' else -g['H_F_ns'])
                out.append(f'set_output_delay -clock [get_clocks RX] -{d} {f(x)} [get_ports {p}]')
    return '\n'.join(out)+'\n'

def unique(items):
    if len(items)!=len(dict(items)):raise ValueError('duplicate key')
    return dict(items)
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='template':
        print(json.dumps(template(sys.argv[2]),indent=2))
    elif len(sys.argv)==3 and sys.argv[1]=='render':
        try:out=render(json.loads(Path(sys.argv[2]).read_text(),object_pairs_hook=unique))
        except (ValueError,TypeError,OverflowError) as e:raise SystemExit('NO SDC: '+str(e))
        sys.stdout.write(out)
    else:raise SystemExit('draft.py template target12|kiwi16  OR  draft.py render supplied.json')
