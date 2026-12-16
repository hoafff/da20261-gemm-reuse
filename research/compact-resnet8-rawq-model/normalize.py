"""Normalize the offline model report only; no simulator invocation."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import hashlib,json,re,runpy,sys
assert __debug__
cut=Path(__file__).resolve().parent
model=cut/'model_portable_v1.py'
assert hashlib.sha256(model.read_bytes()).hexdigest()=='ed1374106a83ade69f144aa93b617b17bbea6516ba3b70106e1d07282f9463c0'
capture=StringIO()
with redirect_stdout(capture):
 runpy.run_path(str(model),run_name='__main__')
log=capture.getvalue()
m=re.findall(r'^II (\d+): DONE\+tail \[\((\d+), (\d+)\), \((\d+), (\d+)\)\], ticks (\d+), \+200=(\d+), vs D1 [\d.\-]+%, vs CPU [\d.\-]+%$',log,re.M)
assert [int(r[0]) for r in m]==[1,3,8,16,24,32,40,48,64]
rows={}
for i,s0,p0,s1,p1,t,g in map(lambda row:map(int,row),m):
 assert t==7958+608+s0+p0+s1+p1+2874+94 and g==t+200
 rows[str(i)]=dict(launch_done=[s0,s1],post_done=[p0,p1],modeled_cycles=t,plus_200_mode_setup_sensitivity=g,
                         delta_vs_D1=40650-t,delta_vs_CPU=59028-t,clears_10pct_with_sensitivity=g<=36585)
post=[r for r in log.splitlines() if r.startswith(('held stress','fault probe','reset probe','bounded arbiter'))]
assert len(post)==15 and post[0]=='bounded arbiter transitions 15600'
data=dict(scope='Calibrated offline timing/credit model per active job, not RTL, STA or power.',
 baseline=dict(source='Chelsea strip M16 new Qpack',measured_CPU_cycles=59028,measured_D1_cycles=40650,
               baseline_exact_trace_per_job=dict(DMA_accepts=592,DMA_returns=592,C_panel_acks=4,ABX_rows=1914,active_CPU_P0_accepts=1,active_cycles=1913),
               mode_predictor=dict(CPU_first_P0_offer_relative_launch=8,first_status=18,status_period=7,post_successful_status_ticks=101),
               pipeline=dict(pack=7958,setup=608,launch_done=3826,post_done=206,quant_and_write=25084,readback_and_hash=2874,control_and_tail=94)),
 candidate=dict(keeps=['raw C32','all Q8 words','post-completion CPU memory readback and h33'],
                port=dict(physical_P0=1,E1_accepted_DMA_debt_max=1,metadata_words_per_panel=24,metadata_cache_bits=768,
                          new_Q_assembly_partial_bytes_max=3,new_Q_pending_slots=1,scalar_inflight_max=1),
                DMA_words_by_role=dict(A=224,B=448,C=512,meta=192,Q=128),
                charged_Q_readback_words=128,unchanged_consumer_charge=2874,
                included_mode_setup_change=0,extra_mode_cost_sensitivity=200,
                mode_setup_note='200 is a sensitivity assumption, not a trace measurement, not a guarantee.',
                abstract_cases=post,rows=rows))
print(json.dumps(data,indent=2,ensure_ascii=True))
