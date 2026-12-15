#!/usr/bin/env python3
"""Re-key the exact accepted placement/reset method to the three sealed factorial graphs."""
from pathlib import Path
from hashlib import sha256
import sys
Q=Path(sys.argv[1]);H=Path(__file__).resolve().parent
def src(n,digest=None):
    b=(Q/n).read_bytes()
    if digest:assert sha256(b).hexdigest()==digest,n
    return b.decode()
def put(n,s):
    path=H/n
    if path.exists():assert path.read_text()==s,n
    else:
        with path.open('x') as f:f.write(s)
def edit(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
arm="('W32on','W23off','W23on')"
def keyed(s):
    assert s.count("('A','D0','D1')") in (1,2)
    return s.replace("('A','D0','D1')",arm)
for n,dig in {
    'floor.tcl':'fee21869b63d505cd0b00321d3d54e46b50ceeefb048258f8b44d03906df38e8',
    'place-only.tcl':'9abd389c652e2c0446ce54e0a99b02c9bbbe38262f5c3387cf96c50a74d58675',
    'repair-v2.tcl':'0d2c7fe2e43a029573ce9cf9f064ae9b771a98e0ce81d15ce41124f957ec4439',
    'sram_arcs.tcl':'1260ed05f0e22e4de59ea2e32579bb0bf514c7ccf8da75b269085841846ca6eb',
    'r4_soc.sdc':'4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404',
    'tech-manifest.tsv':'9cb272993e93aac4aa2b380c002b95e3b919670ea290213e881b2874d1ec0b1b',
    'views.sha256':'f188b39eab50a44a81aa37b3a8e5b8f66adc8fbe867d8dfdbf7dc360d400ce61'
}.items():put(n,src(n,dig))
s=keyed(src('check_geometry.py','350a1e78d8577d92845f8164c526ac8b6416112e727da8d4783f29d7bf6607d8'))
put('check_geometry.py',edit(s,"patterns['A']==patterns['D0']==patterns['D1']","patterns['W32on']==patterns['W23off']==patterns['W23on']"))
s=keyed(src('check_rows.py','a1fcab399052883373ef81cfd7a39009670d90d425c165a085ea67da2468f27d'))
put('check_rows.py',edit(s,'[55284,55573,56211]','[56211,52244,52715]'))
put('check_trial_rows.py',keyed(src('check_trial_rows.py','07653f32079ca8475bdeff084b3392afdd7e374fd86880c0f964f7d2a45010f4')))
s=src('contract.py','5b7844bdb4f24e74648a4725009fb28e07da94de02f66bc5eaad1d067f7f01fb')
s=s.replace("('A','D0','D1')",arm)
put('contract.py',edit(s,'[3019,3021,3018]','[3018,2996,2998]'))
s=src('measure.tcl','a3fe0f02fd1240b843852a08aea0d3ad9d06f9563f6adcbdcdeaf57a9f5c4f0a')
k=s.index('if {$::env(SETUP_CENSUS) eq "1"}')
l=s.index('set fd [open',k)
s=s[:k]+'''if {$::env(SETUP_CENSUS) eq "1"} {
    foreach {sense label} {max SETUP min HOLD} {
        set found [find_timing_paths -path_group clk -path_delay $sense -group_count 14000 -endpoint_count 1 -unique_paths_to_endpoint]
        set n [llength $found]
        if {$n<7000 || $n>=14000} {error "$label clock endpoint census absent or truncated"}
        puts "CENSUS_${label}_ENTRIES $n"
        foreach p $found {
            set ep [get_property $p endpoint]
            puts "CENSUS_$label [get_full_name $ep] [format %.12g [get_property $p slack]]"
        }
        puts "CENSUS_${label}_COMPLETE"
    }
}
'''+s[l:]
put('measure.tcl',s)
s=keyed(src('run.py','96e257da7f8f34a9dfd2ca89f77aa3e1618dac5fc0ad6c33d368434225afd101'))
a=s.index('pins={');b=s.index('def h(',a)
s=s[:a]+'''pins={
  'W32on':'2500ec77e33a03be036d8c0aa82e7a36b95d88e528fbcbcb9a1c149cb747359f',
  'W23off':'37ba8542fb12ad0f9a8ec2a50b84c302d293e7bd8edb4652d8d5908ad6b0c6cc',
  'W23on':'5d5ab02d94cd28497232ea4c99cbc3ffd0a46b09f7a2c52fced474d2c6679693'}
'''+s[b:]
s=edit(s,'5c0c354e16181113142f69673946ab0972851169c61060df86782b27bc98da23',
         '8cf73c5b81c9885c3c319fb9bba501bf24b2a5c0c6563b1de7820fa52244019d')
s=edit(s,'dc2c18c83560e37e7c4a896caff51e29f7af825d15660f2dee3292b0e04af893',
         'f94216d3e91c61ffbce4465be59db193a6ad67bfa9ab19e5ee73f082d517f3b6')
s=edit(s,"[lock[a] for a in arms]==j['arm_summaries']", "[lock[a] for a in arms]==[row for row in j['arm_summaries'] if row['arm'] in arms]")
s=edit(s,'[55284,55573,56211]','[56211,52244,52715]')
s=edit(s,'[3019,3021,3018]','[3018,2996,2998]')
s=edit(s,"need(lock['D1']['history_state'][0]['inst']=='_111627_' and not (lock['A']['history_state'] or lock['D0']['history_state']),\n     'exact replacement endpoint only in D1')",
       "need(lock['W32on']['history_state'][0]['inst']=='_111627_' and lock['W23on']['history_state'][0]['inst']=='_104635_' and not lock['W23off']['history_state'],\n     'exact replacement endpoints in enabled arms')")
s=edit(s,"'HISTORY_PIN':'_111627_/D' if a=='D1' else '',",
       "'HISTORY_PIN':(lock[a]['history_state'][0]['inst']+'/D') if a.endswith('on') else '',")
put('run.py',s)
