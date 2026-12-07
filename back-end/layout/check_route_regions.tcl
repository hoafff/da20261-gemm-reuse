read_db $::env(ROUTE_ODB)
set block [ord::get_db_block]
set die [$block getDieArea]
if {[$block getDbUnitsPerMicron] != 1000 || [$die xMin] != 0 || [$die yMin] != 0 ||
    [$die xMax] != 3000000 || [$die yMax] != 1550000} {
    error "Expected the Compact 3000 x 1550 um trial floorplan at 1000 DBU/um"
}
set_routing_layers -signal met1-met5 -clock met2-met5
drt::check_drc -box $::env(CHECK_BOX) -output_file $::env(TILE_REPORT) -marker_name tile
