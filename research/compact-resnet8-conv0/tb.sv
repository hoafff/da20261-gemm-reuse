module tb_r8;
// Shared physical SoC and reset-time bank preload for Compact firmware tests.
    bit clk=0, reset_n=0;
    always #6 clk = !clk;
    r4_soc_history_overlap dut(.clk, .sys_rst_n(reset_n), .irq_gemm());

    // The only backdoor operation is loading the boot image while in reset.
    logic [31:0] image [0:4095];
    bit loaded=0;
    initial begin
        string path;
        if (!$value$plusargs("IMAGE=%s", path)) $fatal(1,"missing RAM image");
        $readmemh(path, image);
        loaded = 1;
        repeat (4) @(negedge clk);
        reset_n = 1;
    end
    for (genvar i=0; i<8; i++) begin
        initial begin
            wait(loaded);
            for (int row=0; row<512; row++)
                dut.fabric.u_sysram.banks[i].ram.mem[row] = image[512*i+row];
        end
    end

    int nreset=0;
    bit done=0;
    always @(posedge clk) begin
       if (!reset_n) nreset++;
       else if (nreset!=4) $fatal(1,"reset");
       if ($time <= 84ns) $display("RESET %0t %0d %0d %0d",$time,reset_n,dut.rst_n,nreset);
    end
    int mon_tick=0, job_num=0;
    bit in_job=0, pending=0;
    logic [31:0] old_addr;
    bit old_wr;
    always @(posedge clk) if (reset_n && dut.rst_n) begin
        mon_tick++;
        if (mon_tick>500000 || dut.cpu.w_hz_trap_taken) $fatal(1,"trap or timeout");
        if (dut.cpu.w_ex_mem_valid && dut.cpu.w_hz_wb_en) $display("WB %0d %08x",mon_tick,dut.cpu.w_ex_mem_pc);
        if (dut.cpu.w_wb_we && dut.cpu.w_wb_rd_addr==2) $display("SP %0d %08x",mon_tick,dut.cpu.w_wb_data);
        if (dut.psel && dut.pen && dut.pready) $display("APB %0d %0d %08x %0d",mon_tick,dut.pwrite,dut.paddr,dut.perr);
        if (dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr==32'hff8) begin
            if (dut.c_wd!=0 || dut.fabric.mask!=15 || pending || in_job) $fatal(1,"bad exit");
            done=1;
        end
        if (dut.c_err || dut.fatal_edge || dut.derr || dut.d_rsp_ambiguous)
            $fatal(1,"error in nominal case");
        if (dut.launch) begin
            if (in_job || pending || job_num>0) $fatal(1,"launch while live");
            in_job=1; job_num++;
            $display("LAUNCH %0d %0d",mon_tick,job_num);
        end
        if (dut.cmd_fire) begin
            if (!in_job) $fatal(1,"command not launched");
            $display("DESC %0d %0d %0d %0d %0d %08x %08x %08x",mon_tick,job_num,dut.m,dut.n,dut.k,dut.a,dut.b,dut.c);
        end
        if (dut.drv) begin
            if (!pending || !in_job) $fatal(1,"unknown E1 response");
            $display("RET %0d %0d %0d %08x %08x",mon_tick,job_num,old_wr,old_addr,dut.dread);
            pending=0;
        end
        if (dut.fabric.dma_access) begin
            if (pending || !in_job || dut.fabric.cpu_access) $fatal(1,"overbooked P0");
            $display("REQ %0d %0d %0d %08x %01x %08x",mon_tick,job_num,dut.dwr,dut.daddr,dut.fabric.mask,dut.ddata);
            pending=1; old_addr=dut.daddr; old_wr=dut.dwr;
        end
        if (dut.panel_ack) $display("ACK %0d %0d",mon_tick,job_num);
        if (dut.complete) begin
            if (!in_job || pending) $fatal(1,"completion before retire");
            $display("DONE %0d %0d",mon_tick,job_num);
            in_job=0;
        end
        if (dut.fabric.cpu_access) $display("CPU %0d %0d %08x %01x %08x",mon_tick,dut.fabric.wr,dut.c_addr,dut.fabric.mask,dut.c_wd);
    end


    for(genvar idx=0;idx<8;idx++) begin
       always @(negedge clk) if(done) begin
          for(int r=0;r<512;r++) $display("RAM %04x %08x",idx*2048+4*r,dut.fabric.u_sysram.banks[idx].ram.mem[r]);
       end
    end
    initial begin
       wait(done);
       @(negedge clk);
       #1; $display("END_R8 %0d",mon_tick); $finish;
    end
endmodule
