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
foreach lib $::env(LIBS) {
    puts "Liberty [file normalize $lib]"
    read_liberty $lib
}
if {[info exists ::env(CHECK_SS_VT)] && $::env(CHECK_SS_VT)} {
    if {$::env(TOP) eq "r4_soc"} {
        set missing {}
        foreach master {sram22_128x32m4w8 sky130_sram_2kbyte_1rw1r_32x512_8} {
            if {![llength [get_lib_cells -quiet */$master]]} {lappend missing $master}
        }
        if {[llength $missing]} {
            puts stderr "Missing SRAM timing master(s) for r4_soc at SS: [join $missing {, }]"
            exit 2
        }
    }
    foreach library [get_libs *] {
        set name [get_full_name $library]
        set pvt [$library default_operating_conditions]
        if {$pvt eq "NULL"} {error "Missing default operating conditions for $name"}
        set v [$pvt voltage]
        set t [$pvt temperature]
        puts [format "Liberty %s operating at %.4f V and %.2f C" $name $v $t]
        if {abs($v - 1.62) > 0.00001 || abs($t - 125.0) > 0.00001} {
            error "Expected SS view at 1.62 V and 125 C for $name"
        }
    }
    if {$::env(TOP) eq "r4_soc"} {
        # OpenSTA's source reader tracks its file separately from Tcl's info script.
        set sta_script [info script]
        if {[info exists ::sta::sdc_file]} {set sta_script $::sta::sdc_file}
        set sta_dir [file dirname [file normalize $sta_script]]
        source [file join $sta_dir sram_arcs.tcl]
        check_sram_arcs
    }
}
read_verilog $::env(NETLIST)
if {$::env(TOP) eq "r4_soc" && [info exists ::env(CHECK_SS_VT)] && $::env(CHECK_SS_VT)} {
    link_compact_timing [file join $sta_dir tiehi.v]
} else {
    link_design $::env(TOP)
}
read_sdc $::env(SDC)
if {[info exists ::env(SPEF)] && $::env(SPEF) ne ""} {
    if {![file readable $::env(SPEF)]} {error "Unreadable SPEF: $::env(SPEF)"}
    puts "SPEF [file normalize $::env(SPEF)]"
    read_spef $::env(SPEF)
    report_parasitic_annotation -report_unannotated
}
check_setup -verbose
# The path-count option was renamed after OpenSTA 2.6.
set count_flag -group_path_count
if {[info exists ::sta::cmd_args(report_checks)] &&
    [string first "-group_count " $::sta::cmd_args(report_checks)] >= 0} {
    set count_flag -group_count
}
report_checks -path_delay min_max $count_flag 10
report_worst_slack -min
report_worst_slack -max
foreach mode {min max} {
    puts [format "TNS %s %.6f" $mode [sta::total_negative_slack -$mode]]
}
exit
