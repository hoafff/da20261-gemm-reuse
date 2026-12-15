# Matched ideal-clock, zero-wire setup diagnostic. No layout/CTS/RC.
set root [file dirname [file normalize [info script]]]
set tech $::env(TECH)
set v $::env(SRAM_VIEWS)
set net $::env(NETLIST)
set op sram22_128x32m4w8
set sys sky130_sram_2kbyte_1rw1r_32x512_8
read_liberty [file join $tech lib sky130_ss_1.62_125_nldm.lib]
read_liberty [file join $v $op ${op}_ss_100C_1v60.lib]
read_liberty [file join $v $sys ${sys}_TT_1p8V_25C.lib]
source [file join $root sram_arcs.tcl]
check_sram_arcs
read_verilog $net
if {![link_design -no_black_boxes r4_soc]} {error "unresolved cell in mapped r4_soc"}
foreach {master expected} [list $op 1 $sys 8] {
    if {[llength [get_cells -hierarchical -quiet -filter "ref_name == $master" *]] != $expected} {
        error "missing SRAM master $master"
    }
}
read_sdc [file join $root r4_soc.sdc]
puts {SCREEN mixed: 9T SS 1.62V 125C / SRAM22 SS 1.60V 100C / OpenRAM TT 1.80V 25C}
puts {ZERO_WIRE IDEAL_CLOCK CLOCK_ONLY_SDC}
report_units
report_clock_properties
check_setup -no_input_delay -no_output_delay -no_clock -unconstrained_endpoints -verbose
report_parasitic_annotation
set opQ {};set opD {};set p0Q {};set p0D {};set p1Q {};set p1D {};set macroClock {}
set regQ {};set regD {};set accQ {};set accD {}
set macroCells [concat [get_cells -hierarchical -quiet -filter "ref_name == $op" *] [get_cells -hierarchical -quiet -filter "ref_name == $sys" *]]
foreach p [get_pins -of_objects $macroCells] {
    set f [get_full_name $p]
    set leaf [lindex [split $f /] end]
    if {[regexp {^dout\[} $leaf]} {lappend opQ $p
    } elseif {[regexp {^dout0\[} $leaf]} {lappend p0Q $p
    } elseif {[regexp {^dout1\[} $leaf]} {lappend p1Q $p
    } elseif {[regexp {^(addr|din|wmask)\[|^(ce|we|rstb)$} $leaf]} {lappend opD $p
    } elseif {[regexp {^(addr0|din0|wmask0)\[|^(csb0|web0)$} $leaf]} {lappend p0D $p
    } elseif {[regexp {^addr1\[|^csb1$} $leaf]} {lappend p1D $p
    } elseif {[regexp {^clk[01]?$} $leaf]} {lappend macroClock $p}
}
foreach p [all_registers -output_pins] {
    set f [get_full_name $p]
    if {[regexp {u_sysram|u_operand} $f]} continue
    lappend regQ $p
    if {![string match */Q $f]} continue
    foreach n [get_nets -quiet -of_objects $p] {
        if {[regexp {^core\.accum\[} [string map [list "\\" ""] [get_full_name $n]]]} {
            lappend accQ $p
            lappend accD [get_pins -quiet [file dirname $f]/D]
            break
        }
    }
}
foreach p [all_registers -data_pins] {
    if {![regexp {u_sysram|u_operand} [get_full_name $p]]} {lappend regD $p}
}
foreach {group expectation} {opQ 32 opD 46 p0Q 256 p0D 376 p1Q 256 p1D 80 macroClock 17} {
    if {[llength [set $group]]!=$expectation} {error "Fail SRAM pin grouping $group"}
    puts "PORTS $group $expectation"
}
foreach group {regQ regD accQ accD} {puts "PORTS $group [llength [set $group]]"}
if {![llength $accD] || [llength $accD]!=[llength $accQ]} {error "missing accumulator register tags"}
puts "PATH all_max"
report_checks -path_delay max -group_count 1 -endpoint_count 1 -fields {slew capacitance net fanout} -digits 6 -format full_clock -no_line_splits
puts "PATH all_min"
report_checks -path_delay min -group_count 1 -endpoint_count 1 -fields {slew capacitance net fanout} -digits 6 -format full_clock -no_line_splits
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
report_tns -digits 6
foreach {s d} {regQ regD accQ accD accQ regD regQ accD regQ opD opQ regD regQ p0D p0Q regD regQ p1D p1Q regD} {
    puts "PATH ${s}_${d}"
    report_checks -from [set $s] -to [set $d] -path_delay max -group_count 1 -endpoint_count 1 -fields {slew capacitance net fanout} -digits 6 -format full_clock -no_line_splits
}
puts "SCREEN COMPLETE"

