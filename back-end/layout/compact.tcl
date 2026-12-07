# Each stage runs in a fresh OpenROAD process. Paths are set by compact.py.
set out $::env(LAYOUT_RUN)
set stage $::env(LAYOUT_STAGE)
set tech back-end/tech/sky130
set ss_lib $tech/lib/sky130_ss_1.62_125_nldm.lib
set sdc back-end/constraints/r4_soc.sdc
set operand sram22_128x32m4w8
set bank sky130_sram_2kbyte_1rw1r_32x512_8

proc open_stage {previous} {
    global out ss_lib sdc
    read_liberty $ss_lib
    read_db [file join $out $previous.odb]
    read_sdc $sdc
}
proc record {name value} {puts "LAYOUT_METRIC $name $value"}

# Materialize real 9T tie drivers for Yosys constants, including SRAM22 rstb.
proc tie_constants {block} {
    set count 0
    foreach {name cell} {one_ TIEHI zero_ TIELO} {
        set old [$block findNet $name]
        if {$old eq "NULL"} continue
        if {[llength [$old getBTerms]]} {error "constant $name touches a top-level port"}
        set n 0
        foreach sink [$old getITerms] {
            if {[[$sink getMTerm] getIoType] ne "INPUT"} {error "unexpected driver on $name"}
            set tag tie_${cell}_[incr n]
            set inst [odb::dbInst_create $block [[ord::get_db] findMaster $cell] $tag]
            set wire [odb::dbNet_create $block ${tag}_Y]
            [$inst findITerm Y] connect $wire
            $sink connect $wire
            incr count
        }
        if {[llength [$old getITerms]]} {error "constant $name still has loads"}
        odb::dbNet_destroy $old
    }
    record tie_cells $count
}

proc check_macro_clocks {block} {
    set roots 0
    foreach inst [$block getInsts] {
        if {[[$inst getMaster] getType] ne "BLOCK"} continue
        foreach pin [$inst getITerms] {
            if {[[$pin getMTerm] getName] ni {clk clk0 clk1}} continue
            set net [$pin getNet]
            set visited {}
            while {[$net getName] ne "clk"} {
                if {$net in $visited} {error "cycle in the CTS clock tree"}
                lappend visited $net
                set driver {}
                foreach it [$net getITerms] {
                    if {[[$it getMTerm] getIoType] eq "OUTPUT"} {lappend driver [$it getInst]}
                }
                if {[llength $driver] != 1} {error "ambiguous clock driver on [$net getName]"}
                if {![string match CLKBUF* [[$driver getMaster] getName]]} {error "unexpected CTS driver"}
                set sources {}
                foreach it [$driver getITerms] {
                    set mt [$it getMTerm]
                    if {[$mt getIoType] eq "INPUT" && [$mt getSigType] in {SIGNAL CLOCK}} {
                        lappend sources [$it getNet]
                    }
                }
                if {[llength $sources] != 1} {error "ambiguous clock input"}
                set net [lindex $sources 0]
            }
            if {![llength $visited]} {error "macro clock pin bypasses the clock tree"}
            incr roots
        }
    }
    if {$roots != 17} {error "expected 17 SRAM clock connections, found $roots"}
    record macro_clock_pins_traced_to_root $roots
}

