`timescale 1ns/1ps
// No MCU, no extra APB register. The programmable RQ tuple is a harness sideband.
module a3a_top (
 input logic clk,sys_rst_n,sel,enable,wr,
 input logic [31:0] addr,wd, input logic[3:0] strb,
 output logic [31:0] rd, output logic ready,err,irq,
 input logic rq_requested,input logic[31:0] rq_p_i,rq_q_i,input logic[7:0] rq_epoch_i,
 input logic cv,cw,fv,input logic [31:0] ca,cd,fa,input logic[3:0] cm,
 output logic cr,crv,ce,fr,frv,fe,output logic[31:0] cdata,fdata
);
 @PINNED_RESET@
 localparam [2:0] A=0,B=1,C=2,P=3,Q=4;
 wire dev=addr[31:12]==20'h40001;
 wire reg_ready,reg_err;
 wire[31:0] reg_data;
 assign ready=dev?reg_ready:rst_n;
 assign err=dev?reg_err:rst_n&&sel&&enable;
 assign rd=dev?reg_data:32'd0;
 wire[15:0] m,n,k;
 wire[31:0] a,b,c,end_a,end_b,end_c;
 wire cmd,live,lock,halt,launch,complete,fatal_edge;
 wire cmd_ready,core_busy,native_done,native_err,native_tag_valid;
 wire[3:0] native_code;
 wire[7:0] native_panel,native_chunk;
 wire iv,ir,ilast,raw_v,raw_ready,olast;
 wire[31:0] idata,raw_data;
 wire[3:0] ikeep,okeep;
 wire ram_re,ram_we;
 wire infire=iv&&ir, in_stall=iv&&!ir, out_stall=raw_v&&!raw_ready;
 wire cpu_debt=rst_n&&(cv||crv);
 wire reader_end,reader_b,rd_want,rd_take,rd_ok,ra_of;
 wire[6:0] quota;
 wire[7:0] in_panel,in_chunk;
 wire[31:0] rd_addr;
 wire quiet,slot_full,outfire,meta_bad,last_ack,panel_ack;
 wire[4:0] committed;
 wire[7:0] stream_panel,write_panel;
 wire wr_want,wr_take,wr_ok,wr_of,writer_meta,wr_ready;
 wire[31:0] wr_addr,wr_data;
 wire dreq,dready,dwr,drv,data_fault,fault_write,derr,amb;
 wire[31:0] fault_addr,daddr,ddata,drdata;
 wire dma_held,dma_debt,dma_quiet_next,dma_orphan,dma_agu_bad;
 wire dma_diag_valid,dma_diag_write,dma_diag_accepted;
 wire[31:0] dma_diag_addr;
 wire[7:0] dma_diag_panel,dma_diag_chunk;
 wire[2:0] req_kind,rq_ret_kind;
 wire[7:0] req_epoch,req_panel,req_seq,rq_ret_epoch,rq_ret_panel,rq_ret_seq;
 wire[31:0] rq_ret_addr;
 wire rq_peer_ready,rq_active,rq_q_ack;
 wire[31:0] rq_p,rq_p_end,rq_q,rq_q_end;
 wire[7:0] rq_epoch;
 wire[6:0] rq_q_committed;
 wire start_streams=cmd&&cmd_ready&&!halt&&!fatal_edge;
 wire native_cancel=native_err&&(native_code==4'd2||native_code==4'd3);

 r4_control_a2b #(.EXPERIMENT(1)) ctl(
    .sel(sel&&dev),.addr(addr[11:0]),.ready(reg_ready),.err(reg_err),.rd(reg_data),.*);
 r4_reader #(.A_ONLY(1),.RETAIN_A(1)) reader (
    .clk,.rst_n,.start(start_streams),.halt,.fatal_edge,.m,.n,.k,.a,.b,.native_cancel,
    .ra_overflow(ra_of),.want(rd_want),.read_addr(rd_addr),.chosen(rd_take),.response(rd_ok),
    .rdata(drdata),.iv,.ir,.idata,.ikeep,.ilast,.finished(reader_end),.is_b(reader_b),
    .quota_increment(quota),.panel(in_panel),.chunk(in_chunk));
 r4_core #(.A_ONLY(1),.RETAIN_A(1),.SAMEGROUP_AB(1)) core (
    .clk,.rst_n,.cmd_valid(cmd),.cmd_ready,.m,.n,.k,.iv,.ir,.idata,.ikeep,.ilast,
    .ov(raw_v),.ordy(raw_ready),.od(raw_data),.okeep,.olast,
    .done(native_done),.busy(core_busy),.error(native_err),.error_code(native_code),
    .native_tag_valid,.native_panel,.native_chunk,.ram_re,.ram_we);

 logic [8:0] raw_n,budget,c_ret_n;
 logic [6:0] p_ret_n;
 logic [2:0] p_panel;
 logic [5:0] p_fill;
 logic p_pending,q_pending;
 logic [31:0] meta[0:23];
 wire [1:0] raw_panel=raw_n[7:6];
 wire [2:0] raw_lane_col=raw_n[2:0];
 wire cache_ready=live&&p_fill==24&&p_panel=={1'b0,raw_panel};
 wire wr_v,q_v,q_ready,atomic_ready,fork_excess;
 a0_fork fork0(.raw_v,.writer_ready(wr_ready),.u_ready(q_ready),.meta_ready(cache_ready),.q_pending,
    .monitor_live(lock&&rq_active),.pending(lock&&!live&&!halt),.over_budget(raw_n>=budget),
    .raw_ready(atomic_ready),.writer_v(wr_v),.u_v(q_v),.excess(fork_excess));
 assign raw_ready=rq_active?atomic_ready:wr_ready;
 r4_writer writer(.clk,.rst_n,.start(start_streams),.live,.monitor_live(lock),.halt,.fatal_edge,
    .m,.n,.c,.quota_increment(quota),.ov(rq_active?wr_v:raw_v),.ordy(wr_ready),.od(raw_data),.ok(okeep),.olast,
    .want(wr_want),.chosen(wr_take),.write_ok(wr_ok),.wa(wr_addr),.wd(wr_data),.committed,
    .last_ack,.panel_ack,.bad_meta(writer_meta),.had_output(outfire),.slot_full,
    .stream_panel,.write_panel,.wa_overflow(wr_of));

 wire u_start_ready,u_active,u_busy,u_out_v,u_out_ready,u_out_last,u_commit,u_done,u_fault,u_bad,u_killed;
 wire[7:0] u_epoch;
 wire[5:0] u_word;
 wire[31:0] u_out_data;
 wire[3:0] u_out_keep;
 rawq_u #(.SERIAL(1)) mini(
    .clk,.rst(!rst_n),.kill(halt),.start_valid(start_streams&&rq_active),.start_epoch(rq_epoch),
    .start_ready(u_start_ready),.in_valid(rq_active&&q_v),.in_epoch(rq_epoch),
    .in_word(raw_n[7:2]),.in_lane(raw_n[1:0]),.in_c(raw_data),
    .in_corr(meta[{2'b00,raw_lane_col}]),.in_m(meta[{2'b01,raw_lane_col}]),
    .in_shift(meta[{2'b10,raw_lane_col}]),.in_ready(q_ready),
    .out_valid(u_out_v),.out_ready(u_out_ready),.out_epoch(u_epoch),.out_word(u_word),
    .out_data(u_out_data),.out_keep(u_out_keep),.out_last(u_out_last),.out_commit(u_commit),.out_done(u_done),
    .active(u_active),.busy(u_busy),.fault_event(u_fault),.faulted(u_bad),.killed(u_killed));

 wire p_want=live&&p_panel<4&&p_fill<24&&!p_pending;
 wire q_want=live&&u_out_v&&!q_pending;
 wire[32:0] p_at={1'b0,rq_p}+33'((p_fill>>3)*64)+33'((8*p_panel[0]+p_fill[2:0])*4);
 wire[32:0] q_at={1'b0,rq_q}+33'(16*(8*u_word[5]+u_word[3:1]))+33'(8*u_word[4])+33'(4*u_word[0]);
 wire typed_valid=wr_want||q_want||p_want||rd_want;
 wire[2:0] kind=wr_want?C:q_want?Q:p_want?P:reader_b?B:A;
 wire[31:0] typed_addr=wr_want?wr_addr:q_want?q_at[31:0]:p_want?p_at[31:0]:rd_addr;
 wire[31:0] typed_data=wr_want?wr_data:q_want?u_out_data:32'd0;
 wire[7:0] typed_panel=wr_want?write_panel:q_want?8'(u_word[5:4]):p_want?8'(p_panel):in_panel;
 logic[7:0] a_req_n,b_req_n;
 wire[7:0] typed_seq=wr_want?8'(c_ret_n[5:0]):q_want?8'(u_word[3:0]):p_want?8'(p_fill):reader_b?b_req_n:a_req_n;
 wire typed_overflow=wr_want?wr_of:q_want?q_at[32]:p_want?p_at[32]:ra_of;
 wire typed_tag_ok = wr_want ? (c_ret_n<256 && write_panel==8'(c_ret_n[7:6])) :
                    q_want ? (rq_q_committed<64 && u_epoch==rq_epoch && u_out_keep==15 &&
                              u_out_last==(u_word==63) && 7'(u_word)==rq_q_committed &&
                              p_panel=={1'b0,u_word[5:4]}) :
                    p_want ? (p_panel<4 && p_fill<24 && p_ret_n<96) : (in_panel<4 && in_chunk==0);
 wire typed_take,raw_take_r,raw_take_w,raw_read_ok,raw_wr_ok,matched,match_ok;
 assign rd_take=rq_active?(typed_take&&(kind==A||kind==B)):raw_take_r;
 assign rd_ok=rq_active?(match_ok&&(rq_ret_kind==A||rq_ret_kind==B)):raw_read_ok;
 assign wr_take=rq_active?(typed_take&&kind==C):raw_take_w;
 assign wr_ok=rq_active?(match_ok&&rq_ret_kind==C):raw_wr_ok;
 assign u_out_ready=(typed_take&&kind==Q)||(halt&&u_out_v);
 wire p_transport_ok=matched&&!derr&&rq_ret_kind==P;
 wire p_tag_fault=p_transport_ok&&(!p_pending||rq_ret_epoch!=rq_epoch||rq_ret_panel!=8'(p_panel)||
                                rq_ret_seq!=8'(p_fill)||33'(rq_ret_addr)!=p_at||p_fill>=24||p_ret_n>=96);
 wire p_sem_fault=p_transport_ok&&((p_fill>=8&&p_fill<16&&($signed(drdata)<=0))||
                    (p_fill>=16&&($signed(drdata)<-32'sd11||$signed(drdata)>-32'sd7)));
 wire side_start_fault=cmd&&cmd_ready&&!halt&&rq_active&&!u_start_ready;
 assign meta_bad=writer_meta||(rq_active&&(fork_excess||p_tag_fault||p_sem_fault||u_fault||side_start_fault));
 assign rq_peer_ready=rq_active&&p_ret_n==96&&p_panel==4&&p_fill==0&&raw_n==256&&c_ret_n==256&&
                      !p_pending&&!q_pending&&!u_active&&!u_busy&&!u_out_v&&!u_bad;
 r4_issuer_a2 #(.E1(1),.TK(64)) issuer(
    .clk,.rst_n,.halt,.want_r(rd_want),.want_w(wr_want),.ra(rd_addr),.wa(wr_addr),.wd(wr_data),
    .take_r(raw_take_r),.take_w(raw_take_w),.read_ok(raw_read_ok),.write_ok(raw_wr_ok),
    .fault(data_fault),.fault_write,.fault_addr,.quiet,
    .req(dreq),.write(dwr),.addr(daddr),.data(ddata),.ready(dready),.rv(drv),.err(derr),
    .a,.end_a,.b,.end_b,.c,.end_c,.m,.n,.k,.reader_b,.in_panel,.in_chunk,.write_panel,
    .ra_overflow(ra_of),.wa_overflow(wr_of),.rv_ambiguous(amb),
    .dma_held,.dma_debt,.dma_quiet_next,.dma_orphan,.dma_agu_bad,
    .dma_diag_valid,.dma_diag_write,.dma_diag_accepted,.dma_diag_addr,.dma_diag_panel,.dma_diag_chunk,
    .rq_mode(rq_active),.base_p(rq_p),.end_p(rq_p_end),.base_q(rq_q),.end_q(rq_q_end),
    .ax_valid(typed_valid),.ax_overflow(typed_overflow),.ax_tag_ok(typed_tag_ok),.ax_kind(kind),
    .ax_addr(typed_addr),.ax_data(typed_data),.ax_epoch(rq_epoch),.ax_panel(typed_panel),.ax_seq(typed_seq),
    .ax_take(typed_take),.req_kind,.req_epoch,.req_panel,.req_seq,
    .ret_kind(rq_ret_kind),.ret_epoch(rq_ret_epoch),.ret_panel(rq_ret_panel),.ret_seq(rq_ret_seq),
    .ret_addr(rq_ret_addr),.ax_match(matched),.ax_ok(match_ok));
 wire[3:0] mask=dwr?4'hf:4'h0;
 r4_fabric_a2 #(.DMA_E1(1)) fab(
    .clk,.rst_n,.lock,.base_a(a),.end_a,.base_b(b),.end_b,.base_c(c),.end_c,
    .fetch_req_valid(fv),.fetch_req_addr(fa),.fetch_req_ready(fr),
    .fetch_rsp_valid(frv),.fetch_rsp_error(fe),.fetch_rsp_data(fdata),
    .c_valid(cv),.c_write(cw),.c_addr(ca),.c_wdata(cd),.c_strb(cm),.c_ready(cr),
    .c_rvalid(crv),.c_error(ce),.c_rdata(cdata),.c_rsp_ready(rst_n),
    .d_valid(dreq),.d_write(dwr),.d_addr(daddr),.d_wdata(ddata),.d_strb(mask),
    .d_ready(dready),.d_rvalid(drv),.d_error(derr),.d_rsp_ambiguous(amb),.d_rdata(drdata),.d_rsp_ready(rst_n),
    .rq_mode(rq_active),.base_p(rq_p),.end_p(rq_p_end),.base_q(rq_q),.end_q(rq_q_end),.d_kind(req_kind));

 always_ff @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
       raw_n<=0;budget<=0;c_ret_n<=0;p_ret_n<=0;p_panel<=0;p_fill<=0;
       p_pending<=0;q_pending<=0;a_req_n<=0;b_req_n<=0;
    end else if(start_streams) begin
       raw_n<=0;budget<=0;c_ret_n<=0;p_ret_n<=0;p_panel<=0;p_fill<=0;
       p_pending<=0;q_pending<=0;a_req_n<=0;b_req_n<=0;
    end else if(rq_active) begin
       if(live)budget<=budget+9'(quota);
       if(outfire&&!fatal_edge)raw_n<=raw_n+1'b1;
       if(typed_take&&kind==A)a_req_n<=a_req_n+1'b1;
       if(typed_take&&kind==B)b_req_n<=b_req_n+1'b1;
       if(typed_take&&kind==P)p_pending<=1;
       if(typed_take&&kind==Q)q_pending<=1;
       if(matched&&rq_ret_kind==P)p_pending<=0;
       if(matched&&rq_ret_kind==Q)q_pending<=0;
       if(wr_ok&&live&&!fatal_edge)c_ret_n<=c_ret_n+1'b1;
       if(p_transport_ok&&live&&!fatal_edge)begin
          meta[p_fill[4:0]]<=drdata;
          p_ret_n<=p_ret_n+1'b1;
          p_fill<=p_fill+1'b1;
       end
       // Actual A2b architectural Q ACK is the only permission to change P panel.
       if(rq_q_ack)begin p_fill<=0;p_panel<=p_panel+1'b1;end
    end
 end
endmodule
