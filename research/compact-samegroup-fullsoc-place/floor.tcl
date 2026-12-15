# Geometry-only feasibility. Never invoke PDN, CTS, repair or routing.
set out $::env(PLACE_RUN)
set expectedCount $::env(CELL_COUNT)
set input $::env(PLACE_INPUT)
foreach f {tech.lef cells.lef physical.lef operand.lef system.lef} {
    read_lef [file join $input $f]
}
read_liberty [file join $input cells-ss.lib]
read_verilog $::env(NETLIST)
link_design r4_soc
read_sdc [file join $input r4_soc.sdc]
puts "SCOPE geometry-only: no pads, PDN, repair, CTS, routing, parasitics or STA."
set db [ord::get_db]
set block [ord::get_db_block]
set dbu [$block getDbUnitsPerMicron]
if {$dbu!=1000} {error "unexpected DBU"}
set all [$block getInsts]
if {[llength $all]!=$expectedCount+9} {error "incorrect mapped instance count"}
set bank sky130_sram_2kbyte_1rw1r_32x512_8
set op sram22_128x32m4w8
initialize_floorplan -die_area {0 0 3000 1550} -core_area {30 30 2970 1520} -site CoreSite
make_tracks

set mac [open [file join $out macros.tsv] w]
set mpt [open [file join $out macro-pins.tsv] w]
set names [dict create $bank 0 $op 0]
set sig_names {};set pg_names {};set clocks 0
foreach inst $all {
    set master [$inst getMaster]
    if {[$master getType] ne "BLOCK"} continue
    set name [$inst getName]
    set model [$master getName]
    dict incr names $model
    if {$model eq $bank} {
        set clean [string map [list "\\" ""] $name]
        if {![regexp {banks\[([0-7])\]} $clean -> i]} {error "unknown system bank index"}
        set x [expr {64+728*($i%4)}]
        set y [expr {$i<4 ? 76 : 1044}]
        set orient [expr {$i<4 ? "MX" : "R0"}]
    } elseif {$model eq $op} {
        set x 68
        set y 676.130
        set orient R0
    } else {error "unexpected block $model"}
    $inst setOrient $orient
    $inst setLocation [ord::microns_to_dbu $x] [ord::microns_to_dbu $y]
    $inst setPlacementStatus LOCKED
    set box [$inst getBBox]
    puts $mac [join [list $name $model [$inst getOrient] [$box xMin] [$box yMin] [$box xMax] [$box yMax] [$inst getPlacementStatus]] "\t"]
    foreach it [$inst getITerms] {
        set mt [$it getMTerm]
        set label [$mt getName]
        set s [$mt getSigType]
        set net [$it getNet]
        set boxes 0
        foreach mp [$mt getMPins] {
            foreach geom [$mp getGeometry] {
                if {[$geom xMax]<=[$geom xMin] || [$geom yMax]<=[$geom yMin]} {
                    error "empty macro pin shape on $name/$label"
                }
                incr boxes
            }
        }
        if {!$boxes} {error "pin missing LEF shape on $name/$label"}
        if {$s in {POWER GROUND}} {
            lappend pg_names [list $name $label]
            if {$net ne "NULL"} {error "unintended power connection"}
        } else {
            lappend sig_names [list $name $label]
            if {$net eq "NULL"} {error "unbound macro signal $name/$label"}
            if {$label in {clk clk0 clk1}} {
                if {[$net getName] ne "clk"} {error "clock pin not on clk"}
                incr clocks
            }
        }
        puts $mpt [join [list $name $model $label $s $boxes] "\t"]
    }
}
close $mac
close $mpt
if {[dict get $names $op]!=1 || [dict get $names $bank]!=8 ||
    [llength [lsort -unique $sig_names]]!=1063 || [llength [lsort -unique $pg_names]]!=18 || $clocks!=17} {
    error "incorrect macro/pin population: $names signals [llength $sig_names] pg [llength $pg_names] clocks $clocks"
}
puts "CHECK macros 9 signal_pins 1063 pg_pins_unconnected 18 macro_clock_pins 17"
cut_rows -halo_width_x 10 -halo_width_y 10
set rfd [open [file join $out rows.tsv] w]
foreach row [$block getRows] {
    set b [$row getBBox]
    puts $rfd [join [list [$row getName] [$b xMin] [$b yMin] [$b xMax] [$b yMax] [$row getOrient]] "\t"]
}
close $rfd
place_pin -pin_name clk -layer met3 -location {0 790} -force_to_die_boundary
place_pin -pin_name sys_rst_n -layer met3 -location {0 800} -force_to_die_boundary
place_pin -pin_name irq_gemm -layer met3 -location {3000 785} -force_to_die_boundary
set pfd [open [file join $out ports.tsv] w]
foreach term [$block getBTerms] {
    foreach bp [$term getBPins] {
        foreach box [$bp getBoxes] {
            puts $pfd [join [list [$term getName] [[$box getTechLayer] getName] [$box xMin] [$box yMin] [$box xMax] [$box yMax]] "\t"]
        }
    }
}
close $pfd
# Identical policy: materialize one geometry-only physical tie driver per sink.
set count 0
foreach {name cell} {one_ TIEHI zero_ TIELO} {
    set old [$block findNet $name]
    if {$old eq "NULL"} continue
    if {[llength [$old getBTerms]]} {error "constant net touches top port"}
    set master [$db findMaster $cell]
    if {$master eq "NULL"} {error "missing tie-cell abstract"}
    set n 0
    foreach sink [$old getITerms] {
        if {[[$sink getMTerm] getIoType] ne "INPUT"} {error "unexpected constant driver"}
        set n [expr {$n+1}]
        set tag tie_${cell}_$n
        set inst [odb::dbInst_create $block $master $tag]
        set wire [odb::dbNet_create $block ${tag}_Y]
        [$inst findITerm Y] connect $wire
        $sink connect $wire
        incr count
    }
    if {[llength [$old getITerms]]} {error "tie isolation incomplete"}
    odb::dbNet_destroy $old
}
puts "CHECK physical_tie_cells $count"
# Record both geometry and method parameters for independent comparison.
set rr [$block getCoreArea]
set dr [$block getDieArea]
foreach {kind b} [list CORE $rr DIE $dr] {
    puts "CHECK $kind [$b xMin] [$b yMin] [$b xMax] [$b yMax]"
}
set reset [$block findNet rst_n]
set oldReset [llength [$reset getITerms]]
puts "CHECK rst_n_net_ITerms_before $oldReset"
write_db [file join $out floorplan.odb]
write_def [file join $out floorplan.def]
puts "FLOORPLAN PREPARED"
