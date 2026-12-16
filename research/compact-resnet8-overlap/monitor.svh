
    // Passive observation only; same instrumentation in both arms.
    int ab_tick=0;
    bit sample_ab=0;
    initial begin
       if (dut.A_ONLY !== 1 || dut.RETAIN_A !== 1 || dut.DMA_E1 !== 1 ||
           dut.core.TK !== 64 || dut.reader.TK !== 64 || dut.reader.RETAIN_A !== 1)
           $fatal(1,"Unexpected overlap experiment profile");
       $display("PROFILE %0d",dut.core.SAMEGROUP_AB);
    end
    always @(posedge clk) if (reset_n && dut.rst_n) begin
       ab_tick++;
       if (dut.launch) sample_ab=1;
       if (sample_ab)
           $display("ABX %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
                ab_tick,dut.core.state,dut.core.owner.panel,dut.core.owner.chunk,dut.core.kb,
                dut.core.ram_re,dut.core.ram_we,dut.core.response_valid,
                dut.core.state==4'd3 && dut.core.load_intent && !dut.core.fatal_now,
                dut.core.issue_fire,dut.core.commit_fire,dut.core.ab_group,dut.ir && dut.iv,dut.reader_b);
       if (dut.complete) sample_ab=0;
    end
