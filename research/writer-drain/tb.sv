`timescale 1ns/1ps
module tb_writer_drain;
    `include "compact_boot.svh"
    localparam int RESULT='h3200;
    localparam int SENTINEL='h12345678;
    int scenario, cycle, native_count, starts, commits, accepts, responses, panels, dones, first_errors;
    int error_value, pending_on_error, stalls, late_writes, last_write_cycle, last_response_cycle;
    int held_addr, held_data, held_mask;
    bit waiting, armed;
    wire [31:0] result_word=dut.fabric.u_sysram.banks[6].ram.mem[128];

    initial begin
        if (!$value$plusargs("CASE=%d",scenario) || !(scenario inside {[0:4]})) $fatal(1,"invalid scenario");
        if (scenario==4) begin
            wait(dut.rst_n && dut.live && dut.ov && dut.ordy && dut.olast);
            @(negedge clk);
            force dut.ok=4'h7;
            #1;
            if (!dut.bad_meta || !dut.fatal_edge || dut.wr_want || dut.wr_take)
                $fatal(1,"expected bad metadata before issuer selection");
            armed=1;
            @(posedge clk); @(negedge clk); release dut.ok;
        end else begin
            wait(dut.rst_n && dut.live && dut.slot_full && dut.wr_want && dut.dreq && dut.dwr);
            @(negedge clk);
            if (result_word!==SENTINEL) $fatal(1,"C changed before offer");
            if (scenario inside {1,2}) begin
                force dut.fabric.p0_free=1'b0;
                repeat(3) @(posedge clk);
                @(negedge clk);
                if (!dut.dma_held || dut.dma_debt || dut.dready) $fatal(1,"write did not stall");
                if (scenario==2) force dut.bad_meta=1'b1;
                armed=1;
                @(posedge clk); @(negedge clk);
                if (scenario==2) begin
                    release dut.bad_meta;
                    if (!dut.halt || !dut.dma_held) $fatal(1,"wrong fault-to-drain edge");
                end
                release dut.fabric.p0_free;
            end else if (scenario==3) begin
                @(posedge clk); @(negedge clk); #1;
                if (!dut.dma_debt || !dut.drv || !dut.dma_diag_write || result_word!==32'hfffffffc)
                    $fatal(1,"response setup debt=%0d valid=%0d write=%0d C=%08x",dut.dma_debt,dut.drv,dut.dma_diag_write,result_word);
                force dut.derr=1'b1;
                #1;
                if (!dut.fault_write || !dut.fatal_edge || dut.last_ack) $fatal(1,"matched error did not win");
                armed=1;
                @(posedge clk); @(negedge clk); release dut.derr;
            end else armed=1;
        end
    end

    always @(posedge clk) if (dut.rst_n) begin
        cycle++;
        if (dut.core.cmd_fire) begin
            starts++;
            if (dut.m!=1 || dut.n!=1 || dut.k!=8) $fatal(1,"different descriptor");
        end
        if (dut.ov && dut.ordy) begin
            native_count++;
            if ($signed(dut.od)!=-4 || !dut.olast) $fatal(1,"unexpected native C");
            $display("NATIVE cycle=%0d data=%08x keep=%x",cycle,dut.od,dut.ok);
        end
        if (dut.dreq && dut.dwr) begin
            if (dut.daddr!=RESULT || $signed(dut.ddata)!=-4 ||
                (waiting && (held_addr!=dut.daddr || held_data!=dut.ddata || held_mask!=dut.fabric.d_strb)))
                $fatal(1,"unstable offered C");
            if (!dut.dready) begin
                waiting=1; stalls++;
                held_addr=dut.daddr; held_data=dut.ddata; held_mask=dut.fabric.d_strb;
            end else begin
                accepts++; waiting=0;
            end
        end else if (waiting) $fatal(1,"held write withdrawn");
        if (dut.fabric.dma_access && dut.fabric.wr) begin
            commits++; late_writes+=int'(dut.halt);
            last_write_cycle=cycle;
            if (!dut.fabric.ce0 || !dut.dwr || dut.fabric.mask!=4'hf || dut.fabric.word_index!=RESULT/4 ||
                dut.fabric.wd!==32'hfffffffc) $fatal(1,"P0 C write differs");
            $display("RAM_WRITE cycle=%0d halt=%0d addr=%08x word=%08x",cycle,dut.halt,dut.daddr,dut.fabric.wd);
        end
        if (dut.drv && dut.dma_debt && dut.dma_diag_write) begin
            responses++; last_response_cycle=cycle;
            $display("WRITE_RESPONSE cycle=%0d err=%0d fatal=%0d panel=%0d last=%0d",cycle,dut.derr,dut.fatal_edge,dut.panel_ack,dut.last_ack);
        end
        if (dut.fatal_edge) begin
            first_errors++; error_value=dut.control.fault_code;
            pending_on_error=int'(dut.dma_debt);
            $display("FIRST_ERROR cycle=%0d code=%02x held=%0d debt=%0d quiet_next=%0d",cycle,error_value,dut.dma_held,dut.dma_debt,dut.dma_quiet_next);
        end
        if (dut.panel_ack) panels++;
        if (dut.complete) dones++;
        if (dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr=='hff8) begin
            int expected_code, expected_writes;
            expected_code = scenario==3 ? 'h11 : scenario inside {2,4} ? 'h13 : 0;
            expected_writes = scenario==4 ? 0 : 1;
            if (!armed || starts!=1 || native_count!=1 || commits!=expected_writes || accepts!=commits ||
                responses!=commits || (commits && last_response_cycle!=last_write_cycle+1) || waiting ||
                dut.dma_held || dut.dma_debt || dut.dreq || first_errors!=(expected_code!=0) ||
                error_value!=expected_code || dut.control.err_code!=expected_code || late_writes!=(scenario==2) ||
                stalls != (scenario inside {1,2} ? 4 : 0) || dut.fabric.wd!=(expected_code!=0 ? 13 : 0) ||
                dut.control.pending!=(expected_code!=0 ? 2 : 0) || panels!=(expected_code==0) || dones!=panels ||
                result_word!==(commits ? 32'hfffffffc : SENTINEL))
                $fatal(1,"writer drain counts case=%0d armed=%0d native=%0d writes=%0d accepts=%0d resp=%0d stalls=%0d panel=%0d dones=%0d first=%0d code=%0d pending=%0d fw=%0d C=%08x",
                       scenario,armed,native_count,commits,accepts,responses,stalls,panels,dones,first_errors,error_value,dut.control.pending,dut.fabric.wd,result_word);
            if (scenario==3 && (dut.control.err_addr!=RESULT || dut.control.err_info[10:8]!=3'b111))
                $fatal(1,"accepted write diagnosis changed");
            $display("DRAIN_END case=%0d cycles=%0d firmware=%0d writes=%0d late=%0d responses=%0d stalls=%0d commits=%0d done=%0d error=%02x pending=%0d debt=%0d C=%08x",
                     scenario,cycle,dut.fabric.wd,commits,late_writes,responses,stalls,panels,dones,error_value,dut.control.pending,dut.dma_debt,result_word);
            $finish;
        end
        if (cycle>25000) $fatal(1,"deadlock");
    end
endmodule
