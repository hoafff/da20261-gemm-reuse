// Compare a bit slice of the real circular FIFO to a shift-register queue.
module compact_fifo_formal #(parameter integer DEPTH=2)(
    input wire clk,clear,in_valid,out_ready,in_data);
    reg rst_n=0;
    always @(posedge clk) rst_n<=1;
    localparam integer CW=$clog2(DEPTH+1);
    wire [CW-1:0] count;
    wire out_valid,in_ready,out_data;
    rv_fifo #(.DEPTH(DEPTH),.WIDTH(1)) dut(.*);
    reg [CW-1:0] used=0;
    reg [DEPTH-1:0] refq;
    wire pop=used!=0 && out_ready;
    wire push=in_valid && (pop || used<DEPTH);
    reg replaced=0;
    always @(posedge clk) begin
        if(!rst_n || clear) begin
            assert(!in_ready && !out_valid);
            used<=0;
            replaced<=0;
        end else begin
            assert(used<=DEPTH && used==count);
            assert(out_valid==(used!=0));
            assert(in_ready==(pop || used<DEPTH));
            if(used!=0) assert(out_data==refq[0]);
            if(pop) refq<=refq>>1;
            if(push) refq[used-pop]<=in_data;
            used<=used+push-pop;
            if(push && pop && used==DEPTH) replaced<=1;
            cover(used==DEPTH && in_valid && !out_ready);
            cover(replaced && used==0);
        end
    end
endmodule
