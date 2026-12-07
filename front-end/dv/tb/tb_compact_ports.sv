`timescale 1ns/1ps
module tb_compact_ports;
    bit clk;
    always #6 clk = !clk;
    bit ce0, we0, ce1;
    bit [3:0] mask;
    bit [11:0] a0, a1;
    bit [31:0] wd;
    wire [31:0] q0, q1, oq;
    r4_system_sram sys(.clk,.ce0,.we0,.addr0(a0),.wmask0(mask),.wdata0(wd),
                       .rdata0(q0),.ce1,.addr1(a1),.rdata1(q1));
    r4_operand_sram op(.clk,.re(ce0 && !we0),.we(ce0 && we0),.addr(a0[6:0]),
                       .wmask(mask),.wdata(wd),.rdata(oq));
    logic [31:0] sys_ref[4096], op_ref[128], expected0, expected1, expected_op;
    bit valid0, valid1, fabric_done;
    int samples;
    task automatic step(input bit en, wr, input int word0, input bit [3:0] lanes,
                        input int data, input bit fetch, input int word1);
        ce0=en; we0=wr; a0=12'(word0); mask=lanes; wd=data; ce1=fetch; a1=12'(word1);
        @(posedge clk);  // Same edge on which a downstream register consumes Q.
        if (valid0 && (q0 !== expected0 || oq !== expected_op))
            $fatal(1,"P0/operand capture %0d: %h/%h, expected %h/%h",samples,q0,oq,expected0,expected_op);
        if (valid1 && q1 !== expected1) $fatal(1,"P1 capture %0d: %h expected %h",samples,q1,expected1);
        if (fetch) begin expected1=sys_ref[a1]; valid1=1; end
        if (en && !wr) begin expected0=sys_ref[a0]; expected_op=op_ref[a0[6:0]]; valid0=1; end
        if (en && wr) for (int b=0;b<4;b++) if (lanes[b]) begin
            sys_ref[a0][8*b+:8]=data[8*b+:8]; op_ref[a0[6:0]][8*b+:8]=data[8*b+:8];
        end
        samples++;
        #1;
    endtask

    compact_fabric_edges collision_test(.clk,.done(fabric_done));
    initial begin
        for (int b=0;b<8;b++) begin
            step(1,1,b*512,15,'h7213a954 ^ b,0,0);
            step(1,1,b*512+511,15,'he6872400 + b,0,0);
        end
        for (int b=0;b<8;b++) begin
            step(1,0,b*512+511,0,0,1,((b+1)%8)*512);
            step(1,0,b*512,0,0,1,b*512);
        end
        for (int m=0;m<16;m++) begin
            int w=(m%8)*512+511;
            step(1,1,w,4'(m),'hf19653b2 ^ (m*'h11111111),1,w-511);
            step(1,0,w,0,0,1,w);
            step(0,0,0,0,0,0,0);
        end
        repeat(7) step(0,0,0,0,0,0,0);
        if (!fabric_done) $fatal(1,"fabric sequences incomplete");
        $display("COMPACT_PORTS_PASS banks=8 masks=16 samples=%0d collision_retry=1 held=7",samples);
        $finish;
    end
endmodule

module compact_fabric_edges(input logic clk, output bit done);
    bit rst_n, cv, wr, crdy, fv;
    logic [31:0] ca, wd, fa;
    wire cready, cvalid, cerr, fready, fvalid, ferr;
    wire [31:0] cq, fq;
    r4_fabric #(.DMA_E1(1)) fabric(
        .clk,.rst_n,.lock(1'b0),.base_a('0),.end_a('0),.base_b('0),.end_b('0),.base_c('0),.end_c('0),
        .fetch_req_valid(fv),.fetch_req_addr(fa),.fetch_req_ready(fready),
        .fetch_rsp_valid(fvalid),.fetch_rsp_data(fq),.fetch_rsp_error(ferr),
        .c_valid(cv),.c_write(wr),.c_addr(ca),.c_wdata(wd),.c_strb(wr ? 4'hf : 4'h0),
        .c_ready(cready),.c_rsp_ready(crdy),.c_rvalid(cvalid),.c_error(cerr),.c_rdata(cq),
        .d_valid(1'b0),.d_write(1'b0),.d_addr('0),.d_wdata('0),.d_strb('0),.d_ready(),
        .d_rsp_ready(1'b1),.d_rvalid(),.d_error(),.d_rsp_ambiguous(),.d_rdata());
    localparam int A='h1000, B='h1004, C='h1800;
    logic [31:0] memory[4096], c_expected, f_expected;
    bit pc, pf;
    task automatic edge_check(input bit send, write, input int addr, data, input bit accept_return,
                              fetch, input int faddr, input bit grant_c, grant_f);
        cv=send; wr=write; ca=addr; wd=data; crdy=accept_return; fv=fetch; fa=faddr;
        @(posedge clk);
        if ({cv && cready,fv && fready} !== {grant_c,grant_f}) $fatal(1,"fabric grant");
        if ({cvalid,fvalid} !== {pc,pf} || (pc && (cerr || cq!==c_expected)) ||
            (pf && (ferr || fq!==f_expected))) $fatal(1,"fabric response at consumer");
        pc = (pc && !accept_return) || grant_c;
        pf = grant_f;
        if (grant_f) f_expected=memory[faddr/4];
        if (grant_c) begin
            c_expected=write ? 0 : memory[addr/4];
            if (write) memory[addr/4]=data;
        end
        #1;
    endtask
    initial begin
        repeat(2) @(negedge clk);
        rst_n=1;
        edge_check(1,1,A,'h12345678,1, 1,A, 1,0); // P1 retries on the next edge.
        edge_check(0,0,0,0,1, 1,A, 0,1);
        edge_check(1,1,B,'habcdef01,1, 1,A, 1,1); // Same bank, different word.
        edge_check(0,0,0,0,1, 1,B, 0,1);
        edge_check(1,1,C,'h1551,1, 1,B, 1,1);
        edge_check(0,0,0,0,1, 1,C, 0,1);
        edge_check(1,0,A,0,0, 1,A, 1,1);
        for (int i=0;i<7;i++) edge_check(1,0,B,0,0, 1,(i%2 ? C : B), 0,1);
        edge_check(0,0,0,0,1, 0,0, 0,0);
        edge_check(1,0,C,0,1, 1,B, 1,1);
        edge_check(0,0,0,0,1, 0,0, 0,0);
        done=1;
    end
endmodule
