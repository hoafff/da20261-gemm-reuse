 // Pure wide transition: exact for every 49-bit R and 31-bit M, irrespective of validity.
 wire [50:0] f_dut_sum = {2'b0,prod_r} + ((prod_r & 49'd1) != 0 ? {2'b0,prod_m,18'd0}:51'd0);
 (* keep *) wire f_transition = !f_dut_sum[50] && prod_next==f_dut_sum[49:1];
 // Independent ghost samples validated operands, indexes V rather than DUT state LSB,
 // keeps a 50-bit state and appends at bit 18 using a full 51-bit expression.
 reg f_live;
 reg [17:0] f_v;
 reg [30:0] f_m;
 reg [3:0] f_shift;
 reg [4:0] f_j;
 reg [49:0] f_r;
 wire [17:0] f_lo = f_v >> f_j;
 wire [49:0] f_mask = {50{1'b1}} >> (6'd32+{1'b0,f_j});
 wire [50:0] f_update = {1'b0,f_r} + (f_lo[0] ? {2'b0,f_m,18'd0} : 51'd0);
 always @(posedge clk) begin
  if (rst||kill) begin
   f_live<=0;f_v<=0;f_m<=0;f_shift<=0;f_j<=0;f_r<=0;
  end else if(in_fire&&f_legal&&tags_ok) begin
   f_live<=1;f_v<=f_sv;f_m<=in_m[30:0];f_shift<=f_ss;f_j<=0;f_r<={32'd0,f_sv};
  end else if(f_live) begin
   if(f_j==18)f_live<=0;
   else begin f_j<=f_j+1'b1;f_r<=f_update[50:1];end
  end
 end
 (* keep *) wire f_serial_inv = (f_live==busy) &&
  (!f_live || (active && !full && f_j<=18 && f_v<=206542 && f_m!=0 &&
    f_shift>=7 && f_shift<=11 && remain==5'd18-f_j &&
    prod_m==f_m && sh_q==f_shift && {1'b0,prod_r}==f_r &&
    (f_r & f_mask)=={32'd0,f_lo}));
 (* keep *) wire f_serial_local = !f_live ||
  ((f_j==18 || (!f_update[50] && f_lo[0]==prod_r[0] &&
   f_update[49:1]==prod_next)) &&
    result_product==f_r[48:0] && result_shift==f_shift);
