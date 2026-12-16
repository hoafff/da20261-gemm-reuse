 // Independent full-width admission, compared for all input tuples.
 wire signed [33:0] f_z = $signed({{2{in_c[31]}}, in_c}) +
                       $signed({{2{in_corr[31]}}, in_corr});
 wire f_legal = f_z < 34'sd206543 && in_m[31]==0 && in_m!=0 &&
   (in_shift==32'hfffffff9 || in_shift==32'hfffffff8 || in_shift==32'hfffffff7 ||
    in_shift==32'hfffffff6 || in_shift==32'hfffffff5);
 wire [17:0] f_sv = f_z[33] ? 18'd0 : f_z[17:0];
 wire [3:0] f_ss = 4'd0 - in_shift[3:0];
 (* keep *) wire f_input_ok = tuple_ok==f_legal &&
   (!f_legal || (f_sv==v && s_mag=={29'd0,f_ss}));
 // A reference trace over sampled operands: the contribution of stage j is
 // m*2^j if source bit j was set. 50 bits of ghost prefix forbid modulo loss.
 reg f_live;
 reg [17:0] f_v;
 reg [30:0] f_m;
 reg [3:0] f_s;
 reg [4:0] f_j;
 reg [49:0] f_prefix;
 wire [17:0] f_rd = f_v >> f_j;
 wire [48:0] f_weight = {18'd0,f_m} << f_j;
 wire [49:0] f_sum = f_prefix + (f_rd[0] ? {1'b0,f_weight} : 50'd0);
 wire [5:0] f_lim = 6'd31+{1'b0,f_j};
 always @(posedge clk) begin
  if(rst||kill)begin
   f_live<=0; f_v<=0; f_m<=0; f_s<=0; f_j<=0; f_prefix<=0;
  end else if(in_fire&&f_legal&&tags_ok)begin
   f_live<=1; f_v<=f_sv; f_m<=in_m[30:0]; f_s<=f_ss; f_j<=0; f_prefix<=0;
  end else if(f_live)begin
   if(f_j==17)f_live<=0;
   else begin f_j<=f_j+1'b1; f_prefix<=f_sum; end
  end
 end
 (* keep *) wire f_serial_inv = (f_live==busy) &&
 (!f_live || (active&&!full&&f_j<=17&&f_v<=206542&&f_m!=0&&f_s>=7&&f_s<=11 &&
  remain==5'd18-f_j && xrem==f_rd && addend==f_weight && sh_q==f_s &&
  {1'b0,acc}==f_prefix && (f_prefix>>f_lim)==0));
 (* keep *) wire f_serial_local = !f_live ||
  (!f_sum[49] && (f_sum>>(f_lim+1'b1))==0 &&
    result_product==f_sum[48:0] && result_shift==f_s);
