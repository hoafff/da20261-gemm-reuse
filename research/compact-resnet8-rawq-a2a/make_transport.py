"""Generate a single source-derived transport shim from the pinned A0 adapter."""
import hashlib
from pathlib import Path

src=Path("src/a0.sv").read_text()
assert hashlib.sha256(src.encode()).hexdigest() == "dab7a6753e7b50f5abf3c2bccc47065623a9727bb6c4d87a134328e00882d35f"

def change(old,new):
    global src
    assert src.count(old)==1,old[:70]
    src=src.replace(old,new,1)

change("module a0(", "module a2_transport(")
change("input logic ext_priority_i,ext_fatal,native_done,reader_end,",
       "input logic ext_fatal,legacy_meta_fault,watchdog_fault,native_done,reader_end,")
change(" input logic[31:0] cpu_probe,fetch_probe,output wire cpu_guard,fetch_guard,",
       " output wire [31:0] snap_a,snap_b,snap_c,snap_p,snap_q,\n"
       " output logic [31:0] fatal_addr, output logic [2:0] fatal_kind,\n"
       " output logic [1:0] fatal_meta,")
change(" localparam [2:0] A=0,B=1,P=2,C=3,Q=4;", " localparam [2:0] A=0,B=1,C=2,P=3,Q=4;")
change(" localparam [7:0] MEM=1,EXT=2,STREAM=3,OWN=4;\n","")
change(" logic ext_priority,done_seen,expect_done;", " logic done_seen,expect_done;")
change(""" function automatic logic protected_probe(input [31:0] addr, a0, b0, c0, p0, q0);
  protected_probe=(addr>=a0&&addr<a0+448)||(addr>=b0&&addr<b0+448)||
                  (addr>=c0&&addr<c0+1024)||(addr>=p0&&addr<p0+192)||(addr>=q0&&addr<q0+256);
 endfunction
""","")
change(""" assign cpu_guard=cpu_probe[1:0]!=0||cpu_probe>=32'h4000||(locked&&protected_probe(cpu_probe,aa,bb,cc,pp,qq));
 assign fetch_guard=fetch_probe[1:0]!=0||fetch_probe>=32'h4000||(locked&&protected_probe(fetch_probe,aa,bb,cc,pp,qq));
""",""" assign snap_a=aa; assign snap_b=bb; assign snap_c=cc; assign snap_p=pp; assign snap_q=qq;
""")
change(""" wire matched = rst_n&&rsp_v&&debt&&!rsp_ambiguous;
 assign orphan=rst_n&&(rsp_ambiguous||(rsp_v&&!debt));
 assign match_ok=matched&&!rsp_err;
""",""" wire matched;
 wire [7:0] req_panel8, ret_panel8;
 wire [31:0] matched_err_addr;
 wire [2:0] ret_kind;
 wire [7:0] ret_epoch, ret_seq;
 wire [31:0] ret_addr;
 wire agu_bad;
""")
change(""" wire [31:0] p_addr=pp+32'((p_fill>>3)*64)+32'((8*(p_panel%2)+p_fill[2:0])*4);
 wire [31:0] q_addr=qq+32'(16*(8*(u_word[5:4]>>1)+(u_word[3:0]>>1)))+
                      32'(8*u_word[4])+32'(4*u_word[0]);""",""" wire [32:0] wide_p_addr={1'b0,pp}+33'((p_fill>>3)*64)+33'((8*(p_panel%2)+p_fill[2:0])*4);
 wire [32:0] wide_q_addr={1'b0,qq}+33'(16*(8*(u_word[5:4]>>1)+(u_word[3:0]>>1)))+
                      33'(8*u_word[4])+33'(4*u_word[0]);
 wire [31:0] p_addr=wide_p_addr[31:0], q_addr=wide_q_addr[31:0];""")
