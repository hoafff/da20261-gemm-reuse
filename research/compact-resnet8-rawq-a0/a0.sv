module a0(
 input logic clk,rst_n,start,
 input logic [31:0] ai,bi,ci,pi,qi,
 input logic [7:0] epoch_i,
 input logic ext_priority_i,ext_fatal,native_done,reader_end,
 input logic raw_v,input logic[31:0] raw_d,input logic[3:0] raw_keep,input logic raw_last,
 output wire raw_ready,input logic[6:0] quota_add,
 input logic ab_v,ab_b,input logic[31:0] ab_addr,input logic[7:0] ab_seq,
 input logic[1:0] ab_panel,output wire ab_take,ab_ok,
 output wire d_req,d_wr,output wire[2:0] d_kind,output wire[31:0] d_addr,d_wdata,
 output wire[7:0] d_epoch,d_seq,output wire[2:0] d_panel,output wire[3:0] d_mask,
 input logic d_ready,rsp_v,rsp_err,rsp_ambiguous,input logic[31:0] rsp_data,
 input logic[31:0] cpu_probe,fetch_probe,output wire cpu_guard,fetch_guard,
 output wire locked,live,halt,success,reject,fatal_edge,held_o,debt_o,quiet_next,
 output wire c_ack,c_last_ack,q_ack,c_ok,q_ok,p_ok,orphan,match_ok,first_offer,logical_fork_excess,
 output wire side_fire,q_local_fire, raw_slot,
 output logic [7:0] fatal_code,output logic [8:0] c_count,
 output logic [6:0] q_count,p_count,output logic [8:0] raw_count
);
 localparam [2:0] A=0,B=1,P=2,C=3,Q=4;
 localparam [2:0] IDLE=0,PENDING=1,ACTIVE=2,DRAIN=3,HALT=4,SUCCESS=5;
 localparam [7:0] MEM=1,EXT=2,STREAM=3,OWN=4;
 logic [2:0] state;
 logic [31:0] aa,bb,cc,pp,qq;
 logic [7:0] epoch;
 logic ext_priority,done_seen,expect_done;
 logic [8:0] budget;
 logic [5:0] p_fill;
 logic [2:0] p_panel;
 logic p_pending,q_pending;
 logic [31:0] meta[0:23];
 typedef struct packed {
  logic [2:0] kind;
  logic [7:0] e;
  logic [2:0] panel;
  logic [7:0] seq;
  logic [31:0] addr,wd;
 } rec_t;
 rec_t owner, candidate;
 logic held,debt;
 logic [7:0] cur_error;
 wire [32:0] ae={1'b0,ai}+33'd448,be={1'b0,bi}+33'd448,ce={1'b0,ci}+33'd1024;
 wire [32:0] pe={1'b0,pi}+33'd192,qe={1'b0,qi}+33'd256;
 function automatic logic bounds(input [31:0] base,input [32:0] endx);
  bounds=(base[2:0]==0 && base>=32'h1000 && endx<=33'h4000);
 endfunction
 function automatic logic separate(input [31:0] a,b,input [32:0] ae,be);
  separate=(ae<={1'b0,b} || be<={1'b0,a});
 endfunction
 function automatic logic inside_word(input [31:0] addr,base,input [32:0] limit);
  inside_word=addr[1:0]==0 && addr>=base && ({1'b0,addr}+33'd4)<=limit;
 endfunction
 function automatic logic protected_probe(input [31:0] addr, a0, b0, c0, p0, q0);
  protected_probe=(addr>=a0&&addr<a0+448)||(addr>=b0&&addr<b0+448)||
                  (addr>=c0&&addr<c0+1024)||(addr>=p0&&addr<p0+192)||(addr>=q0&&addr<q0+256);
 endfunction
 wire desc_ok=bounds(ai,ae)&&bounds(bi,be)&&bounds(ci,ce)&&bounds(pi,pe)&&bounds(qi,qe)&&
              separate(ai,bi,ae,be)&&separate(ai,ci,ae,ce)&&separate(ai,pi,ae,pe)&&separate(ai,qi,ae,qe)&&
              separate(bi,ci,be,ce)&&separate(bi,pi,be,pe)&&separate(bi,qi,be,qe)&&
              separate(ci,pi,ce,pe)&&separate(ci,qi,ce,qe)&&separate(pi,qi,pe,qe);
 assign live=rst_n&&state==ACTIVE;
 assign halt=rst_n&&(state==DRAIN||state==HALT);
 assign locked=rst_n&&(state==PENDING||state==ACTIVE||halt);
 assign success=rst_n&&state==SUCCESS;
 wire measuring=rst_n&&(state==PENDING||state==ACTIVE);
 wire admissible=rst_n&&(state==IDLE||state==SUCCESS)&&!held&&!debt;
 assign reject=start&&admissible&&!desc_ok;
 assign cpu_guard=cpu_probe[1:0]!=0||cpu_probe>=32'h4000||(locked&&protected_probe(cpu_probe,aa,bb,cc,pp,qq));
 assign fetch_guard=fetch_probe[1:0]!=0||fetch_probe>=32'h4000||(locked&&protected_probe(fetch_probe,aa,bb,cc,pp,qq));

 wire [2:0] raw_panel={1'b0,raw_count[7:6]};
 wire meta_ready=live&&p_fill==24&&p_panel==raw_panel;
 wire c_ready,c_v,u_v,u_ready,u_start_ready,u_active,u_busy,u_out_v,u_out_ready,u_out_last,u_commit,u_done,u_fault,u_bad,u_killed;
 wire [31:0] u_out_data;
 wire [3:0] u_out_keep;
 wire [7:0] u_epoch;
 wire [5:0] u_word;
 wire raw_fire=raw_v&&raw_ready;
 wire c_fire;
 a0_fork fork0(.raw_v,.writer_ready(c_ready),.u_ready,.meta_ready,.q_pending,.monitor_live(locked),
   .pending(state==PENDING),.over_budget(raw_count>=budget),.raw_ready,.writer_v(c_v),.u_v,.excess(logical_fork_excess));
 wire start_units=state==PENDING&&!fatal_edge&&u_start_ready;
 assign side_fire=u_v&&u_ready;
 rawq_u #(.SERIAL(1)) mini(.clk,.rst(!rst_n),.kill(halt),.start_valid(start_units),.start_epoch(epoch),
   .start_ready(u_start_ready),.in_valid(u_v),.in_epoch(epoch),.in_word(raw_count[7:2]),.in_lane(raw_count[1:0]),
   .in_c(raw_d),.in_corr(meta[{2'b00,raw_count[2:0]}]),
   .in_m(meta[{2'b01,raw_count[2:0]}]),.in_shift(meta[{2'b10,raw_count[2:0]}]),.in_ready(u_ready),
   .out_valid(u_out_v),.out_ready(u_out_ready),.out_epoch(u_epoch),.out_word(u_word),.out_data(u_out_data),
   .out_keep(u_out_keep),.out_last(u_out_last),.out_commit(u_commit),.out_done(u_done),
   .active(u_active),.busy(u_busy),.fault_event(u_fault),.faulted(u_bad),.killed(u_killed));

 wire c_want,c_take,c_bad,c_of;
 wire [31:0] c_addr,c_wd;
 wire [4:0] committed;
 wire [7:0] stream_panel,write_panel;
 wire matched = rst_n&&rsp_v&&debt&&!rsp_ambiguous;
 assign orphan=rst_n&&(rsp_ambiguous||(rsp_v&&!debt));
 assign match_ok=matched&&!rsp_err;
 wire writer_mem_ok=match_ok&&owner.kind==C;
 r4_writer legacy(.clk,.rst_n,.start(start_units),.live,.monitor_live(locked),.halt,.fatal_edge,
   .m(16'd16),.n(16'd16),.c(cc),.quota_increment(quota_add),.ov(c_v),.ordy(c_ready),.od(raw_d),.ok(raw_keep),.olast(raw_last),
   .want(c_want),.chosen(c_take),.write_ok(writer_mem_ok),.wa(c_addr),.wd(c_wd),.committed,
   .last_ack(c_last_ack),.panel_ack(c_ack),.bad_meta(c_bad),.had_output(c_fire),.slot_full(raw_slot),
   .stream_panel,.write_panel,.wa_overflow(c_of));

 wire p_want=live&&p_panel<4&&p_fill<24&&!p_pending;
 wire q_want=live&&u_out_v&&!q_pending;
 wire [31:0] p_addr=pp+32'((p_fill>>3)*64)+32'((8*(p_panel%2)+p_fill[2:0])*4);
 wire [31:0] q_addr=qq+32'(16*(8*(u_word[5:4]>>1)+(u_word[3:0]>>1)))+
                      32'(8*u_word[4])+32'(4*u_word[0]);
 logic address_ok;
 always @* begin
  candidate='0;
  candidate.e=epoch;
  if(c_want) begin
   candidate.kind=C;candidate.addr=c_addr;candidate.wd=c_wd;candidate.panel=write_panel[2:0];candidate.seq={2'b0,c_count[5:0]};
   address_ok=!c_of&&write_panel<4&&write_panel[1:0]==c_count[7:6]&&inside_word(c_addr,cc,{1'b0,cc}+33'd1024);
  end else if(q_want) begin
   candidate.kind=Q;candidate.addr=q_addr;candidate.wd=u_out_data;candidate.panel={1'b0,u_word[5:4]};candidate.seq={4'b0,u_word[3:0]};
   address_ok=u_epoch==epoch&&u_out_keep==15&&u_out_last==(u_word==63)&&u_word==q_count[5:0]&&
              p_panel=={1'b0,u_word[5:4]}&&inside_word(q_addr,qq,{1'b0,qq}+33'd256);
  end else if(p_want) begin
   candidate.kind=P;candidate.addr=p_addr;candidate.panel=p_panel;candidate.seq={2'b0,p_fill};
   address_ok=inside_word(p_addr,pp,{1'b0,pp}+33'd192);
  end else begin
   candidate.kind=ab_b?B:A;candidate.addr=ab_addr;candidate.panel={1'b0,ab_panel};candidate.seq=ab_seq;
   address_ok=ab_b?inside_word(ab_addr,bb,{1'b0,bb}+33'd448):inside_word(ab_addr,aa,{1'b0,aa}+33'd448);
  end
 end
 wire examine=live&&!held&&!orphan&&(!debt||match_ok)&&(c_want||q_want||p_want||ab_v);
 wire agu_bad=examine&&!address_ok;
 assign first_offer=examine&&address_ok;
 wire c_offer=first_offer&&candidate.kind==C;
 wire q_offer=first_offer&&candidate.kind==Q;
 wire p_offer=first_offer&&candidate.kind==P;
 assign c_take=c_offer;
 assign ab_take=first_offer&&(candidate.kind==A||candidate.kind==B);
 assign ab_ok=match_ok&&(owner.kind==A||owner.kind==B)&&live&&!fatal_edge;
 wire discard_local=halt&&u_out_v; // no SRAM request: not a globally offered Q word
 assign u_out_ready=q_offer||discard_local;
 assign q_local_fire=u_out_v&&u_out_ready;
 assign d_req=rst_n&&(held||first_offer);
 wire rec_t visible=held?owner:candidate;
 assign d_kind=visible.kind;assign d_addr=visible.addr;assign d_wdata=visible.wd;
 assign d_wr=d_req&&(visible.kind==C||visible.kind==Q);
 assign d_mask=d_wr?4'hf:4'h0;
 assign d_epoch=visible.e;assign d_panel=visible.panel;assign d_seq=visible.seq;
 assign held_o=held;assign debt_o=debt;
 assign quiet_next=!d_req&&(!debt||matched);
 wire rq_accept=d_req&&d_ready;
 wire p_transport_ok=match_ok&&owner.kind==P;
 wire q_transport_ok=match_ok&&owner.kind==Q;
 wire owner_bad=match_ok&&
   ((owner.e!=epoch)||
    (owner.kind==P&&(!p_pending||owner.panel!=p_panel||owner.seq!={2'b0,p_fill}))||
    (owner.kind==Q&&(!q_pending||owner.panel!={1'b0,q_count[5:4]}||owner.seq!={4'b0,q_count[3:0]})));
 wire p_sem_bad=p_transport_ok&&((p_fill>=8&&p_fill<16&&($signed(rsp_data)<=0))||
                              (p_fill>=16&&($signed(rsp_data)<-32'sd11||$signed(rsp_data)>-32'sd7)));
 wire stream_bad=c_bad||logical_fork_excess||u_fault||(native_done&&!expect_done)||p_sem_bad;
 always @* begin
  if(ext_fatal&&ext_priority)cur_error=EXT;
  else if(matched&&rsp_err)cur_error=MEM;
  else if(ext_fatal)cur_error=EXT;
  else if(stream_bad)cur_error=STREAM;
  else if(orphan||agu_bad||owner_bad)cur_error=OWN;
  else cur_error=0;
 end
 assign fatal_edge=measuring&&cur_error!=0;
 assign c_ok=writer_mem_ok&&live&&!fatal_edge;
 assign p_ok=p_transport_ok&&live&&!fatal_edge;
 assign q_ok=q_transport_ok&&live&&!fatal_edge;
 assign q_ack=q_ok&&q_count[3:0]==15;
 wire complete_cond=live&&!fatal_edge&&done_seen&&reader_end&&raw_count==256&&c_count==256&&
                   q_count==64&&p_count==96&&!raw_slot&&!u_out_v&&!u_active&&!u_busy&&!p_pending&&
                   !q_pending&&quiet_next;

 always_ff @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin
   state<=IDLE;aa<=0;bb<=0;cc<=0;pp<=0;qq<=0;epoch<=0;ext_priority<=0;
   done_seen<=0;expect_done<=0;fatal_code<=0;
   budget<=0;raw_count<=0;c_count<=0;q_count<=0;p_count<=0;
   p_panel<=0;p_fill<=0;p_pending<=0;q_pending<=0;
   held<=0;debt<=0;owner<='0;
  end else begin
   held<=d_req&&!d_ready;
   debt<=(debt&&!matched)||rq_accept;
   if(first_offer)owner<=candidate;
   if(p_offer)p_pending<=1;
   if(q_offer)q_pending<=1;
   if(matched&&owner.kind==P)p_pending<=0;
   if(matched&&owner.kind==Q)q_pending<=0;
   if(start&&admissible&&desc_ok) begin
    state<=PENDING;aa<=ai;bb<=bi;cc<=ci;pp<=pi;qq<=qi;epoch<=epoch_i;ext_priority<=ext_priority_i;
    done_seen<=0;expect_done<=0;fatal_code<=0;budget<=0;raw_count<=0;c_count<=0;q_count<=0;p_count<=0;
    p_panel<=0;p_fill<=0;p_pending<=0;q_pending<=0;
   end else begin
    if(measuring)expect_done<=raw_fire&&raw_last&&!fatal_edge;
    if(live)budget<=budget+9'(quota_add);
    if(raw_fire)raw_count<=raw_count+1'b1;
    if(c_ok)c_count<=c_count+1'b1;
    if(p_ok)begin meta[p_fill[4:0]]<=rsp_data;p_fill<=p_fill+1'b1;p_count<=p_count+1'b1;end
    if(q_ok)begin
     q_count<=q_count+1'b1;
     if(q_count[3:0]==15)begin p_fill<=0;p_panel<=p_panel+1'b1;end
    end
    if(native_done&&expect_done&&!fatal_edge)done_seen<=1;
    if(fatal_edge) begin state<=quiet_next?HALT:DRAIN;fatal_code<=cur_error;end
    else if(start_units)state<=ACTIVE;
    else if(complete_cond)state<=SUCCESS;
    else if(state==DRAIN&&quiet_next)state<=HALT;
   end
  end
 end
endmodule
