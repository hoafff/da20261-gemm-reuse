module rawq_reduce(
 input logic [48:0] product, input logic [3:0] sh,
 output logic [7:0] qb
);
 // Valid sh: 7..11. product = v*m with v in 0..206542 and positive int32 m.
 wire [31:0] t = {13'd0,product[48:30]};
 wire [31:0] scaled = (t+32'd1+(32'd1<<sh))>>({1'b0,sh}+5'd1);
 assign qb = scaled>32'd255 ? 8'h7f : (scaled[7:0]^8'h80);
endmodule
