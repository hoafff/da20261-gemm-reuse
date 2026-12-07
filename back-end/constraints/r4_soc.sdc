# Baseline integration target. Load against the elaborated r4_soc top.
# Post-route acceptance uses SKY130 9T SS (1.62 V, 125 C), including SRAM.
# IO budgets, uncertainty and propagated clocks belong in the post-CTS SDC.
create_clock -name clk -period 12.000 [get_ports clk]
# Keep async reset recovery/removal paths visible for timing analysis.
