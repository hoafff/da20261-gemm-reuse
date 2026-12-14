set view $::env(SCREEN)
set db $::env(INPUT_DB)
set stage $::env(STAGE)
set technology back-end/tech/sky130/
set mem $::env(SRAM_VIEWS)
set operand sram22_128x32m4w8
set bank sky130_sram_2kbyte_1rw1r_32x512_8
if {$view eq "alltt"} {
    read_liberty ${technology}lib/sky130_tt_1.8_25_nldm.lib
    read_liberty [file join $mem $operand ${operand}_tt_025C_1v80.lib]
} elseif {$view eq "mixed"} {
    read_liberty ${technology}lib/sky130_ss_1.62_125_nldm.lib
    read_liberty [file join $mem $operand ${operand}_ss_100C_1v60.lib]
} else {error "Not a defined timing screen"}
read_liberty [file join $mem $bank ${bank}_TT_1p8V_25C.lib]
source ../reference/sram_arcs.tcl
check_sram_arcs
read_db $db
read_sdc back-end/constraints/r4_soc.sdc
set_propagated_clock [all_clocks]
set_routing_layers -signal met1-met5 -clock met2-met5
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
if {$stage eq "global_route"} {estimate_parasitics -global_routing} elseif {$stage eq "cts"} {estimate_parasitics -placement} else {error "Unsupported checkpoint"}
puts "SCREEN $view $stage"
set block [ord::get_db_block]
set dbu [$block getDbUnitsPerMicron]
foreach type {Die Core} {
    set rect [$block get${type}Area]
    puts "REGION $type [$rect xMin] [$rect yMin] [$rect xMax] [$rect yMax] DBU $dbu"
}
set totals [dict create]
foreach inst [$block getInsts] {
    set master [$inst getMaster]
    set key [list [$master getType] [$master getName] [$master getWidth] [$master getHeight]]
    dict incr totals $key
}
dict for {key count} $totals {puts "AREA $key $count"}
report_design_area
set cells0 [get_cells -hierarchical -quiet -filter "ref_name == $operand" *]
set cells1 [get_cells -hierarchical -quiet -filter "ref_name == $bank" *]
if {[llength $cells0]!=1 || [llength $cells1]!=8} {error "wrong memory population"}
set opQ {}; set opD {}; set sysQ0 {}; set sysQ1 {}; set sysD0 {}; set sysD1 {}; set clocks {}
foreach pin [get_pins -of_objects [concat $cells0 $cells1]] {
  set leaf [lindex [split [get_full_name $pin] /] end]
  if {[regexp {^dout\[} $leaf]} {lappend opQ $pin
  } elseif {[regexp {^dout0\[} $leaf]} {lappend sysQ0 $pin
  } elseif {[regexp {^dout1\[} $leaf]} {lappend sysQ1 $pin
  } elseif {[regexp {^(addr|din|wmask)\[|^(ce|we|rstb)$} $leaf]} {lappend opD $pin
  } elseif {[regexp {^(addr0|din0|wmask0)\[|^(csb0|web0)$} $leaf]} {lappend sysD0 $pin
  } elseif {[regexp {^addr1\[|^csb1$} $leaf]} {lappend sysD1 $pin
  } elseif {[regexp {^clk[01]?$} $leaf]} {lappend clocks $pin}
}
set regQ {}; set regD {}
foreach pin [all_registers -output_pins] {if {![regexp {u_sysram|u_operand} [get_full_name $pin]]} {lappend regQ $pin}}
foreach pin [all_registers -data_pins] {if {![regexp {u_sysram|u_operand} [get_full_name $pin]]} {lappend regD $pin}}
foreach key {regQ regD opQ opD sysQ0 sysQ1 sysD0 sysD1 clocks} {
    puts "PORTS $key [llength [set $key]]"
}
foreach {key n} {opQ 32 opD 46 sysQ0 256 sysQ1 256 sysD0 376 sysD1 80 clocks 17} {if {[llength [set $key]] != $n} {error "pin inventory mismatch $key"}}
foreach kind {max min} {
    report_worst_slack -$kind -digits 4
    if {$kind eq "max"} {report_tns -digits 4}
    puts "TIMING $kind all all"
    report_checks -path_delay $kind -sort_by_slack -group_count 1 -endpoint_count 1 -fields {slew capacitance} -digits 4 -format full_clock -no_line_splits
    foreach {start end} {regQ regD opQ regD regQ opD sysQ0 regD sysQ1 regD regQ sysD0 regQ sysD1 opQ opD sysQ0 sysD0 sysQ1 sysD1 sysQ1 sysD0 sysQ0 sysD1 opQ sysD0 sysQ0 opD} {
        puts "TIMING $kind $start $end"
        report_checks -from [set $start] -to [set $end] -path_group clk -path_delay $kind -group_count 1 -endpoint_count 1 -fields {slew capacitance} -digits 4 -format full_clock -no_line_splits
    }
}
puts "TIMING_FINISHED $view $stage"
