 // Symbolic sampled byte replaces data only, never admission/epoch/control.
 // Scoreboard counts produced scalars and committed words independently of
 // lane_q, word_q, full, busy, remain and all DUT handshake outputs.
 (* anyseq *) reg [7:0] f_abstract_byte;
 reg s_lease,s_seen,s_full,s_bad,s_ev,s_cancel;
 reg [7:0] s_owner,s_vis_owner;
 reg [5:0] s_vis_word;
 reg [6:0] s_retired;
 reg [2:0] s_fill;
 reg [4:0] s_wait;
 reg [23:0] s_pack;
 reg [31:0] s_record;
 wire s_can_start = !rst&&!kill&&!s_lease&&!s_full&&s_wait==0;
 wire s_can_load = !rst&&!kill&&s_lease&&!s_full&&s_wait==0;
 wire s_vld = !rst&&s_full;
 wire s_pop = s_vld&&out_ready;
 wire s_commit = s_pop && s_lease && !kill;
 wire s_terminal = s_commit && s_vis_word==63;
 wire s_start = start_valid && s_can_start;
 wire s_load = in_valid && s_can_load;
 // Numeric validator proved separately by f_input_ok; here check owner/order
 // independently against external input labels and ghost counters.
 wire s_legal = tuple_ok && in_epoch==s_owner &&
   in_word==s_retired[5:0] && in_lane==s_fill[1:0];
 wire s_made = !rst&&!kill &&
   (SERIAL ? s_wait==5'd1 : s_load&&s_legal);
 wire [23:0] s_byte = {16'd0,f_abstract_byte} << {s_fill[1:0],3'b000};
 wire [23:0] s_mask = 24'hff << {s_fill[1:0],3'b000};
 always @(posedge clk) begin
  if(rst)begin
    s_lease<=0; s_seen<=0; s_full<=0; s_bad<=0; s_ev<=0; s_cancel<=0;
    s_owner<=0; s_vis_owner<=0; s_vis_word<=0; s_retired<=0;
    s_fill<=0; s_wait<=0; s_pack<=0; s_record<=0;
  end else begin
    s_ev<=0;
    if(s_pop)s_full<=0;
    if(kill)begin
      s_cancel<=s_cancel|s_lease; s_lease<=0; s_fill<=0; s_wait<=0; s_pack<=0;
    end else if(s_start)begin
      if(s_seen&&start_epoch==s_owner)begin s_bad<=1; s_ev<=1; end
      else begin
        s_seen<=1; s_owner<=start_epoch; s_lease<=1; s_retired<=0;
        s_bad<=0; s_cancel<=0; s_fill<=0; s_pack<=0;
      end
    end else if(s_commit)begin
      s_retired<=s_retired+1'b1; s_fill<=0; s_pack<=0;
      if(s_terminal)s_lease<=0;
    end else if(s_load)begin
      if(!s_legal)begin s_lease<=0; s_bad<=1; s_ev<=1; s_fill<=0; s_pack<=0; end
      else if(SERIAL)s_wait<=18;
    end else if(s_wait!=0) s_wait<=s_wait-1'b1;
    if(s_made)begin
      s_fill<=s_fill+1'b1;
      if(s_fill<3)s_pack<=(s_pack&~s_mask)|s_byte;
      else begin
        s_record<={f_abstract_byte,s_pack};
        s_vis_owner<=s_owner; s_vis_word<=s_retired[5:0]; s_full<=1;
      end
    end
  end
 end
 (* keep *) wire f_order_inv = (s_lease==active && s_seen==seen_epoch && s_owner==epoch_q &&
  s_full==full && s_pack==partial && s_bad==faulted && s_ev==fault_event && s_cancel==killed &&
  (s_wait!=0)==busy && (!busy || s_wait==remain) &&
  (SERIAL ? s_wait<=18 : s_wait==0) &&
  s_fill<=4 && (!s_lease ? s_fill==0&&s_wait==0 :
    (word_q==s_retired[5:0]&&s_retired<64 &&
    lane_q==(s_full ? 2'd3 : s_fill[1:0]) && s_full==(s_fill==4))) &&
  (!busy || (s_lease&&!s_full)) &&
  (!s_full || (out_data==s_record && out_epoch==s_vis_owner && out_word==s_vis_word &&
    (!s_lease || (s_vis_owner==s_owner&&s_vis_word==s_retired[5:0])))));
 (* keep *) wire f_order_local = in_ready==s_can_load && start_ready==s_can_start &&
   out_valid==s_vld && out_commit==s_commit && out_done==s_terminal &&
   out_last==(s_vld&&s_vis_word==63) && out_keep==(s_vld?4'hf:4'h0);
