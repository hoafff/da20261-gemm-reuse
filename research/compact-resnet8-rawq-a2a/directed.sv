`timescale 1ns/1ps
module directed(input wire clk,output reg done=0);
 localparam [2:0] A=0,B=1,C=2,P=3,Q=4;
 localparam [31:0] AA=32'h1000,BB=32'h3000,CC=32'h2800,PP=32'h1800,QQ=32'h2000;
 logic sys_rst_n=1,lck=0,halt=0;
 wire rst_n;
 logic p_mode=0,pv=0,pw=0; logic[2:0] pk=0; logic[31:0] pa=0,pd=0; logic[3:0] pm=0;
 logic fresh=0; logic[2:0] kind=0; logic[31:0] addr=0,data=0;
 wire req,wr,ready,rv,err,amb,match,ok,held,debt,take,orphan,agu,quiet_next;
 wire[2:0] req_kind,ret_kind;
 wire[31:0] da,dd,ddata,ret_addr,fault_addr;
 logic cv=0,cw=0,fv=0; logic[31:0] ca=0,cd=0,fa=0; logic[3:0] cm=0;
 wire cr,crv,ce,fr,frv,fe,cp,dp,p0,p1;
 wire[31:0] cdata,fdata;
 p0_test_shell ps(.clk,.sys_rst_n,.rst_out(rst_n),.rq_mode(1'b1),.lock(lck),
  .a(AA),.b(BB),.c(CC),.p(PP),.q(QQ),.cv,.cw,.ca,.cd,.cm,.cr,.crv,.ce,.cdata,.fv,.fa,.fr,.frv,.fe,.fdata,
  .dv(p_mode?pv:req),.dw(p_mode?pw:wr),.dk(p_mode?pk:req_kind),.da(p_mode?pa:da),.dd(p_mode?pd:dd),
  .dm(p_mode?pm:(wr?4'hf:4'h0)),.dr(ready),.drv(rv),.de(err),.amb,.ddata,.c_phy(cp),.d_phy(dp),.p0_phy(p0),.p1_phy(p1));
 r4_issuer_a2 #(.E1(1),.TK(64)) iss (
  .clk,.rst_n,.halt,.want_r(1'b0),.want_w(1'b0),.ra(32'd0),.wa(32'd0),.wd(32'd0),
  .take_r(),.take_w(),.read_ok(),.write_ok(),.fault(),.fault_write(),.fault_addr,.quiet(),
  .req,.write(wr),.addr(da),.data(dd),.ready,.rv(rv&&!p_mode),.err,
  .a(AA),.end_a(AA+32'd448),.b(BB),.end_b(BB+32'd448),.c(CC),.end_c(CC+32'd1024),
  .m(16'd16),.n(16'd16),.k(16'd28),.reader_b(1'b0),.in_panel(8'd0),.in_chunk(8'd0),
  .write_panel(8'd0),.ra_overflow(1'b0),.wa_overflow(1'b0),.rv_ambiguous(amb&&!p_mode),
  .dma_held(held),.dma_debt(debt),.dma_quiet_next(quiet_next),.dma_orphan(orphan),.dma_agu_bad(agu),
  .dma_diag_valid(),.dma_diag_write(),.dma_diag_accepted(),.dma_diag_addr(),.dma_diag_panel(),.dma_diag_chunk(),
  .rq_mode(1'b1),.base_p(PP),.end_p(PP+32'd192),.base_q(QQ),.end_q(QQ+32'd256),
  .ax_valid(fresh),.ax_overflow(1'b0),.ax_tag_ok(1'b1),.ax_kind(kind),.ax_addr(addr),.ax_data(data),
  .ax_epoch(8'd9),.ax_panel(8'd1),.ax_seq(8'd7),.ax_take(take),.req_kind,.req_epoch(),.req_panel(),.req_seq(),
  .ret_kind,.ret_epoch(),.ret_panel(),.ret_seq(),.ret_addr,.ax_match(match),.ax_ok(ok)
 );
 logic native=0,oldmeta=0,newmeta=0,wdog=0;
 wire [7:0] rank;
 wire [1:0] meta_source;
 a2_priority sel(.rq_mode(1'b1),.matched_rsp(match),.data_fault(err),.fault_write(ret_kind==C||ret_kind==Q),
  .native_err(native),.native_code(4'd0),.meta_bad(oldmeta),.wrong_done(1'b0),.orphan,.dma_agu_bad(agu),
  .timeout_event(wdog),.p_invalid(newmeta),.q_invalid(newmeta),.fault_code(rank),.meta_source);
 always @(posedge clk)if(rst_n&&cp&&dp)$fatal(1,"DIR_DOUBLE_P0");
 task low; @(negedge clk);#1;endtask
 task tick;@(posedge clk);#1;endtask
 task clear;
  lck=0;halt=0;fresh=0;cv=0;cw=0;cm=0;fv=0;p_mode=0;pv=0;native=0;oldmeta=0;newmeta=0;wdog=0;
 endtask
 task start_release;
  repeat(4)tick();low();sys_rst_n=1;repeat(2)tick();
  if(rst_n!==1||debt||held||rv||crv||frv)$fatal(1,"DIR_NEW_EPOCH");
 endtask
 task idle_reset;
  low();clear();sys_rst_n=0;start_release();
 endtask
 task pre_fall(input string name);
  // Called at accepting rising edge +1 ns, assert warm at +2 ns.
  if(!debt||!rv||held)$fatal(1,"DIR_CUT_WITHOUT_OLD %s",name);
  #1;sys_rst_n=0;clear();#1;
  if(rst_n||debt||held||rv||crv||frv||ddata!==0||req)$fatal(1,"DIR_WARM_FLUSH %s",name);
  $display("DIR_CUT %s t=%0.0f",name,$realtime);
 endtask
 task cpu_x(input bit w,input [31:0] at,v,exp);
  low();cv=1;cw=w;ca=at;cd=v;cm=w?4'hf:4'h0;
  @(posedge clk);if(!cp||!cr||dp)$fatal(1,"DIR_CPU_REQ");
  low();cv=0;cw=0;cm=0;
  @(posedge clk);if(!crv||ce||cdata!==exp)$fatal(1,"DIR_CPU_RESP %h %h %h",at,cdata,exp);
  #1;
 endtask
 int guard_cases=0;
 task raw_probe(input [2:0] k,input bit w,input [31:0] at,input [3:0] mask,input bit good);
  low();p_mode=1;pv=1;pk=k;pw=w;pa=at;pm=mask;pd=32'haf0bbd91;
  @(posedge clk);if(!ready||dp!==good||p0!==good)$fatal(1,"DIR_MATRIX_REQ k=%0d w=%b addr=%08h mask=%x expected=%b",k,w,at,mask,good);
  low();pv=0;
  @(posedge clk);if(!rv||err!==!good||amb||(!good&&ddata!==0))$fatal(1,"DIR_MATRIX_RESP");
  #1;guard_cases++;
 endtask
 task offer(input [2:0] k,input [31:0] at,val);
  kind=k;addr=at;data=val;fresh=1;
 endtask
 task bus_err(input [2:0] k,input [31:0] at);
  idle_reset();
  low();offer(k,at,32'hfbcd5a69); // valid issuer request but test-only fabric lock remains off
  cv=1;ca=AA;fv=1;fa=PP+4;
  @(posedge clk);if(!req||!take||!ready||dp||!cp||!p1)$fatal(1,"DIR_ACTUAL_GUARD_MUX");
  low();cv=0;fv=0;lck=1;offer(B,BB,0);native=1;oldmeta=1;newmeta=1;wdog=1;
  @(posedge clk);
  if(!rv||!err||!match||ok||req||take||dp||ret_kind!==k||fault_addr!==at||
      rank!==(k==Q?8'h11:8'h10)||meta_source!==0||!crv||ce||cdata!==32'h11aa2233||
      !frv||fe||fdata!==32'h23cabd79)$fatal(1,"DIR_GUARD_RANK");
  #1;fresh=0;
  $display("DIR_MEM_PRIORITY kind=%0d no_old_ok no_replacement concurrent_CPU_P0_and_P1",k);
 endtask
 int i,j;
 logic[31:0] ranges[0:4];
 wire [31:0] q_peek;
`ifdef A2_MACRO
 assign q_peek=ps.fab.u_sysram.banks[4].ram.mem[0];
