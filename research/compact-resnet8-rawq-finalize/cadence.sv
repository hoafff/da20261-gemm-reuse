`timescale 1ns/1ps
module cadence #(parameter FINALIZE=1);
 logic clk=0;
 always #5 clk=~clk;
 logic rst=1,kill=0,start_valid=0,in_valid=0,out_ready=0;
 logic [7:0] start_epoch=0,in_epoch=0,out_epoch;
 logic [5:0] in_word=0,out_word;
 logic [1:0] in_lane=0;
 logic signed [31:0] in_c=0,in_corr=0,in_m=1,in_shift=-7;
 logic start_ready,in_ready,out_valid,out_last,out_commit,out_done,active,busy,fault_event,faulted,killed;
 logic [31:0] out_data;
 logic [3:0] out_keep;
 integer tick=0, receipts=0, g[0:7], f, base_fire, i;
 bit score=0;
 logic [31:0] truth;
 logic [50:0] held;
 rawq_u #(.SERIAL(1)) dut(.*);
 function automatic logic [7:0] oracle(input logic signed [31:0] a,b,m,ns);
  logic signed [63:0] z;
  logic [63:0] product, first, second;
  integer s;
  begin
   z=$signed({{32{a[31]}},a})+$signed({{32{b[31]}},b});
   s=-ns;product=(z<0?64'd0:$unsigned(z))*$unsigned(m);
   first=(product+64'd1073741824)>>31;
   second=(first+(64'd1<<(s-1)))>>s;
   if(second>255)oracle=8'h7f;
   else oracle=second[7:0]^8'h80;
  end
 endfunction
 always @(posedge clk) begin
  tick=tick+1;
  if (out_commit && score) begin
    if(out_epoch!==8'd11 || out_word!==receipts[5:0] || out_data!==truth || out_keep!==4'hf || out_last || out_done)
      $fatal(1,"NUMERIC_OR_TAG packed=%08x expected=%08x exp_word=%d",out_data,truth,receipts);
    if(tick!==g[receipts*4+3]+19+FINALIZE)
      $fatal(1,"COMMIT_CADENCE got=%d expected=%d",tick,g[receipts*4+3]+19+FINALIZE);
    receipts=receipts+1;
  end
 end
 task open(input logic [7:0] e,input bit ready);
  begin
   @(negedge clk); rst=1;kill=0;in_valid=0;start_valid=0;out_ready=0;
   @(posedge clk);#1;
   if(active||busy||out_valid||faulted||killed) $fatal(1,"RESET_PRIORITY");
   @(negedge clk);rst=0;start_epoch=e;start_valid=1;out_ready=ready;
   #1;if(!start_ready) $fatal(1,"OPEN_BLOCKED");
   @(posedge clk);#1;if(!active) $fatal(1,"OPEN_FAILED");
   @(negedge clk);start_valid=0;
  end
 endtask
 task send(input logic [7:0] e,input logic[5:0] w,input logic[1:0] l, output integer fire);
  begin
   @(negedge clk);
   while(in_ready!==1'b1) @(negedge clk);
   in_epoch=e;in_word=w;in_lane=l;in_valid=1;
   case(l)
   0: begin in_c=131072;in_corr=0;in_m=1073741824;in_shift=-11;end
   1: begin in_c=6000;in_corr=382;in_m=1464338136;in_shift=-9;end
   2: begin in_c=-33;in_corr=9;in_m=17;in_shift=-8;end
   3: begin in_c=206542;in_corr=0;in_m=2147483647;in_shift=-7;end
   endcase
   @(posedge clk);#1;fire=tick;
   if(!active||!busy||out_valid||faulted||killed||in_ready) $fatal(1,"SCALAR_ADMISSION");
   @(negedge clk);in_valid=0;
  end
 endtask
 task setup_last(input logic [7:0] e);
  integer x;
  begin
   open(e,0);
   for(x=0;x<4;x=x+1) send(e,0,x[1:0],base_fire);
   repeat(18) @(posedge clk);
   #1;
   if(tick!==base_fire+18 || !busy || out_valid || in_ready || start_ready || dut.remain!==0 || dut.acc!==49'd443545567418674)
     $fatal(1,"PENDING_BOUNDARY absolute=%d fire=%d busy=%b valid=%b remain=%d acc=%d",tick,base_fire,busy,out_valid,dut.remain,dut.acc);
  end
 endtask
 initial begin
  truth={oracle(206542,0,2147483647,-7),oracle(-33,9,17,-8),
           oracle(6000,382,1464338136,-9),oracle(131072,0,1073741824,-11)};
  open(8'd11,1);
  score=1;
  for(i=0;i<8;i=i+1) begin
    send(8'd11,(i>=4),i[1:0],f);g[i]=f;
    if(i>0 && (g[i]-g[i-1] !== 19+FINALIZE+(i%4==0)))
      $fatal(1,"SCALAR_CADENCE i=%d delay=%d exp=%d",i,g[i]-g[i-1],19+FINALIZE+(i%4==0));
  end
  repeat(22) @(posedge clk); #1;
  if(receipts!=2 || (g[4]-g[0])!==77+4*FINALIZE) $fatal(1,"WORD_CADENCE");
  score=0;
  $display("CADENCE mode=%0d intra=%0d cross=%0d word=%0d commits=%0d truth=%08x",FINALIZE,g[1]-g[0],g[4]-g[3],g[4]-g[0],receipts,truth);
  if(FINALIZE) begin
   setup_last(8'd21);
   @(negedge clk);kill=1;in_valid=1;start_valid=1;start_epoch=8'd22;in_epoch=99;out_ready=1;
   #1; if(in_ready||start_ready||out_valid||out_commit||out_done) $fatal(1,"KILL_PRE_EXPOSURE");
   @(posedge clk);#1;
   if(active||busy||out_valid||out_commit||out_done||!killed||faulted)
     $fatal(1,"KILL_MUST_CANCEL_PENDING");
   @(negedge clk);kill=0;in_valid=0;start_valid=0;out_ready=0;
   repeat(2) @(posedge clk);#1;
   if(out_valid||!start_ready) $fatal(1,"KILL_GHOST");
   setup_last(8'd23);
   @(negedge clk);rst=1;kill=1;in_valid=1;start_valid=1;out_ready=1;
   #1; if(in_ready||start_ready||out_valid||out_commit||out_done) $fatal(1,"RST_PRE_EXPOSURE");
   @(posedge clk);#1;
   if(active||busy||out_valid||faulted||killed||dut.remain!=0) $fatal(1,"RESET_MUST_CANCEL_PENDING");
   setup_last(8'd24);
   @(posedge clk);#1;
   if(tick!=base_fire+19||!out_valid||out_commit||out_done||busy||out_data!==truth||out_epoch!==8'd24) $fatal(1,"LATE_VISIBLE");
   held={out_epoch,out_word,out_data,out_keep,out_last};
   @(negedge clk);kill=1;out_ready=0;start_valid=1;start_epoch=8'd25;
   #1; if(!out_valid||out_commit||out_done||start_ready) $fatal(1,"KILL_WHILE_VISIBLE");
   @(posedge clk);#1;
   if(!out_valid||{out_epoch,out_word,out_data,out_keep,out_last}!==held||active||!killed) $fatal(1,"VISIBLE_IMMUTABLE");
   @(negedge clk);kill=0;out_ready=1;
   #1;if(!out_valid||out_commit||out_done||start_ready||{out_epoch,out_word,out_data,out_keep,out_last}!==held) $fatal(1,"PHYSICAL_DRAIN_ONLY");
   @(posedge clk);#1;
   if(out_valid||out_commit||out_done||!start_ready||!killed) $fatal(1,"REARM_AFTER_DRAIN");
   $display("FINAL_PRIORITY_PASS kill_pending reset_pending held_visible_kill drained_once");
  end
  $finish;
 end
 initial begin #200000; $fatal(1,"TIMEOUT"); end
endmodule
