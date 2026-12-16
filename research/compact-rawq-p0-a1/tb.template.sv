`timescale 1ns/1ps
module a1_tb;
    logic clk=0; always #6 clk=~clk;
    logic sys_rst_n=1;
    //BEGIN_EXACT_RESET
@SYNC@
    //END_EXACT_RESET

    localparam [31:0] A0=32'h1000,A1=32'h1004,B0=32'h1800,B1=32'h1804,
                      C0=32'h2000,C1=32'h2004,HCPU=32'h0040,F0=32'h0840;
    localparam [31:0] SA0=32'hae091ac3,SA1=32'h7654fedc,SB0=32'h1020fdb7,SB1=32'h09ee78c1,
                      SC0=32'h55aabb99,SC1=32'h19d2e4f3,SH=32'h8c7e5a1b,SF0=32'h211cba43,
                      HELD_VALUE=32'hd53af6b7,WRITE_VALUE=32'h906bd42d;
    logic [31:0] a=A0,b=B0,c=C0,end_a=A0+8,end_b=B0+8,end_c=C0+8;
    logic lock=0,halt=0,want_r=0,want_w=0,reader_b=0;
    logic [31:0] ra=0,wa=0,wd=0;
    logic [15:0] m=16,n=16,k=28;
    logic [7:0] in_panel=0,in_chunk=0,write_panel=0;
    logic ra_overflow=0,wa_overflow=0;
    logic take_r,take_w,read_ok,write_ok,fault,fault_write,quiet;
    logic [31:0] fault_addr;
    logic dreq,dwr,dready,drv,derr,d_rsp_ambiguous;
    logic [31:0] daddr,ddata,dread;
    logic dma_held,dma_debt,dma_quiet_next,dma_orphan,dma_agu_bad;
    logic dma_diag_valid,dma_diag_write,dma_diag_accepted;
    logic [31:0] dma_diag_addr;
    logic [7:0] dma_diag_panel,dma_diag_chunk;
    logic c_valid=0,c_write=0,c_ready,c_rv,c_err;
    logic [31:0] c_addr=0,c_wd=0,c_rd; logic [3:0] c_strb=0;
    logic fetch_req_valid=0,fetch_req_ready,fetch_rsp_valid,fetch_rsp_error;
    logic [31:0] fetch_req_addr=0,fetch_rsp_data;
    // Compact E1/TK64 parameterization, matching r4_soc A_ONLY=DMA_E1=1.
    r4_issuer #(.E1(1), .TK(64)) issuer (
        .clk, .rst_n, .halt, .want_r(want_r), .want_w(want_w), .ra, .wa, .wd,
        .a, .end_a, .b, .end_b, .c, .end_c, .m, .n, .k, .reader_b, .in_panel, .in_chunk,
        .write_panel, .ra_overflow, .wa_overflow, .rv_ambiguous(d_rsp_ambiguous),
        .take_r(take_r), .take_w(take_w),
        .read_ok(read_ok), .write_ok(write_ok), .fault, .fault_write, .fault_addr, .quiet,
        .dma_held, .dma_debt, .dma_quiet_next, .dma_orphan, .dma_agu_bad,
        .dma_diag_valid, .dma_diag_write, .dma_diag_accepted,
        .dma_diag_addr, .dma_diag_panel, .dma_diag_chunk,
        .req(dreq), .write(dwr), .addr(daddr), .data(ddata),
        .ready(dready), .rv(drv), .err(derr)
    );
    r4_fabric #(.DMA_E1(1)) fabric (
        .clk, .rst_n, .lock, .base_a(a), .end_a, .base_b(b), .end_b, .base_c(c), .end_c,
        .fetch_req_valid, .fetch_req_addr, .fetch_req_ready,
        .fetch_rsp_valid, .fetch_rsp_data, .fetch_rsp_error,
        .c_valid, .c_write, .c_addr, .c_wdata(c_wd), .c_strb, .c_ready,
        .c_rsp_ready(rst_n), .c_rvalid(c_rv), .c_error(c_err), .c_rdata(c_rd),
        .d_valid(dreq), .d_write(dwr), .d_addr(daddr), .d_wdata(ddata),
        .d_strb(dwr ? 4'hf : 4'h0), .d_ready(dready), .d_rsp_ready(rst_n),
        .d_rvalid(drv), .d_error(derr), .d_rdata(dread), .d_rsp_ambiguous
    );

    string label="BOOT_RESET";
    int tick=0;
    // Sampling only on posedge in the active region, before RTL's NBA updates.
    always @(posedge clk) begin
        tick=tick+1;
        $display("T %0d %0.0f %s sys=%b rst=%b lock=%b C=%b%b%b%b%b ca=%08h cw=%08h cm=%h cr=%08h D=%b%b%b%b%b da=%08h dw=%08h dr=%08h F=%b%b%b%b fa=%08h fr=%08h P=%b%b%b%b pi=%03h pd=%08h pm=%h I=%b%b%b%b%b%b%b%b%b%b%b diag=%b%b%b dia=%08h dip=%02h dic=%02h ff=%b%b faul=%08h W=%b%b%b ra=%08h wa=%08h wad=%08h",
            tick,$realtime,label,sys_rst_n,rst_n,lock,c_valid,c_ready,c_write,c_rv,c_err,c_addr,c_wd,c_strb,c_rd,
            dreq,dready,dwr,drv,derr,daddr,ddata,dread,
            fetch_req_valid,fetch_req_ready,fetch_rsp_valid,fetch_rsp_error,fetch_req_addr,fetch_rsp_data,
            fabric.cpu_access,fabric.dma_access,fabric.ce0,fabric.wr,fabric.word_index,fabric.wd,fabric.mask,
            take_r,take_w,dma_held,dma_debt,read_ok,write_ok,fault,fault_write,
            dma_orphan,dma_agu_bad,d_rsp_ambiguous,dma_diag_valid,dma_diag_write,dma_diag_accepted,
            dma_diag_addr,dma_diag_panel,dma_diag_chunk,fabric.ce1,fabric.collision,
            fault_addr,want_r,want_w,reader_b,ra,wa,wd);
    end

    task automatic drive_slot;
        @(negedge clk); #1;
    endtask
    task automatic after_rise;
        @(posedge clk); #1;
    endtask
    task automatic clear_cpu;
        c_valid=0; c_write=0; c_addr=0; c_wd=0; c_strb=0;
    endtask
    task automatic clear_dma;
        want_r=0; want_w=0; reader_b=0; ra=0; wa=0; wd=0; in_panel=0; write_panel=0;
    endtask
    task automatic cpu_xfer(input string tag, input bit w, input logic [31:0] addr, data,
                           input logic [3:0] mask);
        drive_slot();
        label={tag,"_REQ"}; c_valid=1; c_write=w; c_addr=addr; c_wd=data; c_strb=mask;
        after_rise();
        drive_slot();
        label={tag,"_RET"}; clear_cpu();
        after_rise();
    endtask
    task automatic release_after_four(input string tag, input integer low_count);
        repeat (low_count) after_rise();
        drive_slot();
        label={tag,"_SYNC"}; sys_rst_n=1;
        repeat (2) after_rise();
        if (rst_n !== 1'b1) $fatal(1,"did not release at second rising edge");
    endtask
    task automatic warmcut(input string tag,input logic exp_held,exp_debt,exp_cv,exp_dv,exp_owner);
        if (clk !== 1'b1 || {dma_held,dma_debt,c_rv,drv,fabric.p0_valid,fabric.p0_dma} !==
            {exp_held,exp_debt,exp_cv,exp_dv,1'b1,exp_owner})
            $fatal(1,"wrong old state for cut %s",tag);
        #1; // accepted (or held) at posedge, assert +2ns; falling follows +6ns.
        $display("CUT %s %0d %0.0f %b%b%b%b%b%b diag=%08h d=%b%b%b da=%08h dw=%08h",tag,tick,$realtime,
                 dma_held,dma_debt,c_rv,drv,fabric.p0_valid,fabric.p0_dma,dma_diag_addr,dreq,dready,dwr,daddr,ddata);
        label={tag,"_RESET"}; sys_rst_n=0; lock=0;
        #1;
        if ({rst_n,dreq,drv,c_rv,fetch_rsp_valid,dma_held,dma_debt,fabric.p0_valid,fabric.p0_dma} !== '0)
            $fatal(1,"async flush %s",tag);
        $display("FLUSH %s %0d %0.0f 000000000",tag,tick,$realtime);
        clear_cpu(); clear_dma();
    endtask
    // One model-internal probe, read-only. Confirms mutation time of accepted
    // write storage; it is not used as logical response evidence.
    wire [31:0] w_peek;
`ifdef A1_MACRO
    assign w_peek=fabric.u_sysram.banks[4].ram.mem[1];