change(""" wire examine=live&&!held&&!orphan&&(!debt||match_ok)&&(c_want||q_want||p_want||ab_v);
 wire agu_bad=examine&&!address_ok;
 assign first_offer=examine&&address_ok;""",""" wire any_offer=live&&(c_want||q_want||p_want||ab_v);
 wire ax_overflow=c_want?c_of:q_want?wide_q_addr[32]:p_want?wide_p_addr[32]:1'b0;
 r4_issuer_a2 #(.E1(1),.TK(64)) issuer (
   .clk,.rst_n,.halt,.want_r(1'b0),.want_w(1'b0),.ra(32'd0),.wa(32'd0),.wd(32'd0),
   .take_r(),.take_w(),.read_ok(),.write_ok(),.fault(),.fault_write(),.fault_addr(matched_err_addr),.quiet(),
   .req(d_req),.write(d_wr),.addr(d_addr),.data(d_wdata),.ready(d_ready),.rv(rsp_v),.err(rsp_err),
   .a(aa),.end_a(aa+32'd448),.b(bb),.end_b(bb+32'd448),.c(cc),.end_c(cc+32'd1024),
   .m(16'd16),.n(16'd16),.k(16'd28),.reader_b(1'b0),.in_panel(8'd0),.in_chunk(8'd0),
   .write_panel(8'd0),.ra_overflow(1'b0),.wa_overflow(1'b0),.rv_ambiguous(rsp_ambiguous),
   .dma_held(held),.dma_debt(debt),.dma_quiet_next(quiet_next),.dma_orphan(orphan),.dma_agu_bad(agu_bad),
   .dma_diag_valid(),.dma_diag_write(),.dma_diag_accepted(),.dma_diag_addr(),.dma_diag_panel(),.dma_diag_chunk(),
   .rq_mode(1'b1),.base_p(pp),.end_p(pp+32'd192),.base_q(qq),.end_q(qq+32'd256),
   .ax_valid(any_offer),.ax_overflow,.ax_tag_ok(address_ok),.ax_kind(candidate.kind),
   .ax_addr(candidate.addr),.ax_data(candidate.wd),.ax_epoch(epoch),.ax_panel(8'(candidate.panel)),
   .ax_seq(candidate.seq),.ax_take(first_offer),
   .req_kind(d_kind),.req_epoch(d_epoch),.req_panel(req_panel8),.req_seq(d_seq),
   .ret_kind,.ret_epoch,.ret_panel(ret_panel8),.ret_seq,.ret_addr,.ax_match(matched),.ax_ok(match_ok)
 );
 always @* begin
   owner='0;
   owner.kind=ret_kind; owner.e=ret_epoch; owner.panel=ret_panel8[2:0];
   owner.seq=ret_seq;owner.addr=ret_addr;
 end
""")
start=src.index(" assign d_req=rst_n&&(held||first_offer);")
stop=src.index(" wire p_transport_ok=",start)
src=src[:start]+""" assign d_panel=req_panel8[2:0];
 assign d_mask=d_wr?4'hf:4'h0;
 assign held_o=held;assign debt_o=debt;
"""+src[stop:]
start=src.index(" wire stream_bad=")
stop=src.index(" assign fatal_edge=",start)
src=src[:start]+""" wire [1:0] meta_choice;
 a2_priority selector(
  .rq_mode(1'b1),.matched_rsp(matched),.data_fault(rsp_err),.fault_write(owner.kind==C||owner.kind==Q),
  .native_err(ext_fatal),.native_code(4'd0),.meta_bad(c_bad||logical_fork_excess||legacy_meta_fault),
  .wrong_done(native_done&&!expect_done),.orphan,.dma_agu_bad(agu_bad||owner_bad),
  .timeout_event(watchdog_fault),.p_invalid(p_sem_bad),.q_invalid(u_fault),
  .fault_code(cur_error),.meta_source(meta_choice)
 );
"""+src[stop:]
change("                   !q_pending&&quiet_next;", "                   !q_pending&&!raw_v&&!d_req&&!held&&!debt;")
change("state<=IDLE;aa<=0;bb<=0;cc<=0;pp<=0;qq<=0;epoch<=0;ext_priority<=0;",
       "state<=IDLE;aa<=0;bb<=0;cc<=0;pp<=0;qq<=0;epoch<=0;")
change("done_seen<=0;expect_done<=0;fatal_code<=0;\n   budget",
       "done_seen<=0;expect_done<=0;fatal_code<=0;fatal_addr<=0;fatal_kind<=0;fatal_meta<=0;\n   budget")
change("   held<=0;debt<=0;owner<='0;\n","")
change("   held<=d_req&&!d_ready;\n   debt<=(debt&&!matched)||rq_accept;\n   if(first_offer)owner<=candidate;\n","")
change("state<=PENDING;aa<=ai;bb<=bi;cc<=ci;pp<=pi;qq<=qi;epoch<=epoch_i;ext_priority<=ext_priority_i;",
       "state<=PENDING;aa<=ai;bb<=bi;cc<=ci;pp<=pi;qq<=qi;epoch<=epoch_i;")
change("    done_seen<=0;expect_done<=0;fatal_code<=0;budget<=0;",
       "    done_seen<=0;expect_done<=0;fatal_code<=0;fatal_addr<=0;fatal_kind<=0;fatal_meta<=0;budget<=0;")
change("    if(fatal_edge) begin state<=quiet_next?HALT:DRAIN;fatal_code<=cur_error;end",
"""    if(fatal_edge) begin
     state<=quiet_next?HALT:DRAIN;
     fatal_code<=cur_error;
     fatal_addr<=(cur_error==8'h10||cur_error==8'h11)?matched_err_addr:32'd0;
     fatal_kind<=(cur_error==8'h10||cur_error==8'h11)?ret_kind:3'd7;
     fatal_meta<=meta_choice;
    end""")
assert "protected_probe" not in src and "ext_priority" not in src and "rq_accept" not in src
Path("tb/a2_transport.sv").write_text(src)