`else
 assign q_peek=ps.fab.u_sysram.mem[2048];
`endif
 initial begin
  ranges[A]=AA;ranges[B]=BB;ranges[C]=CC;ranges[P]=PP;ranges[Q]=QQ;
  #1;sys_rst_n=0;start_release();
  low();lck=1;
  for(i=0;i<8;i++)for(j=0;j<5;j++)begin
   raw_probe(3'(i),0,ranges[j],0,i==j&&(i==A||i==B||i==P));
   raw_probe(3'(i),1,ranges[j],15,i==j&&(i==C||i==Q));
  end
  raw_probe(P,0,PP+188,0,1);raw_probe(P,0,PP+192,0,0);raw_probe(P,0,PP+2,0,0);
  raw_probe(P,0,PP,1,0);raw_probe(Q,1,QQ,5,0);raw_probe(Q,1,QQ+252,15,1);raw_probe(Q,1,QQ+256,15,0);
  low();lck=0;raw_probe(P,0,PP,0,0);
  low();p_mode=0;pv=0;lck=1;
  for(i=0;i<5;i++)for(j=0;j<2;j++)begin
   low();cv=1;cw=j!=0;ca=ranges[i];cm=(j!=0)?4'h1:4'h0;
   fv=1;fa=ranges[i];@(posedge clk);if(!cr||!fr||cp||p1)$fatal(1,"DIR_SHARED_LOCK");
   low();cv=0;fv=0;cw=0;cm=0;
   @(posedge clk);if(!crv||!frv||!ce||!fe||cdata!==0||fdata!==0)$fatal(1,"DIR_SHARED_ERR");
   #1;
  end
  $display("DIR_GUARD_PASS dma=%0d cpu_fetch=10",guard_cases);
  low();lck=0;
  cpu_x(1,AA,32'h11aa2233,0);cpu_x(1,PP,32'h451a2cfe,0);cpu_x(1,PP+4,32'h23cabd79,0);
  cpu_x(1,QQ,32'h3388f1a1,0);
  bus_err(P,PP);bus_err(Q,QQ);

  idle_reset();low();lck=1;offer(Q,QQ,32'h5372fb66);cv=1;ca=32'h0040;
  @(posedge clk);if(!req||!take||ready||dp||!cp)$fatal(1,"DIR_Q_NOT_HELD");
  #1;if(!held||debt)$fatal(1,"DIR_Q_HOLD");
  low();cv=0;fresh=0;halt=1;kind=A;addr=AA;data=0;
  @(posedge clk);if(!held||!req||!dp||da!==QQ||dd!==32'h5372fb66||req_kind!==Q)$fatal(1,"DIR_Q_HOLD_LOST");
  #1;if(held||!debt)$fatal(1,"DIR_Q_DRAIN_DEBT");
  @(posedge clk);if(!ok||ret_kind!==Q||ret_addr!==QQ||req)$fatal(1,"DIR_Q_DRAIN_OK");
  #1;if(debt||req)$fatal(1,"DIR_Q_DEBT_REMAINS");
  $display("DIR_HELD_PASS Q physical drain preserves old token; halt had no fresh request");

  idle_reset();low();lck=1;offer(C,CC,32'h91bd6842);
  @(posedge clk);if(!req||!dp)$fatal(1,"DIR_C_OFFER");
  low();offer(Q,QQ,32'h9786cbad);native=1;
  @(posedge clk);if(!ok||ret_kind!==C||!take||!dp||req_kind!==Q||rank!==8'h12)
    $fatal(1,"DIR_VISIBLE_UNRELATED");
  #1;fresh=0;halt=1;
  @(posedge clk);if(!ok||ret_kind!==Q||req||!halt)$fatal(1,"DIR_Q_REPL_DRAIN");
  #1;if(debt)$fatal(1,"DIR_Q_REPL_DEBT");
  $display("DIR_PROVISIONAL_PASS old_C_OK same_edge new_Q_accept native_rank Q_drain");

  idle_reset();low();lck=1;offer(P,PP,0);tick();pre_fall("P");
  #7;if(rv||ps.fab.p0_q!==32'h451a2cfe||ddata!==0)$fatal(1,"DIR_OLD_P_RAW_Q");
  start_release();
  lck=1;offer(P,PP+4,0);
  @(posedge clk);if(!dp||rv||debt)$fatal(1,"DIR_FIRST_P_R3");
  #1;offer(A,AA,0);
  @(posedge clk);if(!ok||ret_kind!==P||ret_addr!==PP+4||ddata!==32'h23cabd79||!dp)$fatal(1,"DIR_P_SAME_BANK_E1");
  #1;fresh=0;
  @(posedge clk);if(!ok||ret_kind!==A||ret_addr!==AA||ddata!==32'h11aa2233||dp)$fatal(1,"DIR_A_CROSS_BANK_RETURN");
  #1;low();offer(Q,QQ,32'hc3c5eedb);tick();pre_fall("Q");
`ifdef A2_MACRO
  if(q_peek!==32'h9786cbad)$fatal(1,"DIR_W_EARLY_MACRO");
`else
  if(q_peek!==32'hc3c5eedb)$fatal(1,"DIR_W_EARLY_LOGICAL");
`endif
  #4;if(q_peek!==32'hc3c5eedb||rv)$fatal(1,"DIR_W_LATE");
  start_release();cpu_x(0,QQ,0,32'hc3c5eedb);
  $display("DIR_RESET_PASS closed_flush P_old_raw_without_valid fresh_P_A correct Q_write_retained");
  done=1;
 end
endmodule
