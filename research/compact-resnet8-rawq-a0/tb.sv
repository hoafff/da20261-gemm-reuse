`timescale 1ns/1ps
module tb;
 logic clk=0; always #5 clk=~clk;
 logic rst_n=0,start=0;
 logic [31:0] ai=32'h1c00,bi=32'h2800,ci=32'h2000,pi=32'h3400,qi=32'h3800;
 logic [7:0] epoch_i=1;
 logic ext_priority_i=0,ext_fatal=0,native_done=0,reader_end=1;
 logic raw_v=0,raw_last=0; logic [31:0] raw_d=0;logic [3:0] raw_keep=15;
 wire raw_ready;
 logic [6:0] quota_add=0;
 logic ab_v=0,ab_b=0;logic[31:0] ab_addr=32'h1c00;logic[7:0] ab_seq=3;logic[1:0] ab_panel=1;
 wire ab_take,ab_ok;
 wire d_req,d_wr;wire[2:0] d_kind,d_panel;wire[31:0] d_addr,d_wdata;wire[7:0] d_epoch,d_seq;wire[3:0] d_mask;
 logic grant_stall=0,force_orphan=0,rsp_ambiguous=0,force_guard=0, inject_error=0;
 logic rsp_q=0,rsp_err=0;logic[31:0] rsp_data=0;
 wire rsp_v=rsp_q||force_orphan;
 logic [31:0] cpu_probe=32'h3800,fetch_probe=32'h3400;
 logic cpu_v=0,turn_dma=0;
 wire cpu_guard,fetch_guard;
 wire cpu_array=cpu_v&&!cpu_guard&&(!d_req||!turn_dma);
 wire d_ready=rst_n&&!grant_stall&&!cpu_array;
 wire d_array=d_req&&d_ready&&!force_guard;
 wire locked,live,halt,success,reject,fatal_edge,held_o,debt_o,quiet_next;
 wire c_ack,c_last_ack,q_ack,c_ok,q_ok,p_ok,orphan,match_ok,first_offer,logical_fork_excess,side_fire,q_local_fire,raw_slot;
 wire[7:0] fatal_code;wire[8:0] c_count,raw_count;wire[6:0] q_count,p_count;
 a0 dut(.*);

 logic [31:0] mem[0:4095];
 logic [31:0] ca[0:255],cw[0:255],qa[0:63],qw[0:63],pa[0:95],pw[0:95];
 localparam [31:0] GUARD=32'h31b00f5a;
 bit score=0,stability=0,m_debt=0; logic[90:0] held_payload;
 logic [2:0] m_kind;logic[2:0] m_panel;logic[7:0] m_epoch,m_seq;logic [31:0] m_addr;
 integer c_seen=0,q_seen=0,p_seen=0,ab_seen=0,c_ack_seen=0,q_ack_seen=0;
 integer same_edge_ack_read=0,guard_and_dma=0,d_array_count=0,cpu_array_count=0;
 integer held_cycles=0,err_edges=0,fatal_accepts=0,score_hits=0,common_cycles=0;
 integer ab_expected=3;
 wire [90:0] payload={d_kind,d_panel,d_epoch,d_seq,d_addr,d_wdata,d_wr,d_mask};
 wire known_rsp=rsp_v&&m_debt&&!rsp_ambiguous;
 wire logically_good=known_rsp&&!rsp_err&&live&&!fatal_edge;
 always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin
   rsp_q<=0;rsp_err<=0;rsp_data<=0;turn_dma<=0;
   m_debt=0;stability=0;held_payload=0;
  end else begin
   common_cycles=common_cycles+1;
   if(cpu_array&&d_array)$fatal(1,"TWO_PHYSICAL_P0");
   if(cpu_v&&cpu_guard&&d_array)guard_and_dma=guard_and_dma+1;
   if(cpu_array)begin cpu_array_count=cpu_array_count+1;turn_dma<=1;end
   if(d_array)begin d_array_count=d_array_count+1;turn_dma<=0;end
   if(stability&&(!d_req||payload!==held_payload))$fatal(1,"VISIBLE_NOT_STABLE");
   stability=d_req&&!d_ready;held_payload=payload;
   if(stability)held_cycles=held_cycles+1;
   if(held_o&&debt_o)$fatal(1,"TWO_LIABILITIES");
   if(debt_o!==m_debt)$fatal(1,"DEBT_MISMATCH phys=%b independent=%b",debt_o,m_debt);
   if(match_ok!==(known_rsp&&!rsp_err))$fatal(1,"PRE_EDGE_RSP_MISMATCH");
   if(c_ok!==(logically_good&&m_kind==3)||q_ok!==(logically_good&&m_kind==4)||
      p_ok!==(logically_good&&m_kind==2)||ab_ok!==(logically_good&&(m_kind==0||m_kind==1)))$fatal(1,"RETURN_OWNER");
   if(c_ack!==(c_ok&&m_seq==63)||c_last_ack!==(c_ack&&m_panel==3)||q_ack!==(q_ok&&m_seq==15))
     $fatal(1,"GHOST_OR_MISSING_ACK C=%b Q=%b kind=%d seq=%d",c_ack,q_ack,m_kind,m_seq);
   if(known_rsp&&rsp_err)begin
     err_edges=err_edges+1;
     if(d_req||first_offer||c_ack||q_ack)$fatal(1,"ERROR_REPLACEMENT");
   end
   if(orphan&&first_offer)$fatal(1,"ORPHAN_REPLACEMENT");
   if(c_ack&&d_req&&d_ready&&!d_wr)same_edge_ack_read=same_edge_ack_read+1;
   if(fatal_edge&&d_req&&d_ready)fatal_accepts=fatal_accepts+1;
   if((raw_v&&raw_ready)!==side_fire||(raw_v&&raw_ready)!==dut.c_fire)$fatal(1,"FORK_RUNTIME");
   if(c_ack)c_ack_seen=c_ack_seen+1;
   if(q_ack)q_ack_seen=q_ack_seen+1;
   if(score&&known_rsp&&!rsp_err)begin
    if(m_kind==2)begin
      if(rsp_data!==pw[p_seen]||m_addr!==pa[p_seen]||m_panel!==p_seen/24||m_seq!==p_seen%24)$fatal(1,"META_RET %d",p_seen);
      p_seen=p_seen+1;
    end
    if(m_kind==3)begin
      if(m_addr!==ca[c_seen]||m_panel!==c_seen/64||m_seq!==c_seen%64||!c_ok)$fatal(1,"C_RET %d",c_seen);
      c_seen=c_seen+1;
    end
    if(m_kind==4)begin
      if(m_addr!==qa[q_seen]||m_panel!==q_seen/16||m_seq!==q_seen%16||!q_ok)$fatal(1,"Q_RET %d",q_seen);
      q_seen=q_seen+1;
    end
    if(m_kind==0||m_kind==1)begin
      if(m_addr!==(m_kind==0?32'h1c00:32'h2804)||rsp_data!==GUARD||m_seq!==ab_expected)$fatal(1,"AB_RET %d kind=%d addr=%h",ab_seen,m_kind,m_addr);
      ab_seen=ab_seen+1;ab_expected=ab_expected+1;
    end
    score_hits=score_hits+1;
   end
   // Prior response identified with old owner before recording new physical accept.
   m_debt=(m_debt&&!known_rsp)||(d_req&&d_ready);
   rsp_q<=d_req&&d_ready;
   if(d_req&&d_ready)begin
     m_kind=d_kind;m_addr=d_addr;m_panel=d_panel;m_epoch=d_epoch;m_seq=d_seq;
     if(d_epoch!==epoch_i||d_addr[1:0]!=0||d_addr>=32'h4000||d_addr<32'h1000||
       (d_wr&&(d_kind!=3&&d_kind!=4))||(!d_wr&&(d_kind==3||d_kind==4))||
       d_mask!==(d_wr?4'hf:4'h0))$fatal(1,"REQUEST_TAG_PERMISSIONS");
     rsp_err<=inject_error||force_guard;
     rsp_data<=d_wr||force_guard?32'b0:mem[d_addr[13:2]];
     if(d_array&&d_wr)mem[d_addr[13:2]]<=d_wdata;
     if(score)begin
      if(d_kind==2&&(d_addr!==pa[p_seen]||d_panel!==p_seen/24||d_seq!==p_seen%24))$fatal(1,"META_REQ %d",p_seen);
      if(d_kind==3&&(d_addr!==ca[c_seen]||d_wdata!==cw[c_seen]||d_panel!==c_seen/64||d_seq!==c_seen%64))
         $fatal(1,"C_REQ %d %h %h expected %h %h",c_seen,d_addr,d_wdata,ca[c_seen],cw[c_seen]);
      if(d_kind==4&&(d_addr!==qa[q_seen]||d_wdata!==qw[q_seen]||d_panel!==q_seen/16||d_seq!==q_seen%16))
         $fatal(1,"Q_REQ %d %h %h expected %h %h",q_seen,d_addr,d_wdata,qa[q_seen],qw[q_seen]);
     end
   end else begin rsp_err<=0;rsp_data<=0;end
  end
 end
 task tick;begin @(posedge clk);#1;end endtask
 task low;begin @(negedge clk);end endtask
 task prereset;
  begin
   low();rst_n=0;start=0;ext_fatal=0;ext_priority_i=0;native_done=0;reader_end=1;
   raw_v=0;raw_keep=15;raw_last=0;quota_add=0;ab_v=0;ab_b=0;ab_addr=32'h1c00;ab_seq=3;ab_panel=1;inject_error=0;
   rsp_ambiguous=0;force_orphan=0;force_guard=0;grant_stall=0;cpu_v=0;score=0;
   ai=32'h1c00;bi=32'h2800;ci=32'h2000;pi=32'h3400;qi=32'h3800;
   repeat(2) tick();
   if(locked||d_req||rsp_v||debt_o||held_o||success)$fatal(1,"RESET_FLUSH");
  end
 endtask
 task open_job(input [7:0] e,input bit extfirst);
  begin
   low();rst_n=1;epoch_i=e;ext_priority_i=extfirst;start=1;
   tick();if(!locked||live)$fatal(1,"PENDING_LOCK");
   low();start=0;tick();if(!locked||!live||halt)$fatal(1,"ACTIVE_LOCK");
  end
 endtask
 task add_quota;
  begin
   low();quota_add=64;repeat(4) tick();low();quota_add=0;
  end
 endtask
 task send_raw(input integer n);
  begin
   low();raw_v=1;raw_d=cw[n];raw_keep=15;raw_last=(n==255);
   #1;while(!raw_ready)begin low();#1;end
   tick();
   low();raw_v=0;raw_last=0;
  end
 endtask
 task await_accept(input [2:0] k,input [7:0] s);
  begin
   #1;while(!(d_req&&d_ready&&d_kind==k&&d_seq==s))begin low();#1;end
   tick();
  end
 endtask
 task reject_desc(input integer which);
  begin
   prereset();low();rst_n=1;start=1;
   if(which==0)qi=pi;
   if(which==1)pi=32'h3402;
   if(which==2)qi=32'hfffffff8;
   #1;if(!reject||locked||d_req)$fatal(1,"DESCRIPTOR_CHECK %d",which);
   tick();if(locked||live||debt_o||d_req)$fatal(1,"REJECT_SIDE_EFFECT");
  end
 endtask
 integer i,j,k,prior_phys,prior_cack,prior_qack,prior_fatal,prior_err,prior_hold;
 logic[31:0] frozen_mem;
 initial begin
  $readmemh("c_addr.hex",ca);$readmemh("c_word.hex",cw);
  $readmemh("q_addr.hex",qa);$readmemh("q_word.hex",qw);
  $readmemh("p_addr.hex",pa);$readmemh("p_word.hex",pw);
  for(i=0;i<4096;i=i+1)mem[i]=GUARD;
  for(i=0;i<96;i=i+1)mem[pa[i][13:2]]=pw[i];
  prereset();open_job(8'd11,0);
  if(!cpu_guard||!fetch_guard)$fatal(1,"P_Q_NOT_LOCKED");
  score=1;
  cpu_v=1;
  add_quota();
  low();cpu_v=0;
  // Only the fixture supplies native results; two legal A/B reads intentionally
  // appear on return of final C in first two panels to test E1 replacement.
  fork
   begin
    for(integer j0=0;j0<256;j0=j0+1)send_raw(j0);
    native_done=1;tick();low();native_done=0;
   end
   begin
    for(integer j1=0;j1<2;j1=j1+1)begin
     low();while(!(d_req&&d_ready&&d_kind==3&&d_seq==63&&d_panel==j1))low();
     tick();low();ab_v=1;ab_b=(j1==1);ab_addr=ab_b?32'h2804:32'h1c00;ab_seq=8'(3+j1);ab_panel=2'(j1+1);
     #1; while(!ab_take)begin low();#1;end
     tick();low();ab_v=0;
    end
   end
  join
  #1; // allow stimulus deassertion to propagate before sampling combinational fatal
  while(!success)begin
   if(halt||fatal_edge||!locked)$fatal(1,"NOMINAL_ABORT_OR_EARLY_UNLOCK %d",fatal_code);
   tick();
  end
  if(c_seen!=256||q_seen!=64||p_seen!=96||ab_seen!=2||c_ack_seen!=4||q_ack_seen!=4||
     c_count!=256||p_count!=96||q_count!=64||same_edge_ack_read!=2||guard_and_dma<1||cpu_guard||fetch_guard)
      $fatal(1,"NOMINAL_TOTALS C=%d Q=%d P=%d AB=%d ca=%d qa=%d e1=%d guard=%d",c_seen,q_seen,p_seen,ab_seen,c_ack_seen,q_ack_seen,same_edge_ack_read,guard_and_dma);
  for(i=0;i<256;i=i+1)if(mem[ca[i][13:2]]!==cw[i])$fatal(1,"C_WORD_READBACK %d",i);
  for(i=0;i<64;i=i+1)if(mem[qa[i][13:2]]!==qw[i])$fatal(1,"Q_WORD_READBACK %d",i);
  for(i=0;i<96;i=i+1)if(mem[pa[i][13:2]]!==pw[i])$fatal(1,"P_CORRUPTED %d",i);
  for(i=0;i<4096;i=i+1)if((i<32'h2000/4||i>=32'h2400/4)&&(i<32'h3800/4||i>=32'h3900/4)&&
      (i<32'h3400/4||i>=32'h34c0/4)&&mem[i]!==GUARD)$fatal(1,"RAM_GUARD %d",i);
  $display("A0_NOMINAL C=%0d Q=%0d P=%0d AB=%0d C_ACK=%0d Q_ACK=%0d C_ACK_NEXT_READ=%0d LOGIC_GUARD_WITH_PHYSICAL_DMA=%0d PHYSICAL_DMA=%0d CHECKED_RET=%0d",
    c_seen,q_seen,p_seen,ab_seen,c_ack_seen,q_ack_seen,same_edge_ack_read,guard_and_dma,d_array_count,score_hits);
  score=0;

  // Registered halt preserves previously exposed, initially unaccepted P offer.
  prereset();open_job(8'd21,0);low();grant_stall=1;
  prior_phys=d_array_count;prior_hold=held_cycles;prior_fatal=fatal_accepts;
  tick();if(!held_o||debt_o||!d_req)$fatal(1,"P_NOT_HELD");
  low();ext_fatal=1;tick();if(!halt||!held_o||debt_o||!d_req||fatal_code!=2)$fatal(1,"HELD_FATAL");
  low();ext_fatal=0;grant_stall=0;tick();if(!debt_o||held_o||d_array_count!=prior_phys+1)$fatal(1,"HELD_DRAIN_ACCEPT");
  tick();if(debt_o||d_req||!locked||success||p_count||held_cycles-prior_hold!=2||fatal_accepts!=prior_fatal)$fatal(1,"HELD_DRAIN_DONE");
  $display("A0_HELD_FATAL locked=1 one_drain=1 logical_p=0");

  // ERR on the old C panel end with next A read ready; optional EXT policy label.
  prereset();open_job(8'd31,1);add_quota();
  for(i=0;i<63;i=i+1)send_raw(i);
  send_raw(63);inject_error=1;await_accept(3,63);
  low();inject_error=0; ext_fatal=1;ab_v=1;prior_cack=c_ack_seen;prior_err=err_edges;prior_phys=d_array_count;
  #1;if(!dut.address_ok||dut.candidate.kind!=0||d_req||!fatal_edge||c_ack||ab_take)$fatal(1,"ERR_OLD_C_REPLACE");
  tick();
  if(!halt||!locked||debt_o||!raw_slot||c_count!=63||c_ack_seen!=prior_cack||err_edges!=prior_err+1||
     d_array_count!=prior_phys||fatal_code!=2||mem[ca[63][13:2]]!==cw[63])$fatal(1,"ERR_OLD_C_STATE");
  $display("A0_MATCH_ERR C_ACK=0 replacement=0 raw_tombstone=1 labeled_EXT=1 physical_C_retained=1");

  // Unrelated EXT with old OK C terminal return AND newly offered legal A read.
  prereset();open_job(8'd32,0);add_quota();
  for(i=0;i<64;i=i+1)send_raw(i);
  await_accept(3,63);low();ext_fatal=1;ab_v=1;prior_cack=c_ack_seen;prior_fatal=fatal_accepts;
  #1;if(!fatal_edge||!ab_take||!d_req||!d_ready||c_ack||!match_ok)$fatal(1,"UNRELATED_E1_OFFER");
  tick();if(!halt||!debt_o||raw_slot||c_count!=63||c_ack_seen!=prior_cack||fatal_accepts!=prior_fatal+1)$fatal(1,"UNRELATED_E1_STATE");
  low();ext_fatal=0;ab_v=0;tick();
  if(debt_o||d_req||success||!locked||!halt)$fatal(1,"UNRELATED_E1_DRAIN");
  $display("A0_UNRELATED_EDGE old_C_OK=1 new_read_physical=1 C_ACK=0 drained=1");

  // Common warm reset clears callback valid, not SRAM; test no-debt stale/orphan
  // only. No assertion against stale response on a simultaneous new debt.
  prereset();open_job(8'd40,0);add_quota();send_raw(0);await_accept(3,0);
  frozen_mem=mem[ca[0][13:2]];if(!debt_o||frozen_mem!==cw[0])$fatal(1,"RESET_ARM");
  prereset();if(mem[ca[0][13:2]]!==frozen_mem)$fatal(1,"RESET_MEMORY_CLEARED");
  open_job(8'd41,0);low();force_orphan=1;
  #1;if(!orphan||!fatal_edge||d_req||match_ok)$fatal(1,"STALE_NO_DEBT");
  tick();if(!halt||success||fatal_code!=4||debt_o||p_count)$fatal(1,"ORPHAN_STATE");
  $display("A0_WARM_FLUSH mem_retained=1 stale_no_debt_orphan=1");
  prereset();open_job(8'd42,0);await_accept(2,0);
  low();rsp_ambiguous=1;
  #1;if(!orphan||!fatal_edge||d_req||match_ok)$fatal(1,"AMBIG_RSP");
  tick();if(!halt||!debt_o||p_count!=0||fatal_code!=4)$fatal(1,"AMBIG_GHOST_RETIRE");
  $display("A0_AMBIGUOUS unresolved_debt=1 logical_retire=0 reset_required=1");

  for(k=0;k<3;k=k+1)reject_desc(k);
  // Standalone AGU rejects an unaligned A request after the first cache is ready.
  prereset();open_job(8'd51,0);while(p_count!=24)tick();
  low();ab_addr=32'h1c02;ab_v=1;
  #1;if(!fatal_edge||d_req||ab_take||!dut.agu_bad)$fatal(1,"UNALIGNED_AB_OFFER");
  tick();if(fatal_code!=4||!halt||debt_o)$fatal(1,"UNALIGNED_AB_STATE");
  ab_addr=32'h1c00;
  // Ungated excess is visible before command fire, even when side has no credit.
  prereset();low();rst_n=1;start=1;epoch_i=52;tick();low();start=0;raw_v=1;raw_d=cw[0];
  #1;if(!logical_fork_excess||raw_ready||side_fire||d_req||!fatal_edge)$fatal(1,"UNGATED_EXCESS");
  tick();if(!halt||raw_count!=0||fatal_code!=3)$fatal(1,"UNGATED_EXCESS_STATE");
  // Valid bus read carrying malformed multiplier must invalidate cache before use.
  prereset();mem[pa[8][13:2]]=0;open_job(8'd53,0);
  while(!halt)tick();
  if(success||fatal_code!=3||p_count!=8||raw_count!=0||!locked)$fatal(1,"MALFORMED_P");
  mem[pa[8][13:2]]=pw[8];
  $display("A0_ADMISSION alias+alignment+wrap rejected=3 dynamic_AGU=1 ungated_excess=1 malformed_P=1");
  // Same policy with unambiguous downstream guard ERR: bus accepts the
  // protected request, the array does not. Default MEM label wins EXT.
  prereset();open_job(8'd54,0);
  low();force_guard=1;prior_phys=d_array_count;prior_err=err_edges;
  #1;if(!d_req||!d_ready||d_array||d_kind!=2)$fatal(1,"DMA_GUARD_HANDSHAKE");
  tick();if(!debt_o||p_count!=0||d_array_count!=prior_phys)$fatal(1,"DMA_GUARD_PHYSICAL");
  low();force_guard=0;ext_fatal=1;ab_v=1;
  #1;if(!fatal_edge||d_req||match_ok||ab_take)$fatal(1,"DMA_GUARD_E1");
  tick();if(!halt||!locked||fatal_code!=1||p_count!=0||d_array_count!=prior_phys||err_edges!=prior_err+1)
    $fatal(1,"DMA_GUARD_MEM_PRIORITY");
  $display("A0_DMA_GUARD bus_accept=1 array_access=0 no_E1_replace=1 default_MEM_wins_EXT=1");
  $display("A0_DIRECTED_PASS bounded_module_only");
  $finish;
 end
 initial begin #3000000;$fatal(1,"TEST_TIMEOUT");end
endmodule
