`timescale 1ns/1ps
module tb_registers #(parameter bit EXPERIMENT = 0);
    bit clk;
    always #5 clk = !clk;
    bit rst_n, sel, enable, wr;
    logic [11:0] addr;
    logic [31:0] wd;
    logic [3:0] strb;
    wire [31:0] rd, a, b, c, end_a, end_b, end_c;
    wire [15:0] m, n, k;
    wire err, ready, irq, cmd, live, lock, halt, launch, complete, fatal_edge;
    bit cmd_ready=1, core_busy, native_done, native_err, native_tag_valid;
    bit [3:0] native_code;
    bit [7:0] native_panel, native_chunk, in_panel, in_chunk, stream_panel;
    bit cpu_debt, slot_full, reader_end, reader_b, infire, outfire, olast, in_stall, out_stall;
    bit [3:0] ikeep, okeep;
    bit dreq, dready=1, dwr, drv, data_fault, fault_write;
    bit [31:0] fault_addr, dma_diag_addr;
    bit meta_bad, last_ack, panel_ack, dma_held, dma_debt, dma_orphan, dma_agu_bad;
    bit dma_diag_valid, dma_diag_write, dma_diag_accepted;
    bit [7:0] dma_diag_panel, dma_diag_chunk;
    bit [4:0] committed;
    wire quiet = !dreq && !dma_debt && !dma_held;
    wire dma_quiet_next = !dreq && !(dma_debt && !(drv && !dma_orphan));
    r4_control #(.EXPERIMENT(EXPERIMENT)) ctl(.*);

    integer launches=0, checks=0, swept=0;
    bit have_sample;
    logic [31:0] staging[0:6];
    always @(posedge clk) if (launch) launches++;

    task automatic reset_ctl;
        @(negedge clk);
        rst_n=0; sel=0; enable=0; wr=0; addr=0; wd=0; strb=0;
        cmd_ready=1; core_busy=0; native_done=0; native_err=0;
        cpu_debt=0; slot_full=0; reader_end=0; infire=0; outfire=0;
        olast=0; in_stall=0; out_stall=0; dreq=0; dready=1; drv=0;
        dma_debt=0; dma_held=0; meta_bad=0; committed=0; panel_ack=0; last_ack=0;
        #1;
        if ({ready,err,irq,cmd,lock,live,launch,complete,fatal_edge,rd} !== '0)
            $fatal(1,"active reset");
        repeat(2) @(negedge clk);
        rst_n=1; have_sample=0;
        staging[0]=0; staging[1]=0; staging[2]=0;
        staging[3]='h1000; staging[4]='h2000; staging[5]='h3000; staging[6]=8192;
    endtask

    // Returns on the falling edge after ACCESS. A caller can change inputs
    // before the very next rising edge, including cmd_ready after admission.
    task automatic apb(input bit write_op, input int off, value, input logic [3:0] strobes,
                       input bit reject, input logic [31:0] expected=0, care=32'hffff_ffff);
        logic [31:0] lane_mask;
        integer index;
        @(negedge clk);
        sel=1; enable=0; wr=write_op; addr=12'(off); wd=value; strb=strobes;
        #1;
        if (ready!==1 || err!==0 || launch!==0) $fatal(1,"side effect in SETUP off=%03h",off);
        @(negedge clk);
        enable=1;
        #1;
        if (ready!==1 || err!==reject || (write_op || reject ? rd!==0 :
                                          (rd & care)!==(expected & care)))
            $fatal(1,"APB off=%03h w=%d strb=%h err=%b/%b rd=%08h exp=%08h mask=%08h",
                   off,wr,strb,err,reject,rd,expected,care);
        @(negedge clk);
        sel=0; enable=0;
        checks++;
        if (!reject) begin
            index=off/4;
            if (write_op && index>=8 && index<=14) begin
                lane_mask={{8{strobes[3]}},{8{strobes[2]}},{8{strobes[1]}},{8{strobes[0]}}};
                staging[index-8]=(staging[index-8] & ~lane_mask) | (value & lane_mask);
            end
            if (write_op && strobes[0] && (off==84 || (off==24 && value[0]))) have_sample=0;
            if (!write_op && off==88) have_sample=1;
        end
    endtask
    task automatic write32(input int off, value, input bit reject=0);
        apb(1,off,value,4'hf,reject);
    endtask
    task automatic read32(input int off, expected, input bit reject=0);
        apb(0,off,0,0,reject,expected);
    endtask
    task automatic shape(input int sm, sn, sk, limit);
        write32(32,sm); write32(36,sn); write32(40,sk); write32(56,limit);
    endtask
    task automatic diag(input int code, address, info);
        read32(72,code); read32(76,address); read32(80,info);
    endtask

    // Sweep the permission matrix with reserved bits written as zero. Ignore
    // variable read data here except for the staging mirror. Functional tests
    // below check values, reserved bits, immutable registers and IRQ behavior.
    task automatic sweep(input int expected_state);
        bit busy, bad_read, bad_write, cfg_word;
        logic [31:0] value;
        busy=expected_state==1 || expected_state==2 || expected_state==5 || expected_state==6;
        apb(0,28,0,0,0,expected_state<<8,32'hf00);
        for (int ix=0; ix<25; ix++) begin
            cfg_word=ix>=8 && ix<=14;
            value=cfg_word ? staging[ix-8] : 0;
            bad_write=cfg_word ? busy : !(ix==6 || ix==16 || ix==17 || ix==21);
            for (int bs=0; bs<16; bs++) begin
                bad_read=(bs!=0 || ix==6 || (ix==23 && !have_sample));
                apb(0,4*ix,0,4'(bs),bad_read,value,cfg_word ? 32'hffff_ffff : 32'd0);
                apb(1,4*ix,value,4'(bs),bad_write);
                swept+=2;
            end
        end
        apb(0,28,0,0,0,expected_state<<8,32'hf00);
    endtask

    task automatic reject_config(input int sm, sn, sk, ba, bb, bc, limit, code, bad_addr);
        reset_ctl();
        shape(sm,sn,sk,limit);
        write32(44,ba); write32(48,bb); write32(52,bc);
        write32(24,1,1);
        diag(code,bad_addr,(code>=2 && code<=4) ? 32'hffff0101 : 32'hffff0001);
        read32(28,'h424); read32(64,2); read32(60,'hffff0000);
        if (lock || cmd || live) $fatal(1,"config reject acquired ownership");
    endtask

    initial begin
        reset_ctl();
        read32(0,'h44413236);
        read32(4,EXPERIMENT ? 'h80030001 : 'h00030000);
        read32(8,EXPERIMENT ? 'h707f : 'hf07f);
        read32(12,EXPERIMENT ? 'h40080802 : 'h20080802);
        read32(16,'h00802020); read32(20,'h10048001); read32(24,0,1);
        read32(28,'h28); read32(60,'hffff0000);
        read32(64,0); read32(68,0); diag(0,0,0); read32(84,0);
        read32(92,0,1); read32(88,0); read32(92,0); read32(96,0);
        for (int i=0; i<7; i++) read32(32+4*i,staging[i]);
        sweep(0);
        write32(32,'ha1b2c3d4); apb(1,32,'h1f2e3d4c,4'b0101,0);
        read32(32,'ha12ec34c);
        apb(1,32,'hffffffff,0,0); read32(32,'ha12ec34c);
        // Invalid transfers neither alias a register nor create a diagnostic/snapshot.
        write32(33,0,1); read32(33,0,1); apb(1,'h064,0,0,1); read32('hffc,0,1);
        write32(24,3,1); apb(1,24,'h100,2,1); apb(1,24,'h100,1,0);
        write32(64,4,1); write32(68,4,1); write32(84,8,1);
        diag(0,0,0); read32(64,0);

        // The selector strobe, not a selector value transition, consumes the snapshot.
        write32(84,7); read32(92,0,1); read32(88,0); read32(92,0);
        apb(1,84,7,2,0); read32(92,0); apb(1,84,'h100,2,1); read32(92,0);
        apb(1,84,7,1,0); read32(92,0,1);

        // Every rejection starts from a fresh diagnostic epoch. Also collide
        // preflight classes and distinguish the first offending object by address.
        reject_config('h10001,1,1,'h1001,'h4000,'h3000,1,1,0);
        reject_config(1,33,1,'h1000,'h2000,'h3000,0,1,0);
        reject_config(1,1,129,'h1000,'h2000,'h3000,0,1,0);
        reject_config(1,1,1,'h1001,'h2002,'h3004,0,2,'h1001);
        reject_config(1,1,1,'h1000,'h2002,'h3004,0,2,'h2002);
        reject_config(1,1,1,'h1000,'h4000,'h3004,0,2,'h3004);
        reject_config(32,32,128,'hfffffff8,'h4000,'h5000,1,3,'hfffffff8);
        reject_config(1,1,1,'h1000,'h4000,'h4008,0,3,'h4000);
        reject_config(1,32,1,'h1000,'h2000,'h3ff8,0,3,'h3ff8);
        reject_config(8,8,8,'h1000,'h1008,'h1010,1,4,'h1008);
        reject_config(8,8,8,'h1000,'h2000,'h1010,1,4,'h1010);
        reject_config(8,8,8,'h1000,'h2000,'h2010,1,4,'h2010);
        reject_config(1,1,1,'h1000,'h2000,'h3000,1,5,0);
        reject_config(1,1,1,'h1000,'h2000,'h3000,4095,5,0);
        // Preserve all three words of a first failure with a nonzero address.
        reject_config(1,1,1,'h1000,'h2003,'h3000,0,2,'h2003);
        write32(68,2);
        if (!irq) $fatal(1,"unmask pending error");
        write32(68,0);
        if (irq) $fatal(1,"mask pending error");
        sweep(4);
        write32(24,1,1); read32(64,2);
        write32(64,1); read32(64,2); apb(1,64,2,2,0); read32(64,2);
        write32(64,2); read32(28,'h42c); diag(2,'h2003,'hffff0101);
        write32(48,'h2000); write32(32,'hffff0001);
        write32(24,1,1); read32(64,2); diag(2,'h2003,'hffff0101);
        write32(64,3); shape(32,32,128,0);

        // Only an eligible START can clear the first diagnostic.
        cpu_debt=1; write32(24,1,1); cpu_debt=0;
        cmd_ready=0; write32(24,1,1); cmd_ready=1;
        slot_full=1; write32(24,1,1); slot_full=0;
        in_stall=1; write32(24,1,1); in_stall=0;
        dreq=1; write32(24,1,1); dreq=0;
        dma_debt=1; write32(24,1,1); dma_debt=0;
        read32(64,0); diag(2,'h2003,'hffff0101);
        read32(88,0); read32(92,0);
        write32(24,1); cmd_ready=0;
        if (!lock || !cmd || launches!=1 || m!=32 || n!=32 || k!=128 ||
            end_a!='h2000 || end_b!='h3000 || end_c!='h4000)
            $fatal(1,"maximum-shape snapshot");
        diag(0,0,0); read32(60,'h00ff1000); read32(92,0,1);
        read32(96,0); sweep(1);
        apb(1,24,1,0,0); write32(24,1,1);
        cmd_ready=1; @(negedge clk);
        sweep(2); read32(96,0);

        // Expose an unanswered request throughout DRAIN, then pay it on this
        // edge. The very next STATUS sample must see HALT and MEM_QUIET.
        @(negedge clk);
        dma_debt=1; native_err=1; native_code=2;
        @(negedge clk);
        native_err=0; native_code=0;
        read32(28,'h515); sweep(5); read32(64,2);
        @(negedge clk); drv=1;
        @(negedge clk); drv=0; dma_debt=0;
        read32(28,'h635); sweep(6); write32(64,2); read32(28,'h635);

        // Reach SUCCESS with one legitimate terminal beat, t+1 done and a
        // matched final C ACK. Finish the access sweep in the unlocked state.
        reset_ctl();
        shape(1,1,1,0); write32(24,1);
        @(negedge clk);
        reader_end=1; outfire=1; olast=1; okeep=15;
        @(negedge clk); outfire=0; olast=0; cmd_ready=0; native_done=1;
        @(negedge clk); native_done=0; cmd_ready=1;
        slot_full=1; dma_debt=1; dma_diag_write=1; fault_write=1;
        drv=1; panel_ack=1; last_ack=1;
        #1; if (!complete) $fatal(1,"missing terminal ACK completion");
        @(negedge clk); slot_full=0; dma_debt=0; drv=0; panel_ack=0; last_ack=0; committed=1;
        read32(28,'h322); read32(60,'hff000101); read32(64,1); sweep(3);
        write32(24,1,1); write32(32,0); write32(64,1); read32(28,'h32a);
        write32(24,1,1); read32(28,'h424); read32(60,'hff000101);
        if (launches!=2 || swept!=25*2*16*7) $fatal(1,"access coverage");
        $display("REGS_PASS transfers=%0d permission_cells=%0d states=7 launches=%0d",checks,swept,launches);
        $finish;
    end
endmodule
