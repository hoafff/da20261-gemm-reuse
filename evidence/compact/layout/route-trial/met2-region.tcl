# Re-route the same placed netlist with reduced met2 capacity in the measured hotspot.
read_liberty back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib
read_db $::env(CTS_ODB)
read_sdc back-end/constraints/r4_soc.sdc
set_propagated_clock [all_clocks]
set_routing_layers -signal met1-met5 -clock met2-met5
set_global_routing_layer_adjustment met2-met4 0.12
set_global_routing_region_adjustment $::env(REGION_UM) -layer met2 -adjustment 0.50
set out $::env(LAYOUT_RUN)
global_route -verbose -congestion_iterations 60 -guide_file [file join $out route.guide] \
    -congestion_report_file [file join $out congestion.rpt]
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
estimate_parasitics -global_routing
foreach kind {min max} {
    report_checks -from [all_registers -output_pins] -to [all_registers -data_pins] -path_delay $kind
}
write_db [file join $out global_route.odb]
