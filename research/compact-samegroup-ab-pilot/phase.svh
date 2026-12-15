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

integer mf,c_cpu_read;
initial begin
  mf=$fopen("memory.trace","w");
  if(!mf) $fatal(1,"memory.trace open");
end
always @(posedge clk) begin
  if (!boot_run) c_cpu_read=0;
  else begin
    if (dut.u_soc.launch) $fdisplay(mf,"LAUNCH");
    if (dut.u_soc.fabric.d_rvalid && dut.u_soc.fabric.d_rsp_ready) begin
      $fdisplay(mf,"R %0d %08x %0d %0d",cycle_index,dut.u_soc.fabric.d_rdata,
                dut.u_soc.fabric.d_error,dut.u_soc.fabric.d_rsp_ambiguous);
    end
    if (dut.u_soc.fabric.dma_access) begin
      if (!dut.u_soc.fabric.u_sysram.ce0 ||
          dut.u_soc.fabric.u_sysram.we0 !== dut.u_soc.fabric.d_write ||
          dut.u_soc.fabric.u_sysram.addr0 !== dut.u_soc.fabric.d_addr[13:2] ||
          dut.u_soc.fabric.u_sysram.wmask0 !== dut.u_soc.fabric.d_strb)
        $fatal(1,"macro command discrepancy");
      $fdisplay(mf,"D %0d %0d %08x %08x %x",cycle_index,dut.u_soc.fabric.d_write,
                 dut.u_soc.fabric.d_addr,dut.u_soc.fabric.d_wdata,dut.u_soc.fabric.d_strb);
    end
    if (dut.u_soc.panel_ack) $fdisplay(mf,"ACK %0d",cycle_index);
    if (dut.u_soc.complete) $fdisplay(mf,"DONE %0d",cycle_index);
    if (c_cpu_read) begin
      if (!dut.u_soc.fabric.c_rvalid || dut.u_soc.fabric.c_error || !dut.u_soc.fabric.c_rsp_ready)
        $fatal(1,"ordinary C read response absent");
      $fdisplay(mf,"CPU_R %0d %08x",cycle_index,dut.u_soc.fabric.c_rdata);
    end
    c_cpu_read = dut.u_soc.fabric.cpu_access && !dut.u_soc.fabric.c_write &&
                 dut.u_soc.fabric.c_addr>=32'h3000 && dut.u_soc.fabric.c_addr<32'h4000;
    if (c_cpu_read) $fdisplay(mf,"CPU_D %0d %08x",cycle_index,dut.u_soc.fabric.c_addr);
    if (dut.exit_fire) $fdisplay(mf,"EXIT %0d",cycle_index);
  end
end
final $fclose(mf);

