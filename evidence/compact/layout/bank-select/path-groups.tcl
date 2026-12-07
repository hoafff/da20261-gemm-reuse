read_liberty back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib
read_db $::env(GUIDED_ODB)
read_sdc back-end/constraints/r4_soc.sdc
set_propagated_clock [all_clocks]
set_routing_layers -signal met1-met5 -clock met2-met5
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
estimate_parasitics -global_routing
report_checks -from [all_registers -output_pins] -to [all_registers -data_pins] -path_group clk -path_delay max -group_count 10 -endpoint_count 1 -format full_clock
