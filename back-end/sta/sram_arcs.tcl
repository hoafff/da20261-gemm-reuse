# Inspect the timing arcs that OpenSTA actually expanded on every SRAM port bit.
proc check_sram_arcs {} {
    set interfaces {
        {sram22_128x32m4w8 clk rise {{addr 7} {din 32} {wmask 4} {ce 1} {we 1} {rstb 1}} dout}
        {sky130_sram_2kbyte_1rw1r_32x512_8 clk0 fall {{addr0 9} {din0 32} {wmask0 4} {csb0 1} {web0 1}} dout0}
        {sky130_sram_2kbyte_1rw1r_32x512_8 clk1 fall {{addr1 9} {csb1 1}} dout1}
    }
    foreach interface $interfaces {
        lassign $interface master clock read_edge inputs output
        set matches [get_lib_cells -quiet */$master]
        if {[llength $matches] != 1} {error "expected one Liberty definition for $master"}
        set seen {}
        foreach group [[lindex $matches 0] timing_arc_sets] {
            set from [$group from]
            set to [$group to]
            if {$from eq "NULL" || $to eq "NULL" || [get_name $from] ne $clock} continue
            foreach arc [$group timing_arcs] {
                dict set seen [list [$group role] [get_name $to] [$arc from_edge_name] [$arc to_edge_name]] 1
            }
        }
        set input_bits 0
        foreach port $inputs {
            lassign $port name width
            incr input_bits $width
            for {set bit 0} {$bit < $width} {incr bit} {
                set pin [expr {$width == 1 ? $name : [format {%s[%d]} $name $bit]}]
                foreach role {setup hold} {
                    foreach data_edge {rise fall} {
                        if {![dict exists $seen [list $role $pin rise $data_edge]]} {
                            error "missing $role from $master/$clock rise to $pin $data_edge"
                        }
                    }
                }
            }
        }
        for {set bit 0} {$bit < 32} {incr bit} {
            set pin [format {%s[%d]} $output $bit]
            foreach data_edge {rise fall} {
                if {![dict exists $seen [list {Reg Clk to Q} $pin $read_edge $data_edge]]} {
                    error "missing clock-to-Q from $master/$clock $read_edge to $pin $data_edge"
                }
            }
        }
        puts "SRAM_ARCS $master $clock input_bits=$input_bits setup_hold_edge=rise output_bits=32 read_edge=$read_edge"
    }
}

proc link_compact_timing {tie_model} {
    if {![llength [get_lib_cells -quiet */TIEHI]]} {
        read_verilog $tie_model
    }
    if {![link_design -no_black_boxes r4_soc]} {error "unresolved cell in SS netlist"}
    foreach {master expected} {sram22_128x32m4w8 1 sky130_sram_2kbyte_1rw1r_32x512_8 8} {
        set count [llength [get_cells -hierarchical -quiet -filter "ref_name == $master" *]]
        if {$count != $expected} {error "expected $expected instances of $master, linked $count"}
        puts "SRAM_INSTANCES $master $count"
    }
}
