# Scratch global + legal standard-cell placement, no electrical changes.
set out $::env(PLACE_RUN)
set input $::env(PLACE_INPUT)
read_liberty [file join $input cells-ss.lib]
read_db [file join $out floorplan.odb]
read_sdc [file join $input r4_soc.sdc]
set block [ord::get_db_block]
set reset [$block findNet rst_n]
set oldReset [llength [$reset getITerms]]
global_placement -density 0.55 -disable_timing_driven -disable_routability_driven
detailed_placement
check_placement -verbose
if {[llength [$reset getITerms]]!=$oldReset} {error "reset changed during geometry-only placement"}
set positions [open [file join $out instances.tsv] w]
foreach i [$block getInsts] {
    set master [$i getMaster]
    set b [$i getBBox]
    puts $positions [join [list [$i getName] [$master getName] [$master getType] [$i getPlacementStatus] \
                         [$i getOrient] [$b xMin] [$b yMin] [$b xMax] [$b yMax]] "\t"]
}
close $positions
write_db [file join $out placed.odb]
write_def [file join $out placed.def]
puts "CHECK rst_n_net_ITerms_after $oldReset"
puts "GEOMETRY_PLACEMENT_COMPLETE"
