module formal_ctrl #(parameter SERIAL=1)(
 input clk,rst,kill,start_valid,in_valid,out_ready,
 input [7:0] start_epoch,in_epoch,
 input [5:0] in_word,
 input [1:0] in_lane,
 input bad_m,bad_v,bad_shift,
 output ok,cover_word,cover_heldkill,cover_inflightkill,cover_fault
);
 wire signed [31:0] in_c=bad_v?32'sd206543:32'sd6382;
 wire signed [31:0] in_corr=0,in_m=bad_m?32'sd0:32'sd1464338136,in_shift=bad_shift?-32'sd6:-32'sd9;
 wire start_ready,in_ready,out_valid,out_last,out_commit,out_done,active,busy,fault_event,faulted,killed;
 wire [7:0] out_epoch;
 wire [5:0] out_word;
 wire [31:0] out_data;
 wire [3:0] out_keep;
 rawq_u #(.SERIAL(SERIAL)) dut(.*);
 reg seen=0, prev_rst=0,prev_kill=0,prev_held=0,prev_done=0;
 reg prev_fail=0;
 reg [50:0] prev_record=0;
 reg [4:0] busy_age=0;
 always @(posedge clk) begin
   seen<=1;
   prev_rst<=rst;prev_kill<=kill;prev_held<=out_valid&&!out_ready;prev_done<=out_done;
   prev_fail<=in_valid&&in_ready&&(bad_m||bad_v||bad_shift);
   prev_record<={out_epoch,out_word,out_data,out_keep,out_last};
   if(rst||kill||!busy)busy_age<=0;else busy_age<=busy_age+1'b1;
 end
 wire reset_ok=!(seen&&prev_rst) || (!active&&!busy&&!out_valid&&!faulted&&!killed);
 wire hold_ok=!(seen&&prev_held&&!rst&&!prev_rst) || (out_valid && {out_epoch,out_word,out_data,out_keep,out_last}==prev_record);
 wire stop_ok=!(seen&&prev_kill&&!prev_rst) || (!active&&!busy&&!out_commit&&!out_done);
 wire done_ok=!(seen&&prev_done) || !active;
 wire bad_ok=!(seen&&prev_fail&&!prev_rst) || (!active&&!busy&&faulted&&fault_event&&!out_valid);
 wire width_ok=!out_valid || out_keep==4'hf;
 wire no_overlap=!(out_valid&&(start_ready||in_ready||busy)) && !(busy&&in_ready);
 wire edge_ok=(!rst||!(start_ready||in_ready||out_valid||out_commit||out_done))
    &&(!kill||!(start_ready||in_ready||out_commit||out_done))
    &&(!out_commit||(out_valid&&out_ready&&active&&!rst&&!kill))
    &&(!out_done||(out_commit&&out_last&&out_word==63));
 assign ok=!seen || (reset_ok&&hold_ok&&stop_ok&&done_ok&&bad_ok&&width_ok&&no_overlap&&edge_ok&&(!busy||busy_age<18));
 assign cover_word=out_commit;
 assign cover_heldkill=seen&&prev_kill&&out_valid&&!out_commit;
 assign cover_inflightkill=kill&&busy;
 assign cover_fault=fault_event;
endmodule
