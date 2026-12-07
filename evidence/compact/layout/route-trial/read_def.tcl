# Run from the repository root. SRAM_VIEWS contains the two pinned abstracts.
set lefs back-end/tech/sky130/lef
set ::env(LEFS) [list $lefs/sky130_scl_9T.tlef $lefs/sky130_scl_9T.lef $lefs/sky130_scl_9T_phyCells.lef]
foreach master {sram22_128x32m4w8 sky130_sram_2kbyte_1rw1r_32x512_8} {
    lappend ::env(LEFS) [file join $::env(SRAM_VIEWS) $master $master.lef]
}
source back-end/layout/floorplan/read_lefs.tcl
read_def evidence/compact/layout/route-trial/r4_soc.def.gz
set block [ord::get_db_block]
set macros [dict create]
set wires 0
foreach inst [$block getInsts] {
    if {[[$inst getMaster] getType] eq "BLOCK"} {
        dict incr macros [[$inst getMaster] getName]
    }
}
foreach net [$block getNets] {
    if {[$net getWire] ne "NULL"} {incr wires}
}
set routed [design_is_routed -verbose]
puts "RESTORED_DEF top=[$block getName] instances=[llength [$block getInsts]] macros=$macros wires=$wires routed=$routed"
if {[$block getName] ne "r4_soc" || [llength [$block getInsts]] != 57171 ||
    [dict size $macros] != 2 || [dict get $macros sram22_128x32m4w8] != 1 ||
    [dict get $macros sky130_sram_2kbyte_1rw1r_32x512_8] != 8 ||
    $wires != 58488 || !$routed} {
    error "Restored DEF does not match this trial"
}
check_placement
foreach net {VDD VSS} {check_power_grid -net $net}
if {[info exists ::env(TRIAL_ODB)]} {write_db $::env(TRIAL_ODB)}
