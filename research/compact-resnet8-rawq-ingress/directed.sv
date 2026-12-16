module directed;
  logic signed [31:0] in_c,in_corr,in_m,in_shift;
  wire ok;
  wire [54:0] oo, nn;
  integer count=0;
  proof_ingress U(in_c,in_corr,in_m,in_shift,ok,oo,nn);
  task check(input logic signed [31:0] c,d,m,s);
    logic signed [63:0] z, shift_ref;
    logic meta,neg,fit;
    logic [17:0] v;
    logic [54:0] exact;
    begin
      in_c=c; in_corr=d; in_m=m; in_shift=s;
      z=$signed({{32{c[31]}},c})+$signed({{32{d[31]}},d});
      shift_ref=-$signed({{32{s[31]}},s});
      meta=(m>0 && s>=-11 && s<=-7);
      neg=(z<0); fit=(z<=206542); v=neg?0:z[17:0];
      exact={neg,fit,meta,fit&&meta,v,shift_ref[32:0]};
      #1;
      if (oo!==exact || nn!==exact || ok!==1)
        $fatal(1,"INGRESS case=%0d C=%0d corr=%0d v=%0d oo=%h nn=%h ref=%h",count,c,d,v,oo,nn,exact);
      count=count+1;
    end
  endtask
  initial begin
    check(0,0,1,-7);
    check(-1,1,1,-11);
    check(-1,0,1,-11);
    check(1,-1,1,-9);
    check(-65536,65535,2,-10);
    check(-65536,65536,2,-10);
    check(65535,141006,7,-8);
    check(65535,141007,7,-8);
    check(65535,141008,7,-8);
    check(196608,9933,2147483647,-7);
    check(196608,9934,2147483647,-7);
    check(196608,9935,2147483647,-7);
    check(32'h80000000,32'h80000000,1,-9);
    check(32'h7fffffff,32'h7fffffff,1,-9);
    check(32'h80000000,32'h7fffffff,1,-9);
    check(32'h7fffffff,32'h80000001,1,-9);
    check(32'h80000001,32'h7fffffff,0,-9);
    check(65535,141007,-1,-9);
    check(65535,141007,1,-6);
    check(65535,141007,1,-12);
    check(65535,141007,1,32'h80000000);
    check(65535,141007,1,32'h7fffffff);
    $display("SIGNED64_DIRECTED_PASS n=%0d",count);
  end
endmodule
