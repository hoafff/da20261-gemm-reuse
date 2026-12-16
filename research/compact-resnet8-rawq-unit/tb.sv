`timescale 1ns/1ps
module tb #(parameter SERIAL=1);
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
 logic [135:0] vectors[0:2047];
 integer accepted=0,commits=0,dones=0,faults=0;
 rawq_u #(.SERIAL(SERIAL)) dut(.*);
 always @(posedge clk) begin
   if ((^{start_ready,in_ready,out_valid,out_commit,out_done,active,busy,fault_event,faulted,killed})===1'bx && $time>15) $fatal(1,"unknown control");
   if(rst && (start_ready||in_ready||out_valid||out_commit||out_done)) $fatal(1,"reset handshake");
   if(kill && (start_ready||in_ready||out_commit||out_done)) $fatal(1,"kill logical handshake");
   if(out_commit && !(out_ready&&out_valid&&active)) $fatal(1,"commit without live fire");
   if(out_done && !(out_commit&&out_last&&out_word==63)) $fatal(1,"early DONE");
   if(out_valid && out_keep!==4'hf) $fatal(1,"keep");
   if(in_valid&&in_ready)accepted++;
   if(out_commit)commits++;
   if(out_done)dones++;
   if(fault_event)faults++;
 end

 task automatic pulse_reset;
  begin
   @(negedge clk);rst=1;kill=1;start_valid=1;in_valid=1;out_ready=1;
   @(posedge clk);#1;
   if(active||busy||out_valid||faulted||killed) $fatal(1,"reset did not win");
   @(negedge clk);rst=0;kill=0;start_valid=0;in_valid=0;out_ready=0;
  end
 endtask
 task automatic begin_ep(input integer ep,input bit repeat_fault);
  begin
   @(negedge clk);start_epoch=ep;start_valid=1;
   if(start_ready!==1) $fatal(1,"unexpected START blocked");
   @(posedge clk);#1;
   if(repeat_fault) begin
    if(!fault_event || !faulted || active) $fatal(1,"repeat epoch accepted");
   end else if(active!==1 || fault_event || faulted || killed)
     $fatal(1,"new epoch not active / old status");
   @(negedge clk);start_valid=0;
  end
 endtask
 task automatic token(input integer ep,w,l,input logic signed [31:0] x,y,m,sh,input bit bad);
  begin
   @(negedge clk);
   while(in_ready!==1) @(negedge clk);
   in_epoch=ep;in_word=w;in_lane=l;
   in_c=x;in_corr=y;in_m=m;in_shift=sh;in_valid=1;
   @(posedge clk);#1;
   if(bad) begin
    if(!fault_event || !faulted || active || out_valid || busy) $fatal(1,"bad token produced result or no fault");
   end else if(fault_event || faulted || active!==1 || busy!==(SERIAL!=0))
      $fatal(1,"good token rejected or busy latency");
   @(negedge clk);in_valid=0;
  end
 endtask
 task automatic vtoken(input integer ep,w,l,j);
  logic [135:0] a;
  begin
   a=vectors[j];
   token(ep,w,l,a[135:104],a[103:72],a[71:40],a[39:8],0);
  end
 endtask
 function automatic [31:0] expected(input integer off);
  expected={vectors[off+3][7:0],vectors[off+2][7:0],vectors[off+1][7:0],vectors[off][7:0]};
 endfunction
 task automatic check_word(input integer ep,w,input [31:0] q);
  if(out_valid!==1 || out_keep!==4'hf || out_epoch!==ep[7:0] || out_word!==w[5:0]
   || out_data!==q || out_last!==(w==63))
   $fatal(1,"Q_MISMATCH ep=%0d word=%0d got=%08x expected=%08x",ep,w,out_data,q);
 endtask
 task automatic complete_word(input integer ep,w,offset,hold_cycles,input bit abandon);
  logic [31:0] qq;
  begin
   qq=expected(offset);
   @(negedge clk);
   while(out_valid!==1) @(negedge clk);
   check_word(ep,w,qq);
   repeat(hold_cycles) begin
    @(posedge clk);
    check_word(ep,w,qq);
    if(in_ready||start_ready||out_commit||out_done) $fatal(1,"held Q granted another transfer");
    @(negedge clk);
   end
   if(abandon) begin
    kill=1;
    @(posedge clk);#1;
    if(active || !killed || busy) $fatal(1,"kill did not latch");
    check_word(ep,w,qq);
    @(negedge clk);kill=0;
    // Block both directions even after kill is deasserted while the old
    // physical output is stalled. Re-verify the held payload twice.
    repeat(2) begin
     @(posedge clk);check_word(ep,w,qq);
     if(start_ready||in_ready||out_commit||out_done) $fatal(1,"rearm before old word drains");
     @(negedge clk);
    end
   end
   out_ready=1;
   @(posedge clk);
   check_word(ep,w,qq);
   if(out_commit!==!abandon || out_done!==(!abandon && w==63)) $fatal(1,"wrong commit/DONE");
   #1;if(out_valid) $fatal(1,"word did not drain");
   @(negedge clk);out_ready=0;
  end
 endtask
 integer ep,w,j,before_done,before_commit;
 localparam int COUNT=2048;
 initial begin
  $readmemh("vectors.hex",vectors);
  pulse_reset();
  for(ep=1;ep<=8;ep++) begin
   begin_ep(ep,0);
   for(w=0;w<64;w++)begin
    for(j=0;j<4;j++)vtoken(ep,w,j,256*(ep-1)+4*w+j);
    complete_word(ep,w,256*(ep-1)+4*w, (ep*3+w*5+w/3)%5,0);
   end
   if(active) $fatal(1,"terminal good commit did not stop");
  end
  if(commits!=512 || dones!=8 || accepted!=COUNT) $fatal(1,"whole vector campaign counts");
  begin_ep(8,1);
  begin_ep(9,0);token(8,0,0,0,0,1,-7,1); // stale epoch
  begin_ep(10,0);token(10,0,1,0,0,1,-7,1); // missing lane 0
  begin_ep(11,0);token(11,1,0,0,0,1,-7,1); // missing word 0
  begin_ep(12,0);vtoken(12,0,0,0);token(12,0,0,0,0,1,-7,1); // duplicate lane
  begin_ep(13,0);token(13,0,0,206543,0,1,-7,1);
  begin_ep(14,0);token(14,0,0,32'sh7fffffff,32'sh7fffffff,1,-7,1); // signed33 positive exceeds max
  begin_ep(15,0);token(15,0,0,0,0,0,-7,1);
  begin_ep(16,0);token(16,0,0,0,0,-1,-7,1);
  begin_ep(17,0);token(17,0,0,0,0,1,32'sh80000000,1);
  begin_ep(18,0);token(18,0,0,0,0,1,-6,1);
  begin_ep(19,0);token(19,0,0,0,0,1,-12,1);
  begin_ep(20,0);
  vtoken(20,0,0,0); // kill while serial in-flight, or after direct partial
  @(negedge clk);kill=1;in_valid=1;start_valid=1;
  @(posedge clk);#1;if(active||busy||out_valid||!killed) $fatal(1,"partial/inflight kill");
  @(negedge clk);kill=0;in_valid=0;start_valid=0;
  repeat(20)@(posedge clk);
  if(active||out_valid||out_done) $fatal(1,"killed calculation resurrected");
  begin_ep(21,0);
  for(j=0;j<4;j++)vtoken(21,0,j,4+j);
  before_commit=commits;
  complete_word(21,0,4,4,1);
  if(commits!=before_commit || !killed) $fatal(1,"stalled-kill published");
  begin_ep(22,0);
  for(w=0;w<63;w++)begin
   for(j=0;j<4;j++)vtoken(22,w,j,4*w+j);
   complete_word(22,w,4*w,0,0);
  end
  for(j=0;j<4;j++)vtoken(22,63,j,252+j);
  @(negedge clk);while(!out_valid)@(negedge clk);check_word(22,63,expected(252));
  before_done=dones;
  kill=1;out_ready=1;
  @(posedge clk);if(out_commit||out_done) $fatal(1,"ready-terminal kill committed"); #1;
  if(out_valid||active||!killed||dones!=before_done) $fatal(1,"ready-terminal kill");
  @(negedge clk);out_ready=0;kill=0;
  begin_ep(23,0);
  vtoken(23,0,0,1);pulse_reset(); // reset while serial in-flight or direct partial
  begin_ep(23,0); // synchronous reset clears recent tag
  for(j=0;j<4;j++)vtoken(23,0,j,8+j);
  @(negedge clk);while(!out_valid)@(negedge clk);check_word(23,0,expected(8));
  before_commit=commits;
  pulse_reset(); // reset when word visible/stalled; combined kill+ready+start
  if(commits!=before_commit) $fatal(1,"reset published stale word");
  begin_ep(24,0);
  for(w=0;w<63;w++)begin
   for(j=0;j<4;j++)vtoken(24,w,j,4*w+j);
   complete_word(24,w,4*w,0,0);
  end
  for(j=0;j<4;j++)vtoken(24,63,j,252+j);
  @(negedge clk);while(!out_valid)@(negedge clk);check_word(24,63,expected(252));
  before_done=dones;before_commit=commits;
  pulse_reset();
  if(dones!=before_done || commits!=before_commit) $fatal(1,"terminal reset leaked");
  if(faults!=12 || dones!=8 || commits!=638) $fatal(1,"corner case totals %d/%d/%d",faults,dones,commits);
  $display("PASS SERIAL=%0d accepted=%0d commits=%0d complete_epochs=%0d faults=%0d",SERIAL,accepted,commits,dones,faults);
  $finish;
 end
 initial begin #2000000; $fatal(1,"TIMEOUT");end
endmodule
