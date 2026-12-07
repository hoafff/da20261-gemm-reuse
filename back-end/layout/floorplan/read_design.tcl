# OpenROAD import for a technology-mapped netlist. LEFS is an ordered Tcl list,
# technology LEF first, then standard cells and matching hard-macro abstracts.
foreach var {LEFS LIBS NETLIST TOP SDC} {
    if {![info exists ::env($var)] || $::env($var) eq ""} {error "Set $var before physical import"}
}
foreach path [concat $::env(LEFS) $::env(LIBS) [list $::env(NETLIST) $::env(SDC)]] {
    if {![file readable $path]} {error "Unreadable physical input: $path"}
}
foreach lib $::env(LIBS) {read_liberty $lib}
source back-end/layout/floorplan/read_lefs.tcl
read_verilog $::env(NETLIST)
link_design $::env(TOP)
read_sdc $::env(SDC)
report_design_area
