// Passive observations only. The host oracle independently scores PIN_BITS.
integer writes, reads, starts, dones, c_count, fetch_count, irq_count, dma_reads;
bit want_response;
always @(posedge clk) begin
    if (!sys_rst_n) begin
        writes = 0; reads = 0; starts = 0; dones = 0; c_count = 0;
        fetch_count = 0; irq_count = 0; dma_reads = 0; want_response = 0;
    end else if (!boot_run) begin
        if ({dut.u_soc.rst_n, dut.u_soc.fetch_req_valid, dut.u_soc.fabric.u_sysram.ce1,
             dut.u_soc.c_valid, dut.u_soc.dreq, irq_gemm} !== 0)
            $fatal(1,"premature SoC activity");
        if (dut.u_soc.fabric.u_sysram.ce0) begin
            if (dut.u_soc.fabric.u_sysram.we0) begin
                if (writes>=4096 || dut.u_soc.fabric.u_sysram.addr0 !== writes[11:0] ||
                    dut.u_soc.fabric.u_sysram.wmask0 !== 4'hf ||
                    dut.u_soc.fabric.u_sysram.wdata0 !== (tx[writes] ^
                    (mode==1 && writes==(97801/32) ? 32'd1<<(97801%32) : 32'd0)))
                    $fatal(1,"bad P0 write %0d",writes);
                writes = writes + 1;
            end else begin
                if (writes!=4096 || reads>=4096 || dut.u_soc.fabric.u_sysram.addr0 !== reads[11:0])
                    $fatal(1,"bad P0 read %0d",reads);
                reads = reads + 1;
            end
        end
    end else begin
        if (writes!=4096 || reads!=4096 || dut.boot_ce !== 0) $fatal(1,"ownership");
        if (want_response) begin
            if (dut.u_soc.fetch_rsp_valid !== 1 || dut.u_soc.fetch_rsp_error !== 0 ||
                dut.u_soc.fetch_rsp_data !== tx[0]) $fatal(1,"incorrect first instruction");
            $display("FIRST_FETCH addr=00000000 data=%08x writes=%0d reads=%0d",
                     dut.u_soc.fetch_rsp_data,writes,reads);
        end
        want_response = 0;
        if (dut.u_soc.fetch_req_valid && dut.u_soc.fetch_req_ready) begin
            if (fetch_count == 0) begin
                if (dut.u_soc.fetch_req_addr !== 0) $fatal(1,"incorrect reset vector");
                want_response = 1;
            end
            fetch_count = fetch_count+1;
        end
        if (dut.u_soc.launch) starts=starts+1;
        if (dut.u_soc.complete) dones=dones+1;
        if (dut.u_soc.cpu.w_hz_trap_taken && dut.u_soc.cpu.w_csr_int_req) irq_count=irq_count+1;
        if (dut.u_soc.fabric.dma_access) begin
            if (dut.u_soc.dwr) begin
                c_count=c_count+1;
                $display("C_WRITE job=%0d addr=%08x data=%08x",starts,dut.u_soc.daddr,dut.u_soc.ddata);
            end else dma_reads=dma_reads+1;
        end
        if (dut.exit_fire) begin
            if (starts==0 || dones!=starts || !c_count || !dma_reads || fetch_count==0)
                $fatal(1,"incomplete workload");
            $display("MILESTONE starts=%0d dones=%0d C=%0d irq=%0d dma_reads=%0d",
                     starts,dones,c_count,irq_count,dma_reads);
        end
    end
end
