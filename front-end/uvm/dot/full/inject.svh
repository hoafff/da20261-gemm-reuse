  // Independent negative probes for the full run only. The first case changes
  // the *real* physical read from B to A; both regions are legal for the fabric.
  initial begin
    wait(dut.rst_n);
    if ($test$plusargs("BAD_REGION")) begin
      do @(negedge clk); while (!(dut.dreq && !dut.dwr && dut.daddr=='h2000));
      $display("INJECT swapped_region");
      force dut.daddr=32'h1000;
    end
    if ($test$plusargs("BAD_ACK64")) begin
      do @(negedge clk); while (!(dut.wr_ok && dut.dma_diag_addr=='h3500));
      $display("INJECT premature_ack64");
      force dut.panel_ack=1'b1;
    end
    if ($test$plusargs("BAD_DATA64")) begin
      do @(negedge clk); while (!(dut.dreq && dut.dwr && dut.daddr=='h3500));
      $display("INJECT corrupt_data64");
      force dut.ddata=32'h7fc0ffee;
    end
  end
  cp_panel_delay: cover property (@(posedge clk) bus.stall && dut.dreq && dut.dwr && !dut.dready);
  a_postfatal: assert property (@(posedge clk) disable iff (!dut.rst_n)
      dut.halt |-> !(dut.ov && dut.ordy) && !dut.panel_ack && !dut.complete);
