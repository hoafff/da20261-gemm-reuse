`timescale 1ns/1ps
module a2_tb;
 logic clk=0;
 always #6 clk=~clk;
 wire n_done,d_done;
 nominal n(.clk,.done(n_done));
 directed d(.clk,.done(d_done));
 initial begin
  wait(n_done&&d_done);
  $display("A2A_DIRECTED_AND_NOMINAL_PASS");
  $finish;
 end
 initial begin #1500000;$fatal(1,"A2 bounded watchdog");end
endmodule
