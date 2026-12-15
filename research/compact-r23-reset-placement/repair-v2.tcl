# Reset-only repair snapshot. Use the identical policy on the two matched geometries.
set root $::env(RESET_RUN)
set inputs $::env(RESET_INPUT)
set view $::env(SRAM_VIEWS)
set op sram22_128x32m4w8
set bank sky130_sram_2kbyte_1rw1r_32x512_8
read_liberty [file join $inputs cells-ss.lib]
read_liberty [file join $view $op ${op}_ss_100C_1v60.lib]
read_liberty [file join $view $bank ${bank}_TT_1p8V_25C.lib]
read_db $::env(PLACED_ODB)
read_sdc [file join $inputs r4_soc.sdc]
set block [ord::get_db_block]
set reset [$block findNet rst_n]
if {$reset eq "NULL"} {error "no explicit internal rst_n"}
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
}
snapshot $root base $block
set before [llength [$block getInsts]]
set wires [get_nets rst_n]
if {[llength $wires]!=1} {error "ambiguous reset name"}
puts "REPAIR INPUT rst_n ITerms [llength [$reset getITerms]]"
# The design-wide fanout parameter is an objective in this disposable repair process.
# It is not saved as a timing constraint; measure later in a fresh process with original SDC.
set_max_fanout 32 [current_design]
# Keep the original reset synchronizer master; gate reclocking/replacement is out of scope.
set excluded [get_lib_cells -quiet */DFF*]
if {[llength $excluded]<4} {error "FF exclude set is missing"}
set_dont_use $excluded
puts "REPAIR DONT_USE_FF_CLASSES [llength $excluded]"
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
estimate_parasitics -placement
rsz::repair_net_cmd [lindex $wires 0] 0.0005 0 0
set after [llength [$block getInsts]]
puts "REPAIR INSERTED [expr {$after-$before}]"
# Save candidate even if later audit rejects it. This output is never an accepted checkpoint.
write_db [file join $root pending-repair.odb]
if {$after<=$before || $after-$before>256} {
    snapshot $root trial $block
    error "buffer count guard (1..256)"
}
detailed_placement
check_placement -verbose
snapshot $root trial $block
write_db [file join $root trial.odb]
write_def [file join $root trial.def]
puts "RESET_TRIAL_READY"

