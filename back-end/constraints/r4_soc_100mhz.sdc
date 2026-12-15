# Current main1 integration target: 100 MHz for full r4_soc A1-Compact.
# Pre-CTS ideal clock; select explicitly. This is not a timing result.
create_clock -name clk -period 10.000 [get_ports clk]
# Keep reset recovery/removal paths visible. Post-CTS requires its own SDC.
