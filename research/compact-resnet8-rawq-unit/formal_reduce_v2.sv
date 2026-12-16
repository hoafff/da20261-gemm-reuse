module formal_reduce(
 input [48:0] product, input [3:0] sh,
 output ok, output [7:0] candidate,oracle
);
 rawq_reduce dut(.product(product),.sh(sh),.qb(candidate));
 wire [50:0] p={2'b0,product};
 wire [50:0] ref1=(p+51'd1073741824)>>31;
 wire [50:0] ref2=(ref1+(51'd1<<(sh-4'd1)))>>sh;
 wire [7:0] clipped=ref2>51'd255 ? 8'd255 : ref2[7:0];
 assign oracle=clipped-8'd128;
 assign ok=(sh<7 || sh>11) || candidate==oracle;
endmodule
