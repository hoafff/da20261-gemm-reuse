set out $::env(LAYOUT_RUN)
read_liberty back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib
read_db $::env(BASE_PLACEMENT)
read_sdc back-end/constraints/r4_soc.sdc
set_wire_rc -signal -layer met2
set_wire_rc -clock -layer met4
set_max_fanout 32 [current_design]
estimate_parasitics -placement
set b [ord::get_db_block]
set mode tag
if {[info exists ::env(ECO_SCOPE)]} {set mode $::env(ECO_SCOPE)}
if {$mode ni {tag fanout}} {error "expected tag or fanout for ECO_SCOPE"}
set selected {}
foreach n [$b getNets] {
    set name [$n getName]
    if {[llength [$n getITerms]] < 65} continue
    if {$mode eq "fanout"} {
        if {[$n getSigType] eq "SIGNAL" && ![llength [$n getBTerms]]} {
            dict set selected $name $n
        }
        continue
    }
    if {![regexp {^core\.p1_tag\[[0-9]+\]$} $name]} continue
    dict set selected $name $n
    foreach pin [$n getITerms] {
        if {[[$pin getMTerm] getIoType] ne "INPUT"} continue
        set gate [$pin getInst]
        foreach output [$gate getITerms] {
            if {[[$output getMTerm] getIoType] ne "OUTPUT"} continue
            set target [$output getNet]
            if {$target eq "NULL" || [llength [$target getITerms]] < 65} continue
            dict set selected [$target getName] $target
        }
    }
}
set handles {}
foreach net [get_nets *] {
    set name [string map [list "\\" ""] [get_full_name $net]]
    if {[dict exists $selected $name]} {dict set handles $name $net}
}
if {![dict size $selected] || [dict size $handles] != [dict size $selected]} {error "unmatched ECO nets"}
set before [llength [$b getInsts]]
set label [string toupper $mode]
foreach name [lsort [dict keys $selected]] {
    set n [dict get $selected $name]
    set loads [expr {[llength [$n getITerms]]-1}]
    rsz::repair_net_cmd [dict get $handles $name] 0.0005 0 0
    puts "${label}_LOAD $name $loads [expr {[llength [$n getITerms]]-1}]"
}
puts "${label}_ECO nets=[dict size $selected] added=[expr {[llength [$b getInsts]]-$before}]"
global_connect
detailed_placement
check_placement
write_db [file join $out placement.odb]
