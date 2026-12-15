# Directed distribution-only pilot; immutable reset and other original cells.
set root $::env(RESET_RUN)
set inputs $::env(RESET_INPUT)
set view $::env(SRAM_VIEWS)
set op sram22_128x32m4w8
set bank sky130_sram_2kbyte_1rw1r_32x512_8
read_liberty [file join $inputs cells-ss.lib]
read_liberty [file join $view $op ${op}_ss_100C_1v60.lib]
read_liberty [file join $view $bank ${bank}_TT_1p8V_25C.lib]
read_db $::env(PLACED_ODB)
read_sdc $::env(CLOCK_SDC)
if {[llength [get_clocks *]]!=1 || [llength [get_clocks clk]]!=1} {error "exactly one clock clk required"}
set block [ord::get_db_block]
proc snapshot {dir kind block} {
    set f [open [file join $dir ${kind}-pins.tsv] w]
    set q [open [file join $dir ${kind}-places.tsv] w]
    set t [open [file join $dir ${kind}-ports.tsv] w]
    foreach i [$block getInsts] {
        set n [$i getName]
        set master [[$i getMaster] getName]
        set b [$i getBBox]
        puts $q [join [list $n $master [$i getPlacementStatus] [$i getOrient] [$b xMin] [$b yMin] [$b xMax] [$b yMax]] "\t"]
        foreach it [$i getITerms] {
            set p [$it getMTerm]
            set v [$it getNet]
            if {$v ne "NULL"} {set v [$v getName]}
            puts $f [join [list $n $master [$p getName] [$p getIoType] [$p getSigType] $v] "\t"]
        }
    }
    foreach p [$block getBTerms] {
        set n [$p getNet]
        if {$n ne "NULL"} {set n [$n getName]}
        foreach g [$p getBPins] {
            foreach b [$g getBoxes] {
                puts $t [join [list [$p getName] [$p getIoType] $n [[$b getTechLayer] getName] [$b xMin] [$b yMin] [$b xMax] [$b yMax]] "\t"]
            }
        }
    }
    close $f; close $q; close $t
    set r [open [file join $dir [format "%s-rows.tsv" $kind]] w]
    foreach row [$block getRows] {
        set b [$row getBBox]
        puts $r [join [list [$row getName] [$b xMin] [$b yMin] [$b xMax] [$b yMax] [$row getOrient]] "\t"]
    }
    close $r
    set f [open [file join $dir [format "%s-die.tsv" $kind]] w]
    set b [$block getDieArea]
    puts $f [join [list [$b xMin] [$b yMin] [$b xMax] [$b yMax]] "\t"]
    close $f
}
set net [$block findNet $::env(TARGET_NET)]
set want [expr {$::env(TARGET_SINK_COUNT)+1}]
if {$net eq "NULL" || [llength [$net getITerms]]!=$want || [llength [$net getBTerms]]!=0} {error "not the exact admitted target"}
set drivers {}
foreach i [$net getITerms] {
    if {[[$i getMTerm] getIoType] eq "OUTPUT"} {
        lappend drivers [list [[$i getInst] getName] [[$i getMTerm] getName] [[[$i getInst] getMaster] getName]]
    }
}
if {$drivers ne [list [list $::env(TARGET_DRIVER) Y NOR2X1]]} {error "incorrect target driver identity: $drivers"}
snapshot $root base $block

# Preserve the complete physical reset tree, including all original endpoints.
set treefile [open $::env(RESET_TREE_NETS) r]
set treenames [split [string trim [read $treefile]] \n]
close $treefile
if {[llength $treenames]!=$::env(RESET_NET_COUNT)} {error "reset tree not the admitted checkpoint"}
set locked [dict create]
foreach s $treenames {
    set rnet [$block findNet $s]
    if {$rnet eq "NULL" || $rnet eq $net} {error "bad reset net list"}
    foreach it [$rnet getITerms] {
        set inst [$it getInst]
        if {![dict exists $locked $inst]} {
            dict set locked $inst [$inst getPlacementStatus]
            $inst setPlacementStatus LOCKED
        }
    }
}
foreach s [list $::env(TARGET_DRIVER) $::env(FROZEN_Q) $::env(FROZEN_D)] {
    set inst [$block findInst $s]
    if {$inst eq "NULL"} {error "missing original frozen critical endpoint"}
    if {![dict exists $locked $inst]} {
        dict set locked $inst [$inst getPlacementStatus]
        $inst setPlacementStatus LOCKED
    }
}
puts "FROZEN_EXISTING_INSTANCES [dict size $locked]"
set allowed {BUFX2 BUFX4 BUFX8 BUFX16 CLKBUFX2 CLKBUFX4 CLKBUFX8}
set excluded {}
foreach c [get_lib_cells */*] {
    set n [lindex [split [get_full_name $c] /] end]
    if {$n ni $allowed} {lappend excluded $c}
}
if {[llength $excluded] < 100} {error "fail-closed non-buffer replacement exclusion"}
set_dont_use $excluded
puts "TRIAL NONBUF_EXCLUDED [llength $excluded]"
set before [llength [$block getInsts]]
set_max_fanout 32 [current_design]
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
estimate_parasitics -placement
set one [get_nets $::env(TARGET_NET)]
if {[llength $one]!=1} {error "not a unique timing net"}
rsz::repair_net_cmd [lindex $one 0] 0.0005 0 0
set extra [expr {[llength [$block getInsts]]-$before}]
puts "TRIAL INSERTED $extra"
write_db [file join $root pending.odb]
if {$extra<1 || $extra>64} {error "directed buffer budget 1..64"}
detailed_placement -max_displacement {25 25}
dict for {inst orig} $locked {
    $inst setPlacementStatus $orig
}
check_placement -verbose
snapshot $root trial $block
write_db [file join $root trial.odb]
write_def [file join $root trial.def]
puts "DIRECTED_TRIAL_READY"

