# OpenROAD import for a technology-mapped netlist. LEFS is an ordered Tcl list,
# technology LEF first, then standard cells and matching hard-macro abstracts.
foreach var {LEFS LIBS NETLIST TOP SDC} {
    if {![info exists ::env($var)] || $::env($var) eq ""} {error "Set $var before physical import"}
}
foreach path [concat $::env(LEFS) $::env(LIBS) [list $::env(NETLIST) $::env(SDC)]] {
    if {![file readable $path]} {error "Unreadable physical input: $path"}
}
foreach lib $::env(LIBS) {read_liberty $lib}
# OpenDB keys libraries by basename. The 9T .tlef owns CoreSite and has
# the same stem as the cell LEF. Both must be loaded as libraries.
set stems {}
foreach lef $::env(LEFS) {
    set stem [file rootname [file tail $lef]]
    if {$stem in $stems} {
        set handle [file tempfile temporary]
        close $handle
        set directory "${temporary}.views"
        try {
            file mkdir $directory
            set alias [file join $directory "view[llength $stems]_${stem}.lef"]
            file link -symbolic $alias [file normalize $lef]
            read_lef $alias
        } finally {
            file delete -force $directory
            file delete $temporary
        }
    } else {
        read_lef $lef
    }
    lappend stems $stem
}
read_verilog $::env(NETLIST)
link_design $::env(TOP)
read_sdc $::env(SDC)
report_design_area
