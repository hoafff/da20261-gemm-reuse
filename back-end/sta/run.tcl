# One view per invocation. Each LIBS argument is a Tcl list containing the cell
# and all macro Liberty files for the SAME PVT corner.
foreach var {LIBS NETLIST SDC TOP} {
    if {![info exists ::env($var)] || $::env($var) eq ""} {
        error "Set $var for this STA view"
    }
}
foreach file [concat $::env(LIBS) [list $::env(NETLIST) $::env(SDC)]] {
    if {![file readable $file]} {error "Unreadable timing input: $file"}
}
foreach lib $::env(LIBS) {read_liberty $lib}
read_verilog $::env(NETLIST)
link_design $::env(TOP)
read_sdc $::env(SDC)
if {[info exists ::env(SPEF)] && $::env(SPEF) ne ""} {read_spef $::env(SPEF)}
check_setup -verbose
report_checks -path_delay min_max -group_path_count 10
report_worst_slack -min
report_worst_slack -max
exit
