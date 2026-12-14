`timescale 1ns/1ps
module tb_compact_access;
    `include "compact_boot.svh"
    int cycles, traps, starts, finishes, highest_gap, gap, stalls, replacements, blocks;
    int core_mask, reader_mask, cpu_holds, contention, prefetch_bad, suppressed, replay;
    int highest_group,group_edges, qualified, handshakes;
    bit check_trap, previous_dma, previous_cpu, previous_fetch, previous_dwait;
    bit in_group, result_pending, active;
    logic [31:0] previous_address, trap_pc, cpu_pc;
    wire mem = dut.cpu.w_ex_mem_valid && (dut.cpu.w_ex_mem_mem_read || dut.cpu.w_ex_mem_mem_write);
    wire [31:0] pc = dut.cpu.w_ex_mem_pc;
    wire accept = dut.dreq && dut.dready;
    wire cpu_accept = dut.c_valid && dut.c_ready;
    wire lookup = dut.fetch_req_valid && dut.fetch_req_ready;
    wire progress = dut.cmd_fire || (dut.iv && dut.ir) || (dut.ov && dut.ordy) ||
                    accept || dut.drv || dut.native_done;
    initial if ($test$plusargs("NO_CREDIT")) begin
        wait (dut.rst_n && dut.live && dut.dreq && !dut.dma_debt);
        force dut.fabric.dma_credit=1'b0;
    end
    always @(posedge clk) if (dut.rst_n) begin
        cycles++;
        if(cycles>500000 || dut.fatal_edge || dut.native_err || dut.derr || dut.irq)
            $fatal(1,"ACCESS_UNEXPECTED cycle=%0d pc=%h fatal=%h",cycles,pc,dut.control.fault_code);
        if(previous_dma!==dut.drv || previous_cpu!==dut.c_rv || previous_fetch!==dut.fetch_rsp_valid)
            $fatal(1,"RETURN_TIMING cycle=%0d",cycles);
        if(previous_dwait && (!dut.dreq || !dut.dready || dut.daddr!==previous_address))
            $fatal(1,"DMA_GRANT_BOUND");
        previous_dwait=dut.dreq && !dut.dready;
        previous_address=dut.daddr;
        previous_cpu=cpu_accept;
        previous_dma=accept;
        previous_fetch=lookup;
        if (dut.fetch_rsp_error) begin
            if (!dut.fetch_rsp_valid || dut.fetch_rsp_data!=0) $fatal(1,"P1 denied data");
            prefetch_bad++;
        end
        if (lookup && !dut.fabric.ce1)
            $display("DENY %08x %0d",dut.fetch_req_addr,dut.lock);
        if ((dut.launch || dut.complete) && dut.fetch_req_valid) $fatal(1,"P1 old map");
        if (dut.launch || dut.complete) begin
            suppressed++;
            if(dut.fetch_rsp_valid) replay++;
        end
        if(dut.launch) begin
            if(active || dut.cpu_mem_debt) $fatal(1,"START with debt");
            active=1; starts++; gap=0;
        end else if (active) begin
            if(!dut.lock || dut.control.watch_count!==gap || dut.control.progress!==progress ||
               dut.control.watch_limit!=4096) $fatal(1,"WD_ALIGNMENT %0d %0d",dut.control.watch_count,gap);
            if(progress || dut.complete) gap=0;
            else gap++;
            if(gap>highest_gap) highest_gap=gap;
            if(gap>48) $fatal(1,"GAP_BOUND");
            if(dut.dma_debt!==dut.drv || dut.dma_orphan) $fatal(1,"DEBT_MISMATCH");
            if(dut.dreq && !dut.dready) stalls++;
            if(dut.drv && accept) replacements++;
            if(dut.c_valid && !dut.c_ready) cpu_holds++;
            if(dut.fabric.cpu_wants_ram && dut.fabric.dma_wants_ram) contention++;
            if (dut.ov && !dut.ordy) blocks++;
            core_mask|=1<<dut.core.state;
            reader_mask|=1<<dut.reader.state;
            if(dut.core.state==4) begin
                if(in_group) $fatal(1,"overlapping groups");
                group_edges=0; in_group=1;
            end else if(in_group) begin
                group_edges++;
                if(group_edges>33) $fatal(1,"K4_BOUND");
                if(dut.core.commit_fire && dut.core.p1_tag.ctx==dut.core.last_ctx) begin
                    in_group=0;
                    qualified++;
                    if(group_edges>highest_group) highest_group=group_edges;
                end
            end
            if(dut.live && dut.core.admit && !dut.ir) $fatal(1,"LOADER_CREDIT");
            if(dut.live && dut.ir && dut.reader_end) $fatal(1,"FRAME_STARVATION");
            if(dut.live && dut.reader.waiting && !dut.dma_held && !dut.dma_debt) $fatal(1,"LOST_READ");
            if(dut.live && dut.writer.pending && !dut.dma_held && !dut.dma_debt) $fatal(1,"LOST_WRITE");
            if(dut.dreq && dut.dready && dut.dwr) handshakes++;
            if(dut.complete) begin
                if(in_group) $fatal(1,"early complete");
                active=0; finishes++;
            end
        end
        if (check_trap) begin
            if(dut.cpu.u_csr.mepc!==trap_pc) $fatal(1,"mepc");
            $display("TRAP %08x %08x %08x",dut.cpu.u_csr.mepc,dut.cpu.u_csr.mcause,dut.cpu.u_csr.mtval);
            check_trap=0;
        end
        if (dut.cpu.w_hz_trap_taken) begin
            if(!dut.cpu.w_csr_exc_req || dut.cpu.w_wb_we) $fatal(1,"trap side effect");
            trap_pc=pc; traps++; check_trap=1;
        end
        if(dut.fabric.cpu_access && dut.c_addr=='hff8 && dut.c_write) begin
            if(dut.c_wd!=0 || active || check_trap || starts!=finishes || result_pending)
                $fatal(1,"EXIT %0d",dut.c_wd);
            $display("ACCESS_END traps=%0d deny=%0d jobs=%0d gap=%0d group=%0d groups=%0d stalls=%0d replace=%0d output_wait=%0d cpu_wait=%0d compete=%0d core=%x reader=%x flush=%0d reply=%0d writes=%0d",
                     traps,prefetch_bad,finishes,highest_gap,highest_group,qualified,stalls,replacements,
                     blocks,cpu_holds,contention,core_mask,reader_mask,suppressed,replay,handshakes);
            $finish;
        end else begin
            if (cpu_accept) begin
                if(!mem || result_pending || dut.fabric.cpu_access==dut.fabric.c_bad)
                    $fatal(1,"P0 side effect");
                result_pending=1; cpu_pc=pc;
                $display("P0 %08x %08x %0d %x %08x %0d",pc,dut.c_addr,dut.c_write,dut.c_strb,dut.c_wd,dut.fabric.c_bad);
            end
            if (dut.c_rv) begin
                if(!result_pending || pc!=cpu_pc || !mem) $fatal(1,"P0 owner");
                $display("REPLY %08x %0d %08x",pc,dut.c_err,dut.c_rd);
                result_pending=0;
            end
            if (dut.psel && dut.pen && dut.pready) begin
                if(!mem || result_pending) $fatal(1,"APB owner");
                $display("APB %08x %08x %0d %x %08x %0d",pc,dut.paddr,dut.pwrite,dut.pstrb,
                         dut.pwrite?dut.pwd:dut.prd,dut.perr);
            end
            if (dut.cpu.w_wb_we && dut.cpu.w_wb_rd_addr==10)
                $display("WB %08x %08x",pc,dut.cpu.w_wb_data);
        end
    end
endmodule
