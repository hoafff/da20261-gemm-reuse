`timescale 1ns/1ps
module tb_compact_contract;
    `include "compact_boot.svh"
    int tick, start_tick, starts, dones, writes, irqs;
    bit driver_rejected;
    always @(posedge clk) if (dut.rst_n) begin
        tick++;
        if (tick>500000 || dut.fatal_edge) $fatal(1, "Timeout or fatal");
        if (dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req) irqs++;
        if (dut.launch) begin
            if (!driver_rejected || starts!=dones) $fatal(1,"Unexpected launch");
            starts++;
            start_tick = tick;
        end
        if (dut.fabric.dma_access && dut.dwr) begin
            if (dut.daddr!='h3000 || starts!=writes+1) $fatal(1,"Unexpected C write");
            case (starts)
                1,4: if ($signed(dut.ddata)!=-16256) $fatal(1,"K tail or signed product");
                2: if ($signed(dut.ddata)!=2097152) $fatal(1,"Positive endpoint");
                3: if ($signed(dut.ddata)!=-2080768) $fatal(1,"Negative endpoint");
                default: $fatal(1,"Excess write");
            endcase
            writes++;
        end
        if (dut.complete) begin
            if (writes!=starts || starts!=dones+1 || dut.m!=1 || dut.n!=1 ||
                dut.a!=(starts==1 ? 'hff0 : 'h1000) || dut.k!=(starts==1 ? 1 : starts==4 ? 127 : 128))
                $fatal(1,"Completion order or descriptor");
            dones++;
            $display("COMPLETE id=%0d delta=%0d a=%h k=%0d", starts, tick-start_tick, dut.a, dut.k);
        end
        if (dut.fabric.cpu_access && dut.fabric.wr && dut.fabric.mask==4'hf) begin
            if (dut.c_addr=='h0f90 && dut.fabric.wd==1) begin
                if (starts!=0 || writes!=0) $fatal(1,"SDK did not reject low address");
                driver_rejected=1;
            end
            if (dut.c_addr=='h0ff8) begin
                if (dut.fabric.wd!=0 || !driver_rejected || starts!=4 || dones!=4 || irqs!=1)
                    $fatal(1,"Exit %0d starts=%0d dones=%0d irqs=%0d",dut.fabric.wd,starts,dones,irqs);
                $display("CONTRACT_PASS sdk_reject=1 apb_low=1 jobs=4 irqs=1 signed=3");
                $finish;
            end
        end
    end
endmodule