`else
    assign w_peek=fabric.u_sysram.mem[2049];
`endif

    initial begin
        #1; sys_rst_n=0;
        release_after_four("BOOT",4);
        cpu_xfer("SEED_A0",1,A0,SA0,4'hf);
        cpu_xfer("SEED_A1",1,A1,SA1,4'hf);
        cpu_xfer("SEED_B0",1,B0,SB0,4'hf);
        cpu_xfer("SEED_B1",1,B1,SB1,4'hf);
        cpu_xfer("SEED_C0",1,C0,SC0,4'hf);
        cpu_xfer("SEED_C1",1,C1,SC1,4'hf);
        cpu_xfer("SEED_H",1,HCPU,SH,4'hf);
        cpu_xfer("SEED_F",1,F0,SF0,4'hf);
        cpu_xfer("MASK_F",1,F0,32'hc1c2c3c4,4'h5);
        drive_slot();
        label="ARM_RESET"; sys_rst_n=0; // normal reset to set arbiter initial turn before H.
        release_after_four("ARM",4);

        drive_slot();
        label="H_OLD"; lock=1; want_w=1; wa=C0; wd=HELD_VALUE; write_panel=2;
        c_valid=1; c_addr=HCPU;
        after_rise();
        clear_cpu(); clear_dma(); // producers consumed first offer/accept; held record must survive.
        warmcut("H",1,0,1,0,0);
        release_after_four("H",4);
        cpu_xfer("H_C0",0,C0,0,0);

        drive_slot();
        label="R_OLD"; lock=1; want_r=1; reader_b=1; ra=B0; in_panel=3;
        after_rise();
        clear_cpu(); clear_dma(); // producers consumed first offer/accept; held record must survive.
        warmcut("R",0,1,0,1,1);
        #7; // posedge +10ns after model Q launch and before next response edge.
        $display("RAW_RESET_B %0d %0.0f rst=%b rv=%b crv=%b raw=%08h dr=%08h cr=%08h",
                 tick,$realtime,rst_n,drv,c_rv,fabric.p0_q,dread,c_rd);
        release_after_four("R",4);

        // Drive off-edge at second synchronizer rise+1, earliest safe R3 acceptance.
        label="R_NEW_B"; lock=1; want_r=1; reader_b=1; ra=B1; in_panel=0;
        after_rise();
        label="R_NEW_A"; reader_b=0; ra=A0; in_panel=1;
        after_rise();
        label="R_NEW_DONE"; clear_dma();
        after_rise();

        drive_slot();
        label="W_OLD"; want_w=1; wa=C1; wd=WRITE_VALUE; write_panel=1;
        after_rise();
        clear_cpu(); clear_dma(); // producers consumed first offer/accept; held record must survive.
        warmcut("W",0,1,0,1,1);
        $display("W_MEM early %0d %0.0f rst=%b word=%08h",tick,$realtime,rst_n,w_peek);
        #4;
        $display("W_MEM late %0d %0.0f rst=%b word=%08h",tick,$realtime,rst_n,w_peek);
        release_after_four("W",4);
        cpu_xfer("W_C1",0,C1,0,0);

        // Deliberately not a legal full SoC job: no controller lock, but the
        // standalone issuer presents a legal A read to the real fabric guard.
        drive_slot();
        label="G_REQ"; lock=0; want_r=1; ra=A1; in_panel=2;
        c_valid=1; c_addr=HCPU;
        fetch_req_valid=1; fetch_req_addr=F0;
        after_rise();
        drive_slot();
        label="G_ERR"; lock=1; reader_b=1; ra=B0; in_panel=3;
        clear_cpu(); fetch_req_valid=0; fetch_req_addr=0;
        after_rise();
        drive_slot();
        label="G_POST_ERR_IDLE"; clear_dma(); lock=0;
        after_rise();

        cpu_xfer("AUDIT_A0",0,A0,0,0);
        cpu_xfer("AUDIT_A1",0,A1,0,0);
        cpu_xfer("AUDIT_B0",0,B0,0,0);
        cpu_xfer("AUDIT_B1",0,B1,0,0);
        cpu_xfer("AUDIT_C0",0,C0,0,0);
        cpu_xfer("AUDIT_C1",0,C1,0,0);
        cpu_xfer("AUDIT_H",0,HCPU,0,0);
        cpu_xfer("AUDIT_F",0,F0,0,0);
        drive_slot();
        label="DONE";
        after_rise();
        $display("COMPLETE %0d %0.0f",tick,$realtime);
        $finish;
    end
    initial begin #2000; $fatal(1,"watchdog"); end
endmodule
