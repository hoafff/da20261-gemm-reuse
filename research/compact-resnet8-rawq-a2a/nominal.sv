`timescale 1ns/1ps
module nominal(input wire clk, output reg done=0);
 localparam [2:0] A=0,B=1,C=2,P=3,Q=4;
 localparam [31:0] GUARD=32'h31b00f5a;
 logic sys_rst_n=1,start=0;
 wire rst_n;
 logic [31:0] ai=32'h1c00,bi=32'h2800,ci=32'h2000,pi=32'h3400,qi=32'h3800;
 logic [7:0] epoch_i=11;
 logic ext_fatal=0,legacy_meta_fault=0,watchdog_fault=0,native_done=0,reader_end=1;
 logic raw_v=0,raw_last=0; logic [31:0] raw_d=0;logic [3:0] raw_keep=15;
 wire raw_ready;
 logic [6:0] quota_add=0;
 logic ab_v=0,ab_b=0;logic[31:0] ab_addr=32'h1c00;logic[7:0] ab_seq=3;logic[1:0] ab_panel=1;
 wire ab_take,ab_ok;
 wire d_req,d_wr;wire[2:0] d_kind,d_panel;wire[31:0] d_addr,d_wdata;wire[7:0] d_epoch,d_seq;wire[3:0] d_mask;
 wire d_ready,rsp_v,rsp_err,rsp_ambiguous; wire[31:0] rsp_data;
 wire [31:0] snap_a,snap_b,snap_c,snap_p,snap_q,fatal_addr;
 wire [2:0] fatal_kind; wire [1:0] fatal_meta;
 wire locked,live,halt,success,reject,fatal_edge,held_o,debt_o,quiet_next;
 wire c_ack,c_last_ack,q_ack,c_ok,q_ok,p_ok,orphan,match_ok,first_offer,logical_fork_excess,side_fire,q_local_fire,raw_slot;
 wire[7:0] fatal_code;wire[8:0] c_count,raw_count;wire[6:0] q_count,p_count;
 a2_transport dut(.*);
 logic cv=0,cw=0,fv=0; logic [31:0] ca=0,cd=0,fa=0; logic [3:0] cm=0;
 wire cr,crv,ce,fr,frv,fe,cp,dp,p0,p1;
 wire [31:0] cdata,fdata;
 p0_test_shell ps(.clk,.sys_rst_n,.rst_out(rst_n),.rq_mode(1'b1),.lock(locked),
  .a(snap_a),.b(snap_b),.c(snap_c),.p(snap_p),.q(snap_q),.cv,.cw,.ca,.cd,.cm,.cr,.crv,.ce,.cdata,
  .fv,.fa,.fr,.frv,.fe,.fdata,.dv(d_req),.dw(d_wr),.dk(d_kind),.da(d_addr),.dd(d_wdata),.dm(d_mask),
  .dr(d_ready),.drv(rsp_v),.de(rsp_err),.amb(rsp_ambiguous),.ddata(rsp_data),.c_phy(cp),.d_phy(dp),.p0_phy(p0),.p1_phy(p1));
 logic [31:0] c_add[0:255],c_word[0:255],q_add[0:63],q_word[0:63],p_add[0:95],p_word[0:95];
 logic [31:0] expected[0:4095];
 bit score=0,m_debt=0,held_prev=0;
 logic[91:0] held_bits;
 logic[2:0] prior_kind,prior_panel;
 logic[7:0] prior_seq;
 logic[31:0] prior_addr;
 int seen_c=0,seen_q=0,seen_p=0,seen_ab=0,ack_c=0,ack_q=0,logical_dm=0,physical_dm=0;
 int checked_res=0,e1_from_c=0,mixed_guard=0; int prev_commit_edge=0, rise_id=0;
 wire [91:0] payload={d_kind,d_panel,d_epoch,d_seq,d_addr,d_wdata,d_wr,d_mask,1'b0};
 always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin m_debt=0;held_prev=0;held_bits=0; end
  else begin
   rise_id=rise_id+1;
   if(cp&&dp || p0!==(cp||dp)) $fatal(1,"NOM_P0_CARDINALITY");
   if(held_o&&debt_o || debt_o!==m_debt) $fatal(1,"NOM_DEBT");
   if(held_prev&&(!d_req||payload!==held_bits)) $fatal(1,"NOM_HOLD");
   held_prev=d_req&&!d_ready;held_bits=payload;
   if(score)begin
    if(rsp_v!==m_debt||rsp_err||rsp_ambiguous||orphan||fatal_edge||halt) $fatal(1,"NOM_RESPONSE_OR_FATAL %h",fatal_code);
    if(match_ok!==m_debt||c_ok!==(m_debt&&prior_kind==C)||q_ok!==(m_debt&&prior_kind==Q)||
       p_ok!==(m_debt&&prior_kind==P)||ab_ok!==(m_debt&&(prior_kind==A||prior_kind==B)))
      $fatal(1,"NOM_TYPED_OWNER");
    if(c_ack!==(c_ok&&prior_seq==63)||q_ack!==(q_ok&&prior_seq==15)||
       c_last_ack!==(c_ack&&prior_panel==3)||c_ack&&q_ack) $fatal(1,"NOM_DUAL_ACK");
    if((raw_v&&raw_ready)!==side_fire||(raw_v&&raw_ready)!==dut.c_fire) $fatal(1,"NOM_ATOMIC_FORK");
    if(success || !locked) $fatal(1,"NOM_EARLY_UNLOCK");
    if(dut.complete_cond && (held_o||debt_o||d_req||c_count!=256||q_count!=64||p_count!=96||
                              !dut.done_seen||rise_id<=prev_commit_edge))
      $fatal(1,"NOM_COMPLETE_BARRIER");
    if(c_ack) ack_c++;
    if(q_ack) ack_q++;
    if((prior_kind==C||prior_kind==Q)&&m_debt)prev_commit_edge=rise_id;
    if(c_ack&&d_req&&d_ready&&!d_wr) e1_from_c++;
    if(cv&&cr&&!cp&&dp)mixed_guard++;
    if(m_debt)begin
     checked_res++;
     case(prior_kind)
      C:begin
       if(prior_addr!==c_add[seen_c]||prior_panel!==seen_c/64||prior_seq!==seen_c%64) $fatal(1,"NOM_C_RET %0d",seen_c);
       seen_c++;
      end
      Q:begin
       if(prior_addr!==q_add[seen_q]||prior_panel!==seen_q/16||prior_seq!==seen_q%16) $fatal(1,"NOM_Q_RET %0d",seen_q);
       seen_q++;
      end
      P:begin
       if(prior_addr!==p_add[seen_p]||rsp_data!==p_word[seen_p]||prior_panel!==seen_p/24||prior_seq!==seen_p%24) $fatal(1,"NOM_P_RET %0d",seen_p);
       seen_p++;
      end
      A,B:begin
       if(prior_addr!==(prior_kind==A?32'h1c00:32'h2804)||prior_seq!==8'(3+seen_ab)||rsp_data!==GUARD)
         $fatal(1,"NOM_AB_RET %0d",seen_ab);
       seen_ab++;
      end
      default:$fatal(1,"NOM_BAD_OWNER");
     endcase
    end
    if(d_req&&d_ready)begin
     logical_dm++;
     if(!dp || ps.fab.word_index!==d_addr[13:2] || ps.fab.wr!==d_wr ||
        ps.fab.mask!==d_mask || ps.fab.wd!==d_wdata || d_epoch!==epoch_i ||
        d_mask!==(d_wr?4'hf:4'h0) || d_wr!==(d_kind==C||d_kind==Q))
        $fatal(1,"NOM_PHYSICAL_OWNER");
     physical_dm++;
     if(d_kind==C&&(d_addr!==c_add[seen_c]||d_wdata!==c_word[seen_c]||d_panel!==seen_c/64||d_seq!==seen_c%64))
       $fatal(1,"NOM_C_REQ %0d data=%h %h",seen_c,d_wdata,c_word[seen_c]);
     if(d_kind==Q&&(d_addr!==q_add[seen_q]||d_wdata!==q_word[seen_q]||d_panel!==seen_q/16||d_seq!==seen_q%16))
       $fatal(1,"NOM_Q_REQ %0d data=%h %h",seen_q,d_wdata,q_word[seen_q]);
     if(d_kind==P&&(d_addr!==p_add[seen_p]||d_panel!==seen_p/24||d_seq!==seen_p%24)) $fatal(1,"NOM_P_REQ");
     $display("N_REQ %0d %0d %0d %0d %08h %08h %x",rise_id,d_kind,d_panel,d_seq,d_addr,d_wdata,d_mask);
    end
    if(m_debt)$display("N_RET %0d %0d %0d %0d %08h %08h %b%b",rise_id,prior_kind,prior_panel,prior_seq,prior_addr,rsp_data,c_ack,q_ack);
   end
   m_debt=d_req&&d_ready;
   if(m_debt)begin prior_kind=d_kind;prior_panel=d_panel;prior_seq=d_seq;prior_addr=d_addr;end
  end
 end

 task low; @(negedge clk); #1; endtask
 task tick; @(posedge clk); #1; endtask
 reg [31:0] sampled_cpu;
 task cpu_x(input bit write_en,input [31:0] addr,data,input [31:0] expected_data);
  low(); cv=1;cw=write_en;ca=addr;cd=data;cm=write_en?4'hf:4'h0;
  @(posedge clk); if(!cr||!cp||dp) $fatal(1,"NOM_CPU_REQ %h",addr);
  low();cv=0;cw=0;cm=0;
  @(posedge clk); if(!crv||ce||cdata!==expected_data) $fatal(1,"NOM_CPU_RET %h got=%h expected=%h",addr,cdata,expected_data);
  sampled_cpu=cdata;
  #1;
 endtask
 task send_raw(input integer n0);
  low();raw_v=1;raw_d=c_word[n0];raw_keep=15;raw_last=(n0==255);
  #1;while(!raw_ready) begin low();#1;end
  tick();low();raw_v=0;raw_last=0;
 endtask

 initial begin
  $readmemh("src/c_addr.hex",c_add);$readmemh("src/c_word.hex",c_word);
  $readmemh("src/q_addr.hex",q_add);$readmemh("src/q_word.hex",q_word);
  $readmemh("src/p_addr.hex",p_add);$readmemh("src/p_word.hex",p_word);
  for(integer i=0;i<4096;i++)expected[i]=GUARD;
  for(integer i=0;i<96;i++)expected[p_add[i][13:2]]=p_word[i];
  #1;sys_rst_n=0;repeat(4)tick();
  low();sys_rst_n=1;repeat(2)tick();
  for(integer i=0;i<4096;i++)cpu_x(1,32'(4*i),expected[i],0);
  for(integer bad=0;bad<3;bad++)begin
   low();start=1;
   if(bad==0)qi=pi;
   if(bad==1)qi=32'hfffffff8;
   if(bad==2)qi=32'h3802;
   #1;if(!reject||locked||d_req)$fatal(1,"BAD_DESCRIPTOR_QUAL %0d",bad);
   tick();if(locked||live||d_req||debt_o)$fatal(1,"BAD_DESCRIPTOR_STATE");
   low();start=0;qi=32'h3800;
  end
  $display("A2_DESC_PASS alias wrap alignment");
  low();start=1;tick();if(!locked||live||reject)$fatal(1,"NOM_PENDING");
  low();start=0;tick();if(!locked||!live||halt)$fatal(1,"NOM_LIVE");
  score=1;
  low();cv=1;ca=qi;fv=1;fa=pi;quota_add=64;
  @(posedge clk);if(!cr||!fr||cp||p1||!dp)$fatal(1,"NOM_CONCURRENT_GUARDS");
  low();cv=0;fv=0;
  @(posedge clk);if(!crv||!ce||cdata!==0||!frv||!fe||fdata!==0)$fatal(1,"NOM_GUARD_RET");
  repeat(2)tick();low();quota_add=0;
  fork
   begin
    for(integer n0=0;n0<256;n0++)send_raw(n0);
    native_done=1;tick();low();native_done=0;
   end
   begin
    for(integer j0=0;j0<2;j0++)begin
     low();while(!(d_req&&d_ready&&d_kind==C&&d_seq==63&&d_panel==j0))low();
     tick();low();ab_v=1;ab_b=(j0==1);ab_addr=ab_b?32'h2804:32'h1c00;ab_seq=8'(3+j0);ab_panel=2'(j0+1);
     #1;while(!ab_take)begin low();#1;end
     tick();low();ab_v=0;
    end
   end
  join
  #1;
  while(!success)begin if(halt||fatal_edge||!locked)$fatal(1,"NOM_ABORT");tick();end
  score=0;
  if(locked||c_count!=256||q_count!=64||p_count!=96||seen_c!=256||seen_q!=64||seen_p!=96||
     seen_ab!=2||ack_c!=4||ack_q!=4||e1_from_c!=2||mixed_guard!=1||logical_dm!=418||physical_dm!=418||checked_res!=418)
      $fatal(1,"NOM_COUNTS %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
      seen_c,seen_q,seen_p,seen_ab,ack_c,ack_q,e1_from_c,mixed_guard,logical_dm,physical_dm);
  for(integer i=0;i<256;i++)expected[c_add[i][13:2]]=c_word[i];
  for(integer i=0;i<64;i++)expected[q_add[i][13:2]]=q_word[i];
  for(integer i=0;i<4096;i++)begin
   cpu_x(0,32'(4*i),0,expected[i]);
   $display("N_CPU_R %08h %08h",32'(4*i),sampled_cpu);
  end
  $display("NOMINAL_PASS C=256 Q=64 P=96 AB=2 C_ACK=4 Q_ACK=4 E1=2 DMA=418 READBACK=4096");
  done=1;
 end
endmodule
