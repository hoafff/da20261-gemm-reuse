module rv_fifo #(
 parameter integer WIDTH=73, DEPTH=2,
 parameter integer COUNT_W=$clog2(DEPTH+1)
)(
 input wire clk,rst_n,clear,
 input wire in_valid, output wire in_ready, input wire [WIDTH-1:0] in_data,
 output wire out_valid, input wire out_ready, output wire [WIDTH-1:0] out_data,
 output reg [COUNT_W-1:0] count
);
 generate if(WIDTH<1||DEPTH<1||COUNT_W<$clog2(DEPTH+1)) begin:invalid_fifo_parameters
   GEMM_FIFO_REQUIRES_POSITIVE_WIDTH_DEPTH_AND_SUFFICIENT_COUNT_WIDTH invalid_configuration();
 end endgenerate
 localparam integer PTR_W=(DEPTH<=1)?1:$clog2(DEPTH);
 reg [WIDTH-1:0] data[0:DEPTH-1];
 reg [PTR_W-1:0] wr_ptr,rd_ptr;
 wire push=in_valid&&in_ready, pop=out_valid&&out_ready;
 assign out_valid=rst_n&&!clear&&(count!=0);
 assign in_ready=rst_n&&!clear&&((count<DEPTH)||pop);
 assign out_data=data[rd_ptr];
 always @(posedge clk or negedge rst_n) begin
   if(!rst_n) begin count<=0;wr_ptr<=0;rd_ptr<=0;end
   else if(clear) begin count<=0;wr_ptr<=0;rd_ptr<=0;end
   else begin
     if(push) begin
       data[wr_ptr]<=in_data;
       wr_ptr<=(wr_ptr==DEPTH-1)?0:wr_ptr+1'b1;
     end
     if(pop) rd_ptr<=(rd_ptr==DEPTH-1)?0:rd_ptr+1'b1;
     case({push,pop})
       2'b10:count<=count+1'b1;
       2'b01:count<=count-1'b1;
       default:count<=count;
     endcase
   end
 end
endmodule
