`timescale 1ns/1ps
module tb_compact_soc;
    `include "compact_boot.svh"

    int cycles, starts, dones, irqs, a_reads, b_reads, c_writes;
    initial if ($test$plusargs("AGU_FAULT")) begin
        wait(dut.rst_n && dut.live && dut.rd_want);
        force dut.ra_overflow = 1'b1;
        #1;
        if (!dut.rd_want || !dut.dma_agu_bad || !dut.fatal_edge || dut.rd_take || dut.dreq)
            $fatal(1,"AGU fault must be visible before any bus acceptance");
        @(posedge clk); #1; release dut.ra_overflow;
        repeat(5) @(posedge clk);
        if (dut.control.err_code!==8'h14 || dut.rd_want || dut.dma_held || dut.dma_debt || dut.dreq)
            $fatal(1,"first AGU fault did not drain cleanly");
        $display("COMPACT_AGU_PASS code=14 accepted=0 debt=0");
        $finish;
    end

    always @(posedge clk) if (dut.rst_n) begin
        cycles++;
        if (dut.launch) begin
            starts++; a_reads=0; b_reads=0; c_writes=0;
        end
        if (dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req) irqs++;
        if (dut.fabric.dma_access) begin
            if (dut.dwr) c_writes++;
            else if (dut.daddr >= dut.a && dut.daddr < dut.end_a) a_reads++;
            else if (dut.daddr >= dut.b && dut.daddr < dut.end_b) b_reads++;
            else $fatal(1,"DMA read outside operands");
        end
        if (dut.complete) begin
            dones++;
            if (c_writes != 32'(dut.m)*32'(dut.n) || !a_reads || !b_reads)
                $fatal(1,"DMA traffic m/n/k=%0d/%0d/%0d",dut.m,dut.n,dut.k);
            if (dut.m==6 && dut.n==32 && dut.k==80 && a_reads!=120)
                $fatal(1,"Compact must fetch the 480-byte A strip once");
            if (dut.m==7 && dut.n==32 &&
                ((dut.k==73 && a_reads!=138) || (dut.k==74 && a_reads!=544)))
                $fatal(1,"511/518-byte boundary A reads=%0d",a_reads);
            $display("COMPACT_JOB m=%0d n=%0d k=%0d A=%0d B=%0d C=%0d",
                     dut.m,dut.n,dut.k,a_reads,b_reads,c_writes);
        end
        if (dut.fabric.cpu_access && dut.fabric.wr && dut.fabric.mask==4'hf) begin
            if (dut.c_addr=='h0f94 && dut.fabric.wd=='hbad) $fatal(1,"unexpected CPU trap");
            if (dut.c_addr=='h0ff8) begin
                if (dut.fabric.wd!=0) $fatal(1,"firmware exit %0d",dut.fabric.wd);
                if (starts!=16 || dones!=starts || irqs!=8)
                    $fatal(1,"missing completions or IRQs");
                $display("COMPACT_SOC_PASS jobs=%0d irqs=%0d cycles=%0d",dones,irqs,cycles);
                $finish;
            end
        end
        if (cycles>30_000_000) $fatal(1,"firmware timeout at PC %h",dut.cpu.w_ex_mem_pc);
    end
endmodule
