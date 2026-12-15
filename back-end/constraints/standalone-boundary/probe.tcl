# Read-only. No placement, timing fixes, exceptions or design writes.
set m $::env(MAP)
set v $::env(SRAM_VIEWS)
set op sky130_sram_2kbyte_1rw1r_32x512_8
set sr sram22_128x32m4w8
read_liberty [file join $m ss.lib]
read_liberty [file join $v $op ${op}_TT_1p8V_25C.lib]
read_liberty [file join $v $sr ${sr}_ss_100C_1v60.lib]
read_verilog [file join $m r4_standalone.v]
link_design r4_standalone
read_sdc $::env(DRAFT_SDC)
puts "BOUNDARY BEGIN"
report_units
report_clock_properties
foreach p [get_ports *] {puts "PORT [get_full_name $p] [get_property $p direction]"}
foreach flag {-clock_pins -async_pins} {puts "CENSUS $flag [llength [all_registers $flag]]"}
foreach flag {-no_input_delay -no_output_delay -multiple_clock -no_clock -unconstrained_endpoints -loops -generated_clocks} {
    puts "CHECK $flag"
    check_setup -verbose $flag
    puts "ENDCHECK"
}
proc endpoints {tag args} {
    foreach kind {max min} {
        set ps [find_timing_paths {*}$args -path_delay $kind -group_count 4096 -endpoint_count 1]
        set marks {}
        foreach p $ps {lappend marks [get_full_name [get_property $p endpoint]]}
        set names [lsort -unique $marks]
        puts "ENDPOINT $tag $kind [llength $names] [join $names ,]"
    }
}
set sink [all_registers -async_pins]
endpoints ext_rst -from [get_ports sys_rst_n] -to $sink
endpoints boot_rst -from [get_pins _104691_/CK] -to $sink
endpoints boot_run_rst -from [get_pins _104974_/CK] -to $sink
foreach p {load_data load_valid} {endpoints $p -from [get_ports $p]}
foreach p {load_ready boot_run boot_error boot_timeout result_valid result_data irq_gemm} {endpoints $p -to [get_ports $p]}
proc edges {tag args} {
    foreach k {min max} {
        puts "EDGE $tag $k"
        report_checks {*}$args -group_count 1 -endpoint_count 1 -path_delay $k -digits 6 -format full_clock -no_line_splits
        puts "ENDEDGE"
    }
}
edges sys_rst_n -from [get_ports sys_rst_n] -to $sink
edges boot_rst -from [get_pins _104691_/CK] -to $sink
edges boot_run_rst -from [get_pins _104974_/CK] -to $sink
foreach p {load_data load_valid} {edges $p -from [get_ports $p]}
foreach p {load_ready boot_run boot_error boot_timeout result_valid result_data} {edges $p -to [get_ports $p]}
foreach name {u_soc.fabric.u_sysram.banks[0].ram/clk0 u_soc.fabric.u_sysram.banks[0].ram/din0[31] u_soc.fabric.u_sysram.banks[0].ram/csb0 u_soc.fabric.u_sysram.banks[0].ram/web0} {
    set pin [get_pins $name]
    if {[llength $pin] != 1} {error "missing $name"}
    set tail [lindex [split $name /] end]
    if {$tail eq "clk0"} {
        edges sram_return -from $pin
    } elseif {[string match din0* $tail]} {
        edges sram_data -from [get_ports load_data] -to $pin
    } else {
        edges sram_$tail -from [get_ports load_valid] -to $pin
    }
}
set reset_names {}
foreach pin $sink {lappend reset_names [get_full_name $pin]}
puts "ALL_ASYNC [join [lsort -unique $reset_names] ,]"
puts "BOUNDARY END"
