read_liberty ss.lib
read_verilog sram22.sv
read_verilog mapped.v
link_design r4_core
if {[llength [get_cells -hierarchical -filter {ref_name == sram22_128x32m4w8} *]] != 1} {error "opaque SRAM22 inventory not 1"}
create_clock -name core_clk -period 12.000 [get_ports clk]
set_clock_transition 0.10 [get_clocks core_clk]
set_case_analysis 1 [get_ports rst_n]
set data_i {}
foreach p [all_inputs] {if {[get_full_name $p] ni {clk rst_n}} {lappend data_i $p}}
set_input_transition 0.10 $data_i
set_input_delay -clock core_clk 1.00 $data_i
set_output_delay -clock core_clk 1.00 [all_outputs]
set_load 0.020 [all_outputs]
source path_sets.tcl
set regQ [all_registers -output_pins]
set regD [all_registers -data_pins]
puts "CLOCK [llength [all_clocks]] registers [llength [all_registers -cells]] input_delays [llength $data_i]"
report_worst_slack -max -digits 4
report_tns -digits 4
foreach mode {max min} {
    foreach {tag start end} {geometry_load geoQ loadD geometry_gather geoQ gatherD load_gather loadQ gatherD reg_reg regQ regD acc_acc accQ accD sums_acc sumsQ accD reg_acc regQ accD acc_reg accQ regD} {
        puts "REPORT $mode $tag [llength [set $start]] [llength [set $end]]"
        report_checks -from [set $start] -to [set $end] -path_delay $mode -group_count 1 -endpoint_count 1 -sort_by_slack -fields {slew capacitance} -digits 4 -format full_clock -no_line_splits
    }
}
puts STA_SCREEN_FINISHED
exit
