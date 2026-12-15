#!/usr/bin/env python3
from pathlib import Path
import hashlib,sys
O,V=[Path(a).resolve() for a in sys.argv[1:]]
H=Path(__file__).resolve().parent
def require(ok,msg):
    if not ok:raise ValueError(msg)
def source(p,w):
    b=p.read_bytes()
    require(hashlib.sha256(b).hexdigest()==w,'pinned prior source '+p.name)
    return b.decode()
def once(t,a,b):
    require(t.count(a)==1,'precise source anchor '+a)
    return t.replace(a,b)
T=source(O/'treat.tcl','ff00d91cd8e83e151243a7bd79a6daf336ece7e54a7bdb6d78783080aa52c3b1')
T=once(T,'read_sdc [file join $inputs r4_soc.sdc]','''read_sdc $::env(CLOCK_SDC)
if {[llength [get_clocks *]]!=1 || [llength [get_clocks clk]]!=1} {error "exactly one clock clk required"}''')
T=once(T,'    close $f; close $q; close $t','''    close $f; close $q; close $t
    set r [open [file join $dir [format "%s-rows.tsv" $kind]] w]
    foreach row [$block getRows] {
        set b [$row getBBox]
        puts $r [join [list [$row getName] [$b xMin] [$b yMin] [$b xMax] [$b yMax] [$row getOrient]] "\\t"]
    }
    close $r
    set f [open [file join $dir [format "%s-die.tsv" $kind]] w]
    set b [$block getDieArea]
    puts $f [join [list [$b xMin] [$b yMin] [$b xMax] [$b yMax]] "\\t"]
    close $f''')
T=once(T,'set net [$block findNet _029603_]\nif {$net eq "NULL" || [llength [$net getITerms]]!=362} {error "not the exact 361-sink target net"}','''set net [$block findNet $::env(TARGET_NET)]
set want [expr {$::env(TARGET_SINK_COUNT)+1}]
if {$net eq "NULL" || [llength [$net getITerms]]!=$want || [llength [$net getBTerms]]!=0} {error "not the exact admitted target"}''')
T=once(T,'if {$drivers ne {{_066244_ Y NOR2X1}}}', 'if {$drivers ne [list [list $::env(TARGET_DRIVER) Y NOR2X1]]}')
T=once(T,'if {[llength $treenames]!=123}','if {[llength $treenames]!=$::env(RESET_NET_COUNT)}')
T=once(T,'''set nor [$block findInst _066244_]
if {![dict exists $locked $nor]} {
    dict set locked $nor [$nor getPlacementStatus]
    $nor setPlacementStatus LOCKED
}''','''foreach s [list $::env(TARGET_DRIVER) $::env(FROZEN_Q) $::env(FROZEN_D)] {
    set inst [$block findInst $s]
    if {$inst eq "NULL"} {error "missing original frozen critical endpoint"}
    if {![dict exists $locked $inst]} {
        dict set locked $inst [$inst getPlacementStatus]
        $inst setPlacementStatus LOCKED
    }
}''')
T=once(T,'set one [get_nets _029603_]','set one [get_nets $::env(TARGET_NET)]')
T=once(T,'# Reset-only repair snapshot. Use the identical policy on the two matched geometries.','# Directed distribution-only pilot; immutable reset and other original cells.')
(H/'treat.tcl').write_text(T)
C=source(O/'contract.py','442af9592c222845958ccbb445b9a2c7418e6542553d680d47afa63443febe55')
C=once(C,'P,prior,place,lib=(Path(x) for x in sys.argv[1:])','''P,prior,place,lib=(Path(x) for x in sys.argv[1:5])
a=sys.argv[5]
A=json.loads(Path(sys.argv[6]).read_text())[a]
K=json.loads(Path(sys.argv[7]).read_text())['arms'][a]''')
C=once(C,"'37152bb94eeed64fb60f7dcd1fd490a561ec8537632311da6cbb0edc6291634b'","K['odb']")
C=once(C,"'08b9a2c323a5aa2ad5f67330a94bbc78c7ae1df3942fe4b0f1f16adc374bc8c2'","K['tree']")
C=once(C,"net='_029603_'\nsrc=('_066244_','Y')","net=A['net']\nsrc=(A['driver'],'Y')")
C=once(C,'len(sinks)==361',"len(sinks)==A['sink_count']")
C=once(C,"net=A['net']",'''need((P/'base-die.tsv').read_bytes()==(P/'trial-die.tsv').read_bytes(),'die geometry changed')
need((P/'base-rows.tsv').read_bytes()==(P/'trial-rows.tsv').read_bytes()==(place/'rows.tsv').read_bytes(),'rows differ')
net=A['net']''')
C=once(C,"fixed.add(src[0])","""need(len(fixed)==A['reset_instances'],'reset geometry universe')
fixed.update((src[0],A['endpoint_from'].split('/')[0],A['endpoint_to'].split('/')[0]))""")
C=once(C,"reset_geometry_preserved_instances=len(fixed)-1","reset_geometry_preserved_instances=A['reset_instances'], all_frozen_original_instances=len(fixed)")
C=once(C,"each_input=[]","each_input=[]\nnewpins=collections.defaultdict(list)\nfor kk,vv in q2.items():\n    if kk[0] in new:newpins[kk[0]].append((kk[1],vv[-1]))")
C=once(C,"for kk in q2 if kk[0]==n","for kk in q2 if kk[0]==n") if False else C
C=once(C,"all(kk[1] in ('A','Y') or q2[kk][-1]=='NULL' for kk in q2 if kk[0]==n)","all(leaf in ('A','Y') or wire=='NULL' for leaf,wire in newpins[n])")
(H/'contract.py').write_text(C)
M=source(V/'observed/measure_100mhz.tcl','8f7be75ef68d151add3b1a8279b1ae07461ced684ba62bce9388eddcf5fb3223')
M=once(M,'puts "TIMING_SCREEN_COMPLETE"','''puts "DIRECTED_LOCAL_NOR_CHECKS"
foreach pin {A B Y} {
    set what $::env(TARGET_DRIVER)/$pin
    set p [get_pins -quiet $what]
    if {[llength $p]!=1} {error "missing directed local pin"}
    set ns [get_nets -of_objects $p]
    if {[llength $ns]!=1} {error "no local directed net"}
    puts "DIRECTED_NOR_PIN $what [get_full_name [lindex $ns 0]]"
    report_check_types -max_slew -max_capacitance -net [lindex $ns 0] -format end -digits 6 -no_line_splits
}
puts "DIRECTED_LOCAL_NOR_COMPLETE"
puts "TIMING_SCREEN_COMPLETE"''')
(H/'measure.tcl').write_text(M)
