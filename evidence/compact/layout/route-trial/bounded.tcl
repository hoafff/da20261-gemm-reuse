set base $::env(ROUTE_REPO)
read_liberty [file join $base back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib]
read_db $::env(ROUTE_INPUT)
read_sdc [file join $base back-end/constraints/r4_soc.sdc]
set_routing_layers -signal met1-met5 -clock met2-met5
set_debug_level DRT snapshot 1
detailed_route -droute_end_iter 1 -output_drc detailed-drc.rpt -output_guide_coverage guide-coverage.csv
set routed [design_is_routed -verbose]
set markers [detailed_route_num_drvs]
write_db detailed_route.odb
write_def detailed_route.def
write_verilog detailed_route.v
puts "ROUTE_TRIAL fully_routed=$routed drt_markers=$markers"
if {!$routed || $markers != 0} {exit 2}
