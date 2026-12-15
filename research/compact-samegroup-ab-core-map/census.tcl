# Read-only endpoint census on the three already accepted mapped cores.
source $::env(CORE_SCREEN)
set found [find_timing_paths -path_group core_clk -path_delay max -group_count 4800 -endpoint_count 1 -unique_paths_to_endpoint]
set n [llength $found]
if {$n<3000 || $n>=4800} {error "endpoint census absent/truncated: $n"}
puts "CENSUS_ENTRIES $n"
foreach p $found {
    set end [get_property $p endpoint]
    puts "CENSUS [get_full_name $end] [format %.12g [get_property $p slack]]"
}
puts "CENSUS_COMPLETE"

