
// Passive native PACK sign/phase checks; no DUT drive.
integer px_count,px_hold,px_active;
logic signed [31:0] px_ref;
always_comb px_ref = $signed(dut.u_soc.core.accum[dut.u_soc.core.pack_ctx][dut.u_soc.core.pack_lane]);
initial begin
    if ($bits(dut.u_soc.core.sums[0])!=18 || $bits(dut.u_soc.core.accum[0][0])!=`WIDE_ACC ||
        $bits(dut.u_soc.core.updated[0])!=1+`WIDE_ACC || dut.u_soc.core.SAMEGROUP_AB != `SG_AB_MODE)
        $fatal(1,"unqualified signed or profile widths");
end
always @(posedge clk) begin
    if (!boot_run || dut.u_soc.launch) begin
        px_count=0; px_hold=0; px_active=0;
    end else begin
        if (dut.u_soc.core.compute && dut.u_soc.core.p1_live) begin
            px_active++;
            if ((|dut.u_soc.core.overflow_lane) || dut.u_soc.core.fatal_now)
                $fatal(1,"nominal overflow/fatal on active signed update");
        end
        if (dut.u_soc.core.state==4'd8) begin
            if(dut.u_soc.core.commit_fire ||
               dut.u_soc.core.outfifo.in_data!=={dut.u_soc.core.last_panel && dut.u_soc.core.pack_last,4'hf,px_ref})
                $fatal(1,"PACK read mux / exact sign extension");
            if(!dut.u_soc.core.pack_ready) px_hold++;
            else px_count++;
        end
        if (dut.u_soc.complete)
            $display("PACK_CHECK written=%0d held=%0d active=%0d",px_count,px_hold,px_active);
    end
end
