# Placement-estimated RC, ideal clock. Same original clock-only SDC before/after.
set input $::env(RESET_INPUT)
set v $::env(SRAM_VIEWS)
set op sram22_128x32m4w8
set sys sky130_sram_2kbyte_1rw1r_32x512_8
read_liberty [file join $input cells-ss.lib]
read_liberty [file join $v $op ${op}_ss_100C_1v60.lib]
read_liberty [file join $v $sys ${sys}_TT_1p8V_25C.lib]
source $::env(SRAM_ARCS_TCL)
check_sram_arcs
read_db $::env(INPUT_DB)
read_sdc [file join $input r4_soc.sdc]
if {[llength [get_clocks clk]]!=1} {error "clock not found"}
set_routing_layers -signal met1-met5 -clock met2-met5
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
estimate_parasitics -placement
puts "PLACEMENT_RC MIXED 9T SS1.62/125; SRAM22 SS1.60/100; OpenRAM TT1.80/25; ideal clk; no SPEF"
report_units
report_clock_properties
check_setup -no_input_delay -no_output_delay -no_clock -multiple_clock -unconstrained_endpoints -verbose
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

set root $::env(ROOT_FF)
set RQ [get_pins $root/Q]
if {[llength $RQ]!=1} {error "reset synchronizer Q not tagged"}
set S [all_registers -async_pins]
puts "RESET_ROOT $root"
puts "ASYNC_REG_PINS [llength $S]"
proc brief {label args} {
    puts "PATH $label"
    report_checks {*}$args -group_count 1 -endpoint_count 1 -fields {slew capacitance net fanout} -digits 6 -format full_clock -no_line_splits
}
brief setup -path_group clk -path_delay max
brief hold -path_group clk -path_delay min
brief recovery -from $RQ -to $S -path_group asynchronous -path_delay max
brief removal -from $RQ -to $S -path_group asynchronous -path_delay min
foreach {s d} {accQ accD regQ opD opQ regD regQ p0D p0Q regD regQ p1D p1Q regD} {
    brief ${s}_${d} -from [set $s] -to [set $d] -path_group clk -path_delay max
}
if {$::env(HISTORY_PIN) ne ""} {
    set endpoint [get_pins -quiet $::env(HISTORY_PIN)]
    if {[llength $endpoint]!=1} {error "mapped history endpoint missing"}
    brief history_setup -to $endpoint -path_group clk -path_delay max
    brief history_hold -to $endpoint -path_group clk -path_delay min
}
report_tns -digits 6
if {$::env(SETUP_CENSUS) eq "1"} {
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
set fd [open $::env(RESET_TREE_NETS) r]
set nets [split [string trim [read $fd]] \n]
close $fd
foreach name $nets {
    if {[llength [get_nets -quiet $name]]!=1} {error "missing verified tree net $name"}
    puts "TREE_NET $name"
    report_check_types -violators -max_slew -max_capacitance -net $name -format end -digits 6 -no_line_splits
}
puts "TREE_NETS_CHECKED [llength $nets]"
puts "GLOBAL_RULE_CHECKS"
report_check_types -max_slew -max_capacitance -violators -format end -digits 6 -no_line_splits
puts "TIMING_SCREEN_COMPLETE"

