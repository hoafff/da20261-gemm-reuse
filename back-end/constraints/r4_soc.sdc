# Baseline integration target. Load against the elaborated r4_soc top.
# Actual IO budgets, uncertainty and macro/PVT views belong to the chosen technology.
create_clock -name clk -period 12.000 [get_ports clk]
# Keep async reset recovery/removal paths visible for timing analysis.