switch -- $stage {
    floorplan {
        set ::env(LEFS) [list $tech/lef/sky130_scl_9T.tlef $tech/lef/sky130_scl_9T.lef $tech/lef/sky130_scl_9T_phyCells.lef]
        foreach master [list $operand $bank] {
            lappend ::env(LEFS) [file join $::env(SRAM_VIEWS) $master $master.lef]
        }
        set ::env(LIBS) [list $ss_lib]
        set ::env(SDC) $sdc
        set ::env(TOP) r4_soc
        source back-end/layout/floorplan/read_design.tcl
        set block [ord::get_db_block]
        set all [$block getInsts]
        if {[llength $all] != $::env(STDCELL_COUNT)+9} {error "mapped instances lost during LEF import"}
        record mapped_stdcells $::env(STDCELL_COUNT)
        initialize_floorplan -die_area {0 0 3000 1550} -core_area {30 30 2970 1520} -site CoreSite
        make_tracks
        set macros [open [file join $out macros.tsv] w]
        puts $macros "instance\tmaster\torient\tx_dbu\ty_dbu\twidth_dbu\theight_dbu"
        set counts [dict create $bank 0 $operand 0]
        foreach inst $all {
            set m [$inst getMaster]
            if {[$m getType] ne "BLOCK"} continue
            set master [$m getName]
            dict incr counts $master
            if {$master eq $bank} {
                set name [string map [list "\\" ""] [$inst getName]]
                if {![regexp {banks\[([0-7])\]} $name -> i]} {error "unrecognized bank $name"}
                set x [expr {64+728*($i%4)}]; set y [expr {$i<4 ? 76 : 1044}]
                set orientation [expr {$i<4 ? "MX" : "R0"}]
            } elseif {$master eq $operand} {
                # The 0.14 um signal pins start at the lower edge of this macro.
                # Their centers land on met1 track 1470 (1470 * 0.46 um).
                set x 68; set y 676.130; set orientation R0
            } else {error "unexpected macro $master"}
            $inst setOrient $orientation
            $inst setLocation [ord::microns_to_dbu $x] [ord::microns_to_dbu $y]
            $inst setPlacementStatus LOCKED
            lassign [$inst getLocation] dx dy
            puts $macros [join [list [$inst getName] $master $orientation $dx $dy [$m getWidth] [$m getHeight]] "\t"]
        }
        close $macros
        if {[dict get $counts $operand] != 1 || [dict get $counts $bank] != 8} {error "wrong SRAM counts"}
        record hard_macros 9
        cut_rows -halo_width_x 10 -halo_width_y 10
        record cut_rows [llength [$block getRows]]
        place_pin -pin_name clk -layer met3 -location {0 790} -force_to_die_boundary
        place_pin -pin_name sys_rst_n -layer met3 -location {0 800} -force_to_die_boundary
        place_pin -pin_name irq_gemm -layer met3 -location {3000 785} -force_to_die_boundary
        add_global_connection -net VDD -pin_pattern {^(VDD|vdd|vccd1)$} -power
        add_global_connection -net VSS -pin_pattern {^(VSS|vss|vssd1)$} -ground
        global_connect
        set signals 0; set supplies 0
        foreach inst $all {
            if {[[$inst getMaster] getType] ne "BLOCK"} continue
            foreach it [$inst getITerms] {
                set net [$it getNet]
                if {$net eq "NULL"} {error "open macro pin [$inst getName]/[[$it getMTerm] getName]"}
                set kind [[$it getMTerm] getSigType]
                if {$kind in {POWER GROUND}} {
                    set expected [expr {$kind eq "POWER" ? "VDD" : "VSS"}]
                    if {[$net getName] ne $expected} {error "incorrect supply on [$inst getName]"}
                    incr supplies
                } else {incr signals}
            }
        }
        if {$signals != 1063 || $supplies != 18} {error "unexpected macro port coverage $signals/$supplies"}
        record macro_signal_pins $signals; record macro_supply_pins $supplies
        set_voltage_domain -name CORE -power VDD -ground VSS
        define_pdn_grid -name logic -voltage_domains CORE -pins met5
        add_pdn_stripe -grid logic -layer met1 -followpins -width 0.40
        add_pdn_stripe -grid logic -layer met4 -width 1.60 -pitch 48.3 -offset 8.28 -snap_to_grid
        add_pdn_stripe -grid logic -layer met5 -width 3.20 -pitch 64.4 -offset 19.32 -snap_to_grid
        add_pdn_connect -grid logic -layers {met1 met4}
        add_pdn_connect -grid logic -layers {met4 met5}
        define_pdn_grid -name banks -macro -cells [list $bank] -grid_over_boundary -voltage_domains CORE
        add_pdn_connect -grid banks -layers {met4 met5}
        define_pdn_grid -name operand -macro -cells [list $operand] -grid_over_boundary -voltage_domains CORE
        add_pdn_connect -grid operand -layers {met2 met4}
        pdngen -failed_via_report [file join $out pdn-vias.rpt]
    }
    placement {
        open_stage floorplan
        tie_constants [ord::get_db_block]
        global_connect
        global_placement -density 0.55 -disable_timing_driven -disable_routability_driven
        if {$::env(LAYOUT_REPAIR) eq "all"} {
            set_wire_rc -signal -layer met2
            set_wire_rc -clock -layer met4
            set_max_fanout 32 [current_design]
            estimate_parasitics -placement
            repair_design -max_wire_length 500 -slew_margin 10 -cap_margin 10
            global_connect
        }
        detailed_placement
        if {$::env(LAYOUT_REPAIR) eq "reset"} {
            set_wire_rc -signal -layer met2
            set_wire_rc -clock -layer met4
            set_max_fanout 32 [current_design]
            estimate_parasitics -placement
            set reset [get_nets rst_n]
            if {[llength $reset] != 1} {error "expected the synchronized rst_n net"}
            # OpenROAD's single-net resizer takes wire length in metres.
            rsz::repair_net_cmd [lindex $reset 0] 0.0005 0 0
            global_connect
            detailed_placement
        }
        check_placement
        set reset_net [[ord::get_db_block] findNet rst_n]
        record reset_signal_terminals [llength [$reset_net getITerms]]
    }
    cts {
        open_stage placement
        set_wire_rc -signal -layer met2
        set_wire_rc -clock -layer met4
        clock_tree_synthesis -buf_list {CLKBUFX2 CLKBUFX4 CLKBUFX8} -root_buf CLKBUFX8 -obstruction_aware -sink_clustering_enable -dont_use_dummy_load
        global_connect
        detailed_placement
        check_placement
        check_macro_clocks [ord::get_db_block]
        set_propagated_clock [all_clocks]
        write_sdc -no_timestamp [file join $out post_cts.sdc]
        report_cts -out_file [file join $out cts.rpt]
        write_verilog [file join $out cts.v]
    }
    global_route {
        open_stage cts
        set_propagated_clock [all_clocks]
        set_routing_layers -signal met1-met5 -clock met2-met5
        set_global_routing_layer_adjustment met2-met4 0.12
        global_route -verbose -congestion_iterations 60 -guide_file [file join $out route.guide] -congestion_report_file [file join $out congestion.rpt]
        set_wire_rc -signal -layer met2
        set_wire_rc -clock -layer met4
        estimate_parasitics -global_routing
        foreach kind {min max} {
            puts "REGISTER_TO_REGISTER_ESTIMATE $kind"
            report_checks -from [all_registers -output_pins] -to [all_registers -data_pins] -path_delay $kind
        }
    }
    detailed_route {
        open_stage global_route
        set_routing_layers -signal met1-met5 -clock met2-met5
        detailed_route -output_drc [file join $out detailed-drc.rpt] -output_guide_coverage [file join $out guide-coverage.csv]
        set routed [design_is_routed -verbose]
        record fully_routed $routed
        set markers [drt::detailed_route_num_drvs]
        record drt_markers $markers
    }
    default {error "unknown layout stage $stage"}
}
if {$stage in {floorplan placement cts}} {
    foreach net {VDD VSS} {check_power_grid -net $net -error_file [file join $out $stage-$net.rpt]}
}
write_db [file join $out $stage.odb]
if {$stage ne "global_route"} {write_def [file join $out $stage.def]}
if {$stage eq "detailed_route"} {
    write_verilog [file join $out detailed_route.v]
    if {!$routed || $markers != 0} {
        error "review detailed route opens and markers in the saved DEF"
    }
}
puts "COMPACT_LAYOUT_COMPLETED $stage"
