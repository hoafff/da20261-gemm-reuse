`timescale 1ns/1ps
// Independent protocol peer: offsets are artificial fractions of one ref cycle,
// not delays measured at a package, board, translator or macro.
module edge_review;
  bit ref_clk=0, reset_n=1, load_ready=0;
  always #4 ref_clk=~ref_clk; // unit u=8 time units
  wire chip_clk,sys_rst_n,load_valid,load_data;
  wire [2:0] status;
  kiwi_host #(.DEMO(1)) host (
      .ref_clk, .reset_n,.chip_clk,.sys_rst_n,.load_valid,.load_data,.load_ready,
      .boot_run(1'b0),.boot_error(1'b0),.boot_timeout(1'b0),.result_valid(1'b0),.result_data(1'b0),.status);
  bit [2:0] prior;
  bit old_clk;
  integer ticks=0;
  always @(negedge ref_clk) begin
    ticks=ticks+1;
    if(chip_clk!==ticks[3]) $fatal(1,"clock period or phase");
    if (prior!=={sys_rst_n,load_valid,load_data} && !(old_clk && !chip_clk))
      $fatal(1,"off-phase pin change");
    old_clk=chip_clk;
    prior={sys_rst_n,load_valid,load_data};
  end
  task automatic restart(input integer shift);
    begin
      @(negedge chip_clk); #(8*shift+1) reset_n=0; load_ready=0;
      repeat(21) @(negedge ref_clk);
      if({sys_rst_n,load_valid,load_data,status}!==6'd0) $fatal(1,"failed to reset at phase %d",shift);
      reset_n=1;
      repeat(7) @(negedge chip_clk);
      #2;
      if(sys_rst_n!==1 || load_valid!==0 || status!==0) $fatal(1,"failed restart");
      load_ready=1;
      repeat(3) @(negedge chip_clk);
      #2;
      if(sys_rst_n!==1 || load_valid!==1 || status!==0) $fatal(1,"missing first bit");
    end
  endtask
  task automatic boundary(input integer skew);
    begin
      reset_n=0; load_ready=0;
      repeat(4) @(negedge chip_clk);
      #2 reset_n=1;
      @(posedge sys_rst_n);
      repeat(4096) @(posedge chip_clk);
      #(7*8+skew) load_ready=1;
      repeat(2) @(negedge chip_clk);
      #2;
      if(skew<0 && {sys_rst_n,load_valid,status}!==5'b11000) $fatal(1,"did not accept early");
      if(skew>0 && {sys_rst_n,load_valid,status}!==5'b00010) $fatal(1,"did not reject late");
      $display("last-ready-edge=4096 t=(7u%+d/8u) rst_n=%0b valid=%0b status=%0d",skew,sys_rst_n,load_valid,status);
    end
  endtask
  initial begin
    repeat(512) @(negedge chip_clk);
    if ({sys_rst_n,load_valid,load_data,status}!==6'd0) $fatal(1,"armed before reset");
    restart(0); // Start the first transfer before sweeping all interrupted-load offsets.
    for(integer p=0;p<16;p=p+1) restart(p);
    $display("reset-offsets=16/16 cold-idle=512");
    boundary(-1);
    boundary(+1);
    $display("PASS: synthetic host-only reset and aperture check"); $finish;
  end
  initial begin repeat(12000) @(posedge chip_clk); $fatal(1,"timeout"); end
endmodule
