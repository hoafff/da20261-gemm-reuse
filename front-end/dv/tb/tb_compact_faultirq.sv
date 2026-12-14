`timescale 1ns/1ps
module tb_compact_faultirq;
    `include "compact_boot.svh"
    localparam int C0='h3200, TARGET='h3220, GUARD='h3456a987;
    int mode, cycles, errors, launches, completes, partial, post, late, commits, pre_isr, post_isr;
    int ack, done_ack, collisions, diag, denied, cause, readbacks, residue, saved_addr, saved_info;
    int expected_code, expected_addr, expected_info, changed, stall_cycles, fatal_time;
    bit injected, reboot, trapped, recorded, cancel, collide, memerr, check_reset, negative;
    bit [80:0] dirty, new_words;
    wire apb = dut.psel && dut.pen && dut.pready && !dut.perr;
    wire w1c = dut.psel && dut.pwrite && dut.paddr=='h40001040 && dut.pstrb[0] && dut.pwd==2;
    function automatic int position(input int seq);
        if (seq<64) return 9*(seq/8)+seq%8;
        if (seq<72) return 9*(seq-64)+8;
        return seq;
    endfunction
    function automatic int value(input int ix);
        return 4*(ix/9+1)*(ix%9+1);
    endfunction

    initial begin
        if (!$value$plusargs("CASE=%d",mode) || !(mode inside {[0:7]})) $fatal(1,"case");
        negative=$test$plusargs("BAD_IRQ");
        cancel=mode inside {3,6};
        collide=mode inside {4,5,6};
        memerr=mode inside {1,2,5};
        expected_code=memerr ? 'h11 : (mode==7 ? 'h15:'h13);
        expected_addr=memerr || mode==7 ? TARGET : 0;
        expected_info=memerr ? 'hff017702 : (mode==7 ? 'hff017305 : 'hff017004);
        wait(loaded);
        if(image['hf8c/4]!=mode) $fatal(1,"wrong fixture");
        wait(dut.rst_n && dut.wr_want && dut.dreq && dut.dwr && dut.daddr==TARGET);
        @(negedge clk);
        if(partial!=64 || dut.ddata!=36 || dut.committed!=1 || dut.control.pending!=0)
            $fatal(1,"wrong injection site");
        // Stall only DMA request admission. Existing responses must still retire.
        force dut.fabric.dma_credit=1'b0;
        repeat(2) @(posedge clk);
        @(negedge clk);
        if(!dut.dma_held || dut.dma_debt) $fatal(1,"no held record");
        if(collide) begin
            while(!(w1c && !dut.pen)) @(negedge clk);
            if(!memerr) @(negedge clk);
        end
        if(memerr) begin
            release dut.fabric.dma_credit;
            @(posedge clk);
            if(!dut.fabric.dma_access || !dut.dwr || dut.daddr!=TARGET) $fatal(1,"write not accepted");
            @(negedge clk); #1;
            if(!dut.dma_debt || !dut.drv || !dut.dma_diag_write ||
               dut.fabric.u_sysram.banks[6].ram.mem[136]!=36) $fatal(1,"wrong response site");
            force dut.derr=1'b1;
        end
        if((!memerr && mode!=7) || mode==2) force dut.bad_meta=1'b1;
        if(mode==7) begin
            while(!dut.fatal_edge) @(negedge clk);
            if(dut.control.watch_count!=4095 || dut.dready) $fatal(1,"early timeout");
        end
        #1;
        if(!dut.fatal_edge || (collide && !(w1c && apb)) || (mode==2 && !(dut.fault && dut.bad_meta)))
            $fatal(1,"injection missed case=%0d",mode);
        injected=1;
        @(posedge clk); @(negedge clk);
        release dut.bad_meta;
        if(memerr) release dut.derr;
        if(!memerr && !cancel) release dut.fabric.dma_credit;
        if(negative) force dut.irq=1'b0;
    end

    initial begin
        wait(trapped);
        @(negedge clk);
        if(dut.control.state!=(cancel?5:6) || dut.dma_held!=cancel || dut.dma_debt || dut.irq ||
           partial!=(cancel?64:65) || late!=int'(!memerr && !cancel) || commits!=1)
            $fatal(1,"reset point");
        $display("IRQ_RESET state=%0d partial=%0d late=%0d cause=%0d error_isr=%0d",dut.control.state,partial,late,cause,pre_isr);
        reset_n=0;
        #1;
        if(cancel) release dut.fabric.dma_credit;
        repeat(4) @(negedge clk);
        if(dut.rst_n || dut.irq || dut.lock || dut.dreq || dut.dma_held || dut.dma_debt ||
           dut.control.err_code!=0 || dut.control.pending!=0 || dut.committed!=0)
            $fatal(1,"reset state");
        for(int i=0;i<81;i++) begin
            if(dut.fabric.u_sysram.banks[6].ram.mem[128+i] !== (dirty[i]?value(i):GUARD))
                $fatal(1,"unaccounted old C index=%0d",i);
        end
        reboot=1; check_reset=1; reset_n=1;
    end

    always @(posedge clk) begin
        cycles++;
        if(cycles>60000) $fatal(1,"IRQ timeout case=%0d count=%0d partial=%0d",mode,diag,partial);
        if(dut.rst_n) begin
            if(check_reset) begin
                if(dut.irq || dut.lock || dut.dreq || dut.drv || dut.control.pending!=0 || dut.slot_full)
                    $fatal(1,"stale response");
                check_reset=0;
            end
            if(dut.perr || dut.dma_orphan) $fatal(1,"APB error or orphan");
            if(dut.launch) begin
                if(dut.lock || dut.irq || launches!=int'(reboot) || dut.control.irq_enable!=3)
                    $fatal(1,"bad START");
                launches++;
            end
            if(!reboot && dut.dreq && dut.dwr && !dut.dready && dut.daddr==TARGET) begin
                if(dut.ddata!=36) $fatal(1,"held data");
                stall_cycles++;
            end
            if(dut.fabric.dma_access && dut.dwr) begin
                int ix;
                ix=position(reboot?post:partial);
                if(ix>=81 || dut.daddr!=C0+4*ix || dut.fabric.mask!=15 ||
                   dut.fabric.wd!==(reboot?-value(ix):value(ix))) $fatal(1,"wrong write");
                if(reboot) begin
                    if(launches!=2 || new_words[ix]) $fatal(1,"stale or duplicate");
                    new_words[ix]=1; post++;
                end else begin
                    if(dirty[ix] || partial>=65) $fatal(1,"duplicate or excess");
                    dirty[ix]=1; partial++; late+=int'(dut.halt);
                end
            end
            if(dut.panel_ack) begin
                if(dut.fatal_edge || dut.halt || !dut.wr_ok || (!reboot && commits!=0))
                    $fatal(1,"late panel commit");
                commits++;
            end
            if(dut.complete) begin
                if(!reboot || post!=81 || commits!=5 || !(&new_words)) $fatal(1,"early DONE");
                completes++;
            end
            if(dut.fatal_edge) begin
                if(!injected || reboot || errors!=0 || commits!=1 || !dut.lock ||
                   dut.complete || dut.control.pending!=0) $fatal(1,"unexpected fatal");
                errors++; fatal_time=cycles;
                if(apb && w1c) collisions++;
                $display("IRQ_FAULT case=%0d cycle=%0d held=%0d accepted=%0d collision=%0d both=%0d wd_pre=%0d",
                         mode,cycles,dut.dma_held,dut.dma_debt,collisions,dut.bad_meta && dut.fault,dut.control.watch_count);
            end else if(errors!=0 && !reboot) begin
                if(!dut.halt || !dut.lock || dut.committed!=1 || dut.complete ||
                   int'(dut.control.err_code)!=expected_code || dut.control.err_addr!=expected_addr ||
                   dut.control.err_info!=expected_info)
                    $fatal(1,"wrong diagnosis code=%h addr=%h info=%h",dut.control.err_code,dut.control.err_addr,dut.control.err_info);
                if(dut.irq!==(ack==0) || dut.control.pending!==(ack==0?2:0))
                    $fatal(1,"IRQ_LEVEL_MISMATCH");
                if(mode==7 && dut.control.watch_count!=4096) $fatal(1,"timeout count");
                if(dut.dreq && (!dut.dma_held || !dut.dwr || dut.daddr!=TARGET)) $fatal(1,"new request");
            end
            if(dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req) begin
                if(reboot) post_isr++;
                else pre_isr++;
            end
            if(apb && !reboot && cycles>fatal_time && errors==1 && pre_isr==1 && diag<8) begin
                $display("IRQ_APB step=%0d wr=%0d off=%03x value=%08x",diag,dut.pwrite,dut.paddr[11:0],dut.pwrite?dut.pwd:dut.prd);
                if(dut.pwrite!=(diag==6)) $fatal(1,"APB direction");
                case(diag)
                    0: if(dut.paddr[11:0]!='h40 || dut.prd!=2) $fatal(1,"pending");
                    1: if(dut.paddr[11:0]!='h1c || (dut.prd&'h17)!='h15) $fatal(1,"status");
                    2: if(dut.paddr[11:0]!='h3c || dut.prd!='h01000401) $fatal(1,"panels");
                    3: if(dut.paddr[11:0]!='h48 || dut.prd!=expected_code) $fatal(1,"code");
                    4: if(dut.paddr[11:0]!='h4c || dut.prd!=expected_addr) $fatal(1,"address");
                    5: if(dut.paddr[11:0]!='h50 || dut.prd!=expected_info) $fatal(1,"info");
                    6: if(!w1c) $fatal(1,"wrong W1C");
                    7: if(dut.paddr[11:0]!='h40 || dut.prd!=0) $fatal(1,"readback");
                    default: $fatal(1,"ISR order");
                endcase
                diag++;
            end
            if(apb && dut.pwrite && dut.paddr[11:0]=='h40 && dut.pstrb[0]) begin
                if(!reboot && errors!=0 && !dut.fatal_edge) begin
                    if(diag!=7 || !w1c) $fatal(1,"early W1C");
                    ack++;
                end
                if(reboot) begin
                    if(completes!=1 || dut.pwd!=1 || post_isr!=1) $fatal(1,"invalid DONE ACK");
                    done_ack++;
                end
            end
            if(dut.c_valid && dut.c_ready && dut.fabric.c_bad) begin
                if(!recorded || dut.c_write || dut.c_addr!=C0 || !dut.lock || dut.fabric.cpu_access || reboot)
                    $fatal(1,"unexpected protected access");
                denied++;
            end
            if(dut.fabric.cpu_access && !dut.fabric.wr && reboot && dut.c_addr>=C0 && dut.c_addr<C0+324) begin
                if(dut.lock) $fatal(1,"read while locked");
                if(launches==1) residue++;
                else if(completes==1) readbacks++;
                else $fatal(1,"early read");
            end
            if(dut.fabric.cpu_access && dut.fabric.wr) case(dut.c_addr)
                'hf98: if(reboot) changed=dut.fabric.wd; else saved_addr=dut.fabric.wd;
                'hf9c: saved_info=dut.fabric.wd;
                'hf90: begin
                    if(diag!=8 || dut.fabric.wd!=expected_code || saved_addr!=expected_addr || saved_info!=expected_info)
                        $fatal(1,"bad FW snapshot");
                    recorded=1;
                end
                'hfa0: cause=dut.fabric.wd;
                'hf94: if(dut.fabric.wd=='hbad) begin
                    if(cause!=5 || reboot || denied!=1 || ack!=1) $fatal(1,"unexpected trap");
                    trapped=1;
                end
                'hff8: begin
                    if(dut.fabric.wd!=0 || !reboot || launches!=2 || completes!=1 || errors!=1 ||
                       pre_isr!=1 || post_isr!=1 || !trapped || done_ack!=1 || dut.irq || dut.lock ||
                       dut.control.pending!=0 || dut.control.err_code!=0 || collisions!=int'(collide) ||
                       residue!=81 || readbacks!=81 || changed!=partial || stall_cycles<2)
                        $fatal(1,"bad exit case=%0d status=%0d isr=%0d/%0d",mode,dut.fabric.wd,pre_isr,post_isr);
                    $display("IRQ_PASS case=%0d code=%02x addr=%08x info=%08x old=%0d late=%0d collisions=%0d fresh=%0d readbacks=%0d done_isr=%0d",
                             mode,expected_code[7:0],expected_addr,expected_info,partial,late,collisions,post,readbacks,post_isr);
                    $finish;
                end
                default: ;
            endcase
        end
    end
endmodule
