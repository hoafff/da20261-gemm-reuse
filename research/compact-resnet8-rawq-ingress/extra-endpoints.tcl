foreach {family opts} [list FULL {} INPUT [list -from $data_i -to $reg_d] REG [list -from $reg_q -to $reg_d]] {
 puts "BEGIN_JSON_$family"
 report_checks {*}$opts -path_delay max -group_count 1000 -endpoint_count 1 -unique_paths_to_endpoint -slack_max -0.000001 -sort_by_slack -digits 8 -format json
 puts "END_JSON_$family"
 puts "BEGIN_END_$family"
 report_checks {*}$opts -path_delay max -group_count 1000 -endpoint_count 1 -unique_paths_to_endpoint -slack_max -0.000001 -sort_by_slack -digits 8 -format end -no_line_splits
 puts "END_END_$family"
 puts "BEGIN_WORST_$family"
 report_checks {*}$opts -path_delay max -group_count 1 -endpoint_count 1 -unique_paths_to_endpoint -sort_by_slack -digits 8 -format end -no_line_splits
 puts "END_WORST_$family"
}
