"""Read published compact evidence only. No CAD or external library required."""
import json,sys
if not __debug__:raise RuntimeError('Assertions required')
P=json.load(open(sys.argv[1]))['evidence']
Q={}
for arm,t in P.items():
 data=t['census']; slots={a:b for a,p,b in data}; assert len(data)==len(set(p for a,p,b in data))==len(slots)==2176
 assert set(slots)=={f'core.accum[{r}][{j}]' for r in range(16) for j in range(128)} | {f'core.remain[{j}]' for j in range(128)}
 z=Q[arm]={'endpoint_count':len(slots),'class_summaries':{},'path_summary':{}}
 for g in ['accum','remain']:
  ss=[v for n,v in slots.items() if g in n]
  z['class_summaries'][g]=dict(count=len(ss),negative=sum(x<0 for x in ss),mean_ns=round(sum(ss)/len(ss),6),min_ns=min(ss))
  if arm=='D1local':
   p={a:b for a,k,b in P['D1base']['census']};d=[v-p[n] for n,v in slots.items() if g in n]
   z['class_summaries'][g]['change_vs_D1base_ns']=dict(improved=sum(x>0 for x in d),regressed=sum(x<0 for x in d),minimum=round(min(d),6),maximum=round(max(d),6),mean=round(sum(d)/len(d),6))
 T=t['paths']
 for name,pp in T.items():
  data=pp['points'];delay=sum(x[2] for x in data);heavy=[x for x in data if x[1] and x[1]>=128];added=sum(x[2] for x in heavy)
  z['path_summary'][name]=dict(start_alias=pp['start'][0],end_alias=pp['end'][0],slack_ns=pp['slack_ns'],delay_excluding_launch_phase_ns=round(delay,6),fanout_ge128_points=len(heavy),fanout_ge128_sum_ns=round(added,6),fanout_ge128_fraction_pct=round(added/delay*100,4),fanout_ge128_also_global_overcap=sum(x[4] is not None for x in heavy),fanout_ge128_path_slew_above_2ns=sum(x[3]>2 for x in heavy))
 ret0,ret1=T['p0Q_regD'],T['p1Q_regD']
 assert ret0['end']==ret1['end']==['cpu.u_stage_if.next_lookup[31]']
 def pairs(r):return [(a[0],b[0],b[2]) for a,b in zip(r['points'],r['points'][1:])]
 tails=list(zip(*[list(reversed(pairs(r))) for r in [ret0,ret1]]))
 count=next((i for i,(a,b) in enumerate(tails) if a[:2]!=b[:2]),len(tails))
 Z=z['P0_P1_worst_return_common_suffix']={'output_pin_pair_count':count,'delay_increment_sum_ns':[round(sum(v[port][2] for v in tails[:count]),6) for port in (0,1)]}
 Z['intersection_pins_with_global_setup']=[len(set(x[0] for x in T['setup']['points']) & set(x[0] for x in r['points'])) for r in (ret0,ret1)]
print(json.dumps(Q,sort_keys=True,indent=2))

