#!/usr/bin/env python3
"""Derive 3-arm method from the pinned previously validated Tcl recipes."""
from pathlib import Path
from hashlib import sha256
import re,sys
H=Path(__file__).resolve().parent
P,Q,R=(Path(x).resolve() for x in sys.argv[1:4])
def src(path,digest):
    q=path.read_bytes();assert sha256(q).hexdigest()==digest,(path,sha256(q).hexdigest())
    return q.decode()
def put(n,s):
    with (H/n).open('x') as f:f.write(s)
def rep(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
for n,p,h in [
    ('floor.tcl',P,'fee21869b63d505cd0b00321d3d54e46b50ceeefb048258f8b44d03906df38e8'),
    ('place-only.tcl',P,'9abd389c652e2c0446ce54e0a99b02c9bbbe38262f5c3387cf96c50a74d58675'),
    ('repair-v2.tcl',Q,'0d2c7fe2e43a029573ce9cf9f064ae9b771a98e0ce81d15ce41124f957ec4439'),
    ('r4_soc.sdc',R,'4d5fd09f8dc23086f988590cce87db5c7fb7c3482658966cacfe860d50a11404'),
    ('sram_arcs.tcl',R,'1260ed05f0e22e4de59ea2e32579bb0bf514c7ccf8da75b269085841846ca6eb'),
    ('tech-manifest.tsv',R,'9cb272993e93aac4aa2b380c002b95e3b919670ea290213e881b2874d1ec0b1b'),
    ('views.sha256',R,'f188b39eab50a44a81aa37b3a8e5b8f66adc8fbe867d8dfdbf7dc360d400ce61')]:
    put(n,src(p/n,h))
s=src(P/'check_geometry.py','ee96fa1d63f2fd4c15f8e4ebbdc044045dc0cfe5a908ebbdb1d15b8e458206bd')
s=rep(s,"arms=('r32','r23-shared')","arms=('A','D0','D1')")
s=rep(s,"patterns['r32']==patterns['r23-shared']","patterns['A']==patterns['D0']==patterns['D1']")
put('check_geometry.py',s)
s=src(P/'check_rows.py','5360ec3f44194d51d42b4f26c95f22b80a60b06e2fb4a0799fbac10386db0234')
s=rep(s,"for arm in ('r32','r23-shared'):","for arm in ('A','D0','D1'):")
s=rep(s,"need(out['r32']['mapped_cells']==55284 and out['r23-shared']['mapped_cells']==52387,'exact pair sizes')",
        "need([out[x]['mapped_cells'] for x in ('A','D0','D1')]==[55284,55573,56211],'exact A/D0/D1 map sizes')")
put('check_rows.py',s)
s=src(Q/'check_trial_rows.py','7aaae8133aed0605345781fa33ad8dc92c9a9a42a4d45fcdc4654c8e56378d9e')
put('check_trial_rows.py',rep(s,"for arm in ('r32','r23-shared'):","for arm in ('A','D0','D1'):"))
s=src(Q/'contract.py','87f6482e52be081770e35a61925f97eacdb5e669ef08841a789a8f884b08ccbb')
start=s.index('cfg={');end=s.index('# Accept',start)
s=s[:start]+"""p=pair_place/'sealed-contract.json'
lock=json.loads(p.read_text())
need([lock[a]['reset_sinks'] for a in ('A','D0','D1')]==[3019,3021,3018],'locked mapped original sink counts')
cfg={a:(lock[a]['placed_odb_sha256'],lock[a]['reset_sinks']) for a in ('A','D0','D1')}
"""+s[end:]
s=rep(s,"    bytype=Counter(trialpos[n][0] for n in new)","""    need(max(netloads.values())<=32,'post-reset fanout bound failed; no timing credit')
    bytype=Counter(trialpos[n][0] for n in new)""")
put('contract.py',s)
s=src(Q/'measure.tcl','d19f9b6c676368495ef8d4ae6fac22a7825fd953da8b1e5136c06d64b034fbc3')
s=rep(s,'check_setup -no_input_delay -no_output_delay -unconstrained_endpoints -verbose',
       'check_setup -no_input_delay -no_output_delay -no_clock -multiple_clock -unconstrained_endpoints -verbose')
s=rep(s,'brief global_max -path_delay max\nbrief global_min -path_delay min\n','')
s=rep(s,'brief ${s}_${d} -from [set $s] -to [set $d] -path_delay max',
       'brief ${s}_${d} -from [set $s] -to [set $d] -path_group clk -path_delay max')
s=rep(s,'report_tns -digits 6\n',"""if {$::env(HISTORY_PIN) ne ""} {
    set endpoint [get_pins -quiet $::env(HISTORY_PIN)]
    if {[llength $endpoint]!=1} {error "mapped history endpoint missing"}
    brief history_setup -to $endpoint -path_group clk -path_delay max
    brief history_hold -to $endpoint -path_group clk -path_delay min
}
report_tns -digits 6
if {$::env(SETUP_CENSUS) eq "1"} {
    set found [find_timing_paths -path_group clk -path_delay max -group_count 14000 -endpoint_count 1 -unique_paths_to_endpoint]
    set n [llength $found]
    if {$n<7000 || $n>=14000} {error "clock endpoint census absent or truncated"}
    puts "CENSUS_ENTRIES $n"
    foreach p $found {
        set ep [get_property $p endpoint]
        puts "CENSUS [get_full_name $ep] [format %.12g [get_property $p slack]]"
    }
    puts "CENSUS_COMPLETE"
}
""")
put('measure.tcl',s)
