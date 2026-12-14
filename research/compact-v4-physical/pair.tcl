# Compare the same register pairs on both SS standard-cell-only checkpoints.
# The baseline excluded macro Liberty. This query deliberately does so too.
read_liberty back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib
read_db fanout/global_route.odb
read_sdc back-end/constraints/r4_soc.sdc
set_propagated_clock [all_clocks]
set_routing_layers -signal met1-met5 -clock met2-met5
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
estimate_parasitics -global_routing
set ids {}
foreach pin [all_registers -output_pins] {
    set p [get_full_name $pin]
    if {![string match */Q $p]} continue
    set net [get_nets -quiet -of_objects $pin]
    if {[llength $net] != 1} continue
    set n [string map [list "\\" ""] [get_full_name [lindex $net 0]]]
    if {$n in {core.kd[1] cpu.u_stage_if.next_lookup[31] core.nd[5] fabric.u_sysram.bank1[1]}} {
        dict set ids $n [file dirname $p]
    }
}
puts "WITNESSES $ids"
if {[dict size $ids] != 4} {error "expected four observed registers"}
foreach {a b} {core.kd[1] cpu.u_stage_if.next_lookup[31] core.nd[5] fabric.u_sysram.bank1[1]} {
    set x [dict get $ids $a]; set y [dict get $ids $b]
    puts "PAIR $a $b"
    report_checks -from [get_pins [list "$x/Q" "$x/QN"]] -to [get_pins "$y/D"] -path_group clk -path_delay max -group_count 1 -endpoint_count 1 -fields {slew capacitance} -digits 4 -format full_clock -no_line_splits
}
puts "PAIR_COMPLETED"
