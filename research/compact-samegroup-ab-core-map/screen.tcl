# Bounded same-core diagnostic, with the 1RW macro in timing graph.
read_liberty ss.lib
read_liberty $::env(SRAM22_LIB)
read_verilog mapped.v
if {![link_design -no_black_boxes r4_core]} {error "unresolved cells"}
if {[llength [get_cells -hierarchical -quiet -filter {ref_name == sram22_128x32m4w8} *]]!=1} {
    error "missing or extra 1RW macro"
}
set mm [get_lib_cells -quiet */sram22_128x32m4w8]
if {[llength $mm]!=1} {error "exact one macro timing cell"}
set seen {}
foreach g [[lindex $mm 0] timing_arc_sets] {
    set from [$g from];set to [$g to]
    if {$from eq "NULL" || $to eq "NULL" || [get_name $from] ne "clk"} continue
    foreach arc [$g timing_arcs] {
        dict set seen [list [$g role] [get_name $to] [$arc from_edge_name] [$arc to_edge_name]] 1
    }
}
set ni 0
foreach {port width} {addr 7 din 32 wmask 4 ce 1 we 1 rstb 1} {
    for {set i 0} {$i<$width} {incr i} {
        set pin [expr {$width==1 ? $port : [format {%s[%d]} $port $i]}]
        foreach role {setup hold} {
            foreach e {rise fall} {
                if {![dict exists $seen [list $role $pin rise $e]]} {error "missing arc $role $pin $e"}
            }
        }
        incr ni
    }
}
for {set i 0} {$i<32} {incr i} {
    foreach e {rise fall} {
        if {![dict exists $seen [list {Reg Clk to Q} [format {dout[%d]} $i] rise $e]]} {
            error "missing A SRAM Q timing bit"
        }
    }
}
puts "SRAM_ARC_PINS 46_D 32_Q"
create_clock -name core_clk -period 12.000 [get_ports clk]
set_clock_transition 0.10 [get_clocks core_clk]
set data_i {};set inputs {}
foreach p [all_inputs] {
    set n [get_full_name $p]
    if {$n eq "clk"} continue
    lappend inputs $p
    if {$n ne "rst_n"} {lappend data_i $p}
}
set output [all_outputs]
set_input_transition 0.100 $inputs
set_input_delay -clock core_clk -max 1.000 $inputs
set_input_delay -clock core_clk -min 0.100 $inputs
set_output_delay -clock core_clk -max 1.000 $output
set_output_delay -clock core_clk -min 0.100 $output
set_load 0.020 $output
set regQ {};set regD {};set opQ {};set opD {};set ck {}
foreach p [get_pins -of_objects [get_cells -hierarchical -quiet -filter {ref_name == sram22_128x32m4w8} *]] {
    set n [lindex [split [get_full_name $p] /] end]
    if {[regexp {^dout\[} $n]} {lappend opQ $p} \
    elseif {[regexp {^(addr|din|wmask)\[|^(ce|we|rstb)$} $n]} {lappend opD $p} \
    elseif {$n eq "clk"} {lappend ck $p}
}
if {[llength $opQ]!=32 || [llength $opD]!=46 || [llength $ck]!=1} {error "bad operand SRAM22 pin census"}
foreach p [all_registers -output_pins] {
    if {![regexp {u_operand} [get_full_name $p]]} {lappend regQ $p}
}
foreach p [all_registers -data_pins] {
    if {[string match */D [get_full_name $p]] && ![regexp {u_operand} [get_full_name $p]]} {lappend regD $p}
}
set rst [get_ports rst_n];set async [all_registers -async_pins]
report_clock_properties
report_units
puts "SYNTHETIC_BUDGETS 12ns ideal; 0.100ns transitions; ports max=1.000ns/min=0.100ns; 20fF loads"
puts "LIBS 9T SS1.62V/125C plus SRAM22 SS1.60V/100C. No net RC; no pad/CTS/case/false path."
foreach {k v} {regQ regQ regD regD opQ opQ opD opD ck ck all_input inputs data_input data_i output output async async} {
    puts "GROUP_PINS $k [llength [set $v]]"
}
check_setup -no_input_delay -no_output_delay -no_clock -multiple_clock -unconstrained_endpoints -verbose
report_parasitic_annotation
proc one {k args} {
    puts "PATH $k"
    report_checks {*}$args -group_count 1 -endpoint_count 1 -sort_by_slack -digits 6 -format full_clock -no_line_splits -fields {slew capacitance net fanout}
}
one setup -path_group core_clk -path_delay max
one hold -path_group core_clk -path_delay min
one recovery -from $rst -to $async -path_group asynchronous -path_delay max
one removal -from $rst -to $async -path_group asynchronous -path_delay min
foreach {label s d} {reg_reg regQ regD data_reg data_i regD reg_out regQ output data_out data_i output
                     reg_sram regQ opD sram_reg opQ regD sram_out opQ output data_sram data_i opD} {
    one $label -path_delay max -from [set $s] -to [set $d] -path_group core_clk
}
report_tns -digits 6
puts "CORE_SCREEN_COMPLETE"

