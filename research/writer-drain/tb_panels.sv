`timescale 1ns/1ps
module tb_writer_panels;
    `include "compact_boot.svh"
    localparam int TARGET='h3220, SENTINEL='h12345678;
    int mode, cycle, writes, acknowledged, dones, errors, late, stalls, replies, next_ix;
    int shadow[81], sdk[14];
    bit [80:0] changed;
    bit [13:0] reports;
    bit armed, trapped, rebooted, readback;
    logic [80:0] cpu_read;
    int denied, cause, dpc, launches;

    initial begin
        wait(trapped);
        @(negedge clk); reset_n=0;
        repeat(5) @(negedge clk);
        rebooted=1; reset_n=1;
    end

    function automatic int index_of(input int seq);
        if (seq<64) return 9*(seq/8)+seq%8;
        if (seq<72) return 9*(seq-64)+8;
        return seq;
    endfunction

    initial begin
        if (!$value$plusargs("CASE=%d",mode) || !(mode inside {[0:4]})) $fatal(1,"invalid mode");
        for(int i=0;i<81;i++) shadow[i]=SENTINEL;
        if (mode==4) begin
            wait(dut.rst_n && dut.live && dut.committed==1 && dut.ov && dut.ordy && dut.stream_panel==1);
            @(negedge clk);
            if (dut.writer.cursor!=TARGET || $signed(dut.od)!=36 || dut.olast) $fatal(1,"wrong second panel beat");
            force dut.ok=4'h7; #1;
            if (!dut.fatal_edge || dut.wr_want || dut.wr_take) $fatal(1,"expected metadata fault before offer");
            armed=1;
            @(posedge clk); @(negedge clk); release dut.ok;
        end else begin
            wait(dut.rst_n && dut.wr_want && dut.dreq && dut.dwr && dut.daddr==TARGET);
            @(negedge clk);
            if (dut.committed!=1 || writes!=64 || dut.ddata!=36) $fatal(1,"wrong inter-panel placement");
            if (mode inside {1,2}) begin
                force dut.fabric.p0_free=1'b0;
                repeat(3) @(posedge clk);
                @(negedge clk);
                if (!dut.dma_held || dut.dma_debt) $fatal(1,"missing held write");
                if (mode==2) force dut.bad_meta=1'b1;
                @(posedge clk); @(negedge clk);
                if (mode==2) begin
                    release dut.bad_meta;
                    if (!dut.halt || !dut.dma_held) $fatal(1,"missing drain");
                end
                release dut.fabric.p0_free;
            end else if (mode==3) begin
                @(posedge clk); @(negedge clk); #1;
                if (!dut.dma_debt || !dut.drv || dut.fabric.u_sysram.banks[6].ram.mem[136]!=36)
                    $fatal(1,"injection missed accepted word");
                force dut.derr=1'b1; #1;
                if (!dut.fatal_edge || !dut.fault_write) $fatal(1,"write-response fault lost");
                @(posedge clk); @(negedge clk); release dut.derr;
            end
            armed=1;
        end
    end

    always @(posedge clk) if(dut.rst_n) begin
        cycle++;
        if(dut.launch) launches++;
        if(dut.c_valid && dut.c_ready && !dut.c_write && dut.c_addr=='h3200 && dut.fabric.c_bad) begin
            if (!dut.halt || !dut.lock || dut.fabric.cpu_access || !(&reports[6:0])) $fatal(1,"unexpected C rejection");
            denied++;
            $display("PROTECTED_C cycle=%0d held=%0d debt=%0d panels=%0d",cycle,dut.dma_held,dut.dma_debt,dut.committed);
        end
        if(dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr=='h3638) begin
            if (dut.fabric.wd==32'hd241c001) begin
                if (!dut.halt || rebooted || !(&reports[6:0])) $fatal(1,"unexpected retention marker");
            end else if (dut.fabric.wd==0 && rebooted && !dut.lock) begin
                readback=1;
                $display("C_RECOVERY cycle=%0d lock=%0d dma_debt=%0d",cycle,dut.lock,dut.dma_debt);
            end
            else $fatal(1,"unexpected post-reset cookie");
        end
        if(dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr=='hfa0) cause=dut.fabric.wd;
        if(dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr=='hfa4) dpc=dut.fabric.wd;
        if(dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr=='hf94 && dut.fabric.wd=='hbad) begin
            if (mode<2 || !dut.halt || !dut.lock || dut.dma_debt || dut.dma_held || cause!=5 || dpc==0 ||
                dut.control.err_code!=sdk[1] || dut.committed!=1 || denied!=1 || rebooted)
                $fatal(1,"unexpected trap state cause=%0d pc=%08x",cause,dpc);
            trapped=1;
            $display("HALT_TRAP cycle=%0d cause=%0d pc=%08x",cycle,cause,dpc);
        end
        if (readback && dut.fabric.cpu_access && !dut.fabric.wr && dut.c_addr>='h3200 && dut.c_addr<'h3344) begin
            int i;
            i=(dut.c_addr-'h3200)/4;
            if (dut.lock || cpu_read[i] || dut.cpu.w_ex_mem_size!=2) $fatal(1,"bad CPU C read");
            cpu_read[i]=1;
        end
        if (dut.dreq && dut.dwr && dut.daddr==TARGET && !dut.dready) begin
            if (dut.ddata!=36 || dut.fabric.d_strb!=4'hf) $fatal(1,"held value changed");
            stalls++;
        end
        if (dut.fabric.dma_access && dut.fabric.wr) begin
            int value;
            if (writes>=81) $fatal(1,"too many writes");
            next_ix=index_of(writes);
            value=4*(next_ix/9+1)*(next_ix%9+1);
            if (changed[next_ix] || dut.daddr!='h3200+4*next_ix || $signed(dut.fabric.wd)!=value ||
                dut.fabric.mask!=4'hf || dut.fabric.word_index!=(dut.daddr/4)) $fatal(1,"wrong panel order/value");
            shadow[next_ix]=value; changed[next_ix]=1; writes++;
            late+=int'(dut.halt);
            if(next_ix==8) $display("PANEL_TARGET cycle=%0d addr=%08x value=%0d halt=%0d",cycle,dut.daddr,dut.fabric.wd,dut.halt);
        end
        if(dut.drv && dut.dma_debt && dut.dma_diag_write) replies++;
        if(dut.panel_ack) acknowledged++;
        if(dut.complete) dones++;
        if(dut.fatal_edge) begin
            errors++;
            $display("PANEL_ERROR cycle=%0d code=%02x committed=%0d written=%0d",cycle,dut.control.fault_code,dut.committed,writes);
        end
        if(dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr>='h3600 && dut.c_addr<'h3638) begin
            int i;
            i=(dut.c_addr-'h3600)/4;
            if (reports[i] || dut.fabric.mask!=4'hf) $fatal(1,"duplicate or incomplete software result");
            sdk[i]=dut.fabric.wd; reports[i]=1;
            if (i==6 && mode<2) readback=1;
        end
        if(dut.fabric.cpu_access && dut.fabric.wr && dut.c_addr=='hff8) begin
            int expected, count, panels, guard0, guard1;
            logic [80:0] reference_bits;
            expected=(mode==3)?'h11:((mode inside {2,4})?'h13:0);
            count=expected==0 ? 81 : (mode==4 ? 64 : 65);
            panels=expected==0 ? 4 : 1;
            reference_bits='0;
            for (int i=0;i<count;i++) reference_bits[index_of(i)]=1;
            for (int i=0;i<81;i++)
                if(dut.fabric.u_sysram.banks[6].ram.mem[128+i]!==shadow[i]) $fatal(1,"bank snapshot index=%0d",i);
            guard0=dut.fabric.u_sysram.banks[6].ram.mem[127]; guard1=dut.fabric.u_sysram.banks[6].ram.mem[209];
            if (!armed || reports!='1 || changed!==reference_bits || writes!=count || replies!=count ||
                acknowledged!=panels || dut.committed!=(rebooted ? 0 : panels) || dones!=(expected==0) || errors!=(expected!=0) ||
                dut.dma_debt || dut.dma_held || dut.dreq || late!=(mode==2) || dut.control.err_code!=0 ||
                denied!=(expected!=0) || rebooted!=(expected!=0) || trapped!=rebooted || cpu_read!='1 || launches!=1 ||
                stalls!=(mode inside {1,2} ? 4:0) || sdk[0]!=(expected==0 ? 0:8) || dut.fabric.wd!=sdk[0] ||
                (sdk[4]&31)!=panels || ((sdk[4]>>8)&31)!=4 || sdk[7]!=count || sdk[8]!=0 ||
                {sdk[11],sdk[10],sdk[9]}!={15'b0,reference_bits} ||
                sdk[12]!=guard0 || sdk[13]!=guard1 || guard0!=SENTINEL || guard1!=SENTINEL)
                $fatal(1,"panel counts case=%0d writes=%0d replies=%0d panel=%0d committed=%0d sdk=%0d,%0d,%0d pending=%0d after=%0d fw=%0d stalls=%0d",
                       mode,writes,replies,acknowledged,dut.committed,sdk[0],sdk[1],sdk[7],sdk[5],sdk[6],dut.fabric.wd,stalls);
            if (expected!=0 && (sdk[1]!=expected || sdk[5]!=2 || sdk[6]!=0 || (mode==3 && sdk[2]!=TARGET)))
                $fatal(1,"incorrect SDK diagnosis");
            $display("PANEL_END case=%0d cycles=%0d sdk=%0d code=%02x addr=%08x info=%08x csr_panels=%08x pending=%0d after=%0d writes=%0d panel=%0d late=%0d target=%08x mask=%08x_%08x_%08x",
                     mode,cycle,sdk[0],sdk[1],sdk[2],sdk[3],sdk[4],sdk[5],sdk[6],writes,acknowledged,late,shadow[8],sdk[11],sdk[10],sdk[9]);
            $finish;
        end
        if(cycle>150000) $fatal(1,"deadlocked panel job");
    end
endmodule
