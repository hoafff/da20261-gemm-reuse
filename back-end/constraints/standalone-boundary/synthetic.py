"""Reserved fake numbers exercise parsing and sign conventions, NOT measurements."""
from draft import template,MODES,render

def dummy(mode):
    b=template(mode);b['kind']='SYNTHETIC_ONLY'
    for k in b['refs']:b['refs'][k]='SYNTHETIC FIXTURE; NEVER APPLY'
    t=MODES[mode]
    b['clock'].update(period_fast_ns=t,period_slow_ns=t*1.01,source_high_fraction=.5,
        tx_phase_fraction=(.5 if mode=='kiwi16' else .375),rx_phase_fraction=(7/16 if mode=='kiwi16' else .625),
        C_min_ns=.375,C_max_ns=.625,Cf_min_ns=.35,Cf_max_ns=.65,high_required_ns=.4,low_required_ns=.4,
        pulse_guard_ns=.1,reset_low_guaranteed_ns=t*4,reset_low_required_ns=.45)
    b['clk'].update(slew_min_ns=.2,slew_max_ns=.31)
    for i,g in enumerate(b['inputs'].values()):
        g.update(D_min_ns=.22+i*.04,D_max_ns=.81+i*.04,slew_min_ns=.22,slew_max_ns=.44)
    for i,g in enumerate(b['outputs'].values()):
        g.update(load_min_pf=.003+i*.001,load_max_pf=.011+i*.001)
        if 'P_min_ns' in g:g.update(P_min_ns=.19+i*.02,P_max_ns=.91+i*.02,S_F_ns=.2,H_F_ns=.66)
    for i,g in enumerate(b['uncertainty_ns'].values()):g.update(setup=.08+i*.02,hold=.04+i*.01)
    return b
