// Read-only nominal core phase samples. Original published pin host drives DUT.
integer fg;
integer job_live;
integer cycle_index;
integer job_start;
integer c_launch,c_done;
initial begin
    fg=$fopen("phase.trace","w");
    if (!fg) $fatal(1,"phase trace open");
    if (dut.u_soc.A_ONLY !== 1 || dut.u_soc.DMA_E1 !== 1 ||
        dut.u_soc.core.RETAIN_A !== 1 || dut.u_soc.reader.RETAIN_A !== 1 ||
        dut.u_soc.reader.TK !== 64) $fatal(1,"configuration");
end
always @(posedge clk) begin
    if (!boot_run) begin
        job_live=0;cycle_index=0;job_start=0;c_launch=0;c_done=0;
    end else begin
        if (dut.u_soc.launch) begin
            if (job_live!=0) $fatal(1,"unexpected extra job");
            job_live=1;job_start=cycle_index;c_launch=c_launch+1;
            $fdisplay(fg,"START %0d",cycle_index);
        end
        if (dut.u_soc.complete) begin
            if (job_live!=1 || dut.u_soc.fabric.dma_access) $fatal(1,"bad complete boundary");
            job_live=2;c_done=c_done+1;
            $fdisplay(fg,"COMPLETE %0d %0d",cycle_index,cycle_index-job_start);
        end
        if (job_live==1) begin
            $fdisplay(fg,"%0d %0d %0d %0d %0d %0d %0d %0d %b %b %b %b %02x %b %02x %b %b %b %b %08x %08x %x",
                cycle_index-job_start,
                dut.u_soc.core.state,dut.u_soc.core.owner.panel,dut.u_soc.core.owner.chunk,
                dut.u_soc.core.kb,dut.u_soc.core.rm,dut.u_soc.core.rn,dut.u_soc.core.kg,
                dut.u_soc.iv && dut.u_soc.ir, dut.u_soc.core.load_intent,
                dut.u_soc.core.final_word, dut.u_soc.core.ram_re, dut.u_soc.core.operand_addr,
                dut.u_soc.core.response_valid, dut.u_soc.core.response_index,
                dut.u_soc.core.issue_fire, dut.u_soc.core.commit_fire,
                dut.u_soc.fabric.dma_access,dut.u_soc.fabric.wr,
                dut.u_soc.daddr,dut.u_soc.ddata,dut.u_soc.ik);
        end
        if (dut.exit_fire) begin
            if (job_live!=2 || c_launch!=1 || c_done!=1) $fatal(1,"exit before one nominal job");
            job_live=3;
            $fdisplay(fg,"EXIT %0d",cycle_index);
        end
        cycle_index=cycle_index+1;
    end
end
final $fclose(fg);

