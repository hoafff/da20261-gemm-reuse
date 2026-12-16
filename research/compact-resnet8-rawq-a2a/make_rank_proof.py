"""Build structural selector and local commit theorem from exact A2a and production clauses."""
from pathlib import Path
import re
ctrl=Path("src/r4_control.sv").read_text()
source=Path("tb/a2_transport.sv").read_text()
writer=Path("src/r4_writer.sv").read_text()
legacy=ctrl.split("    logic [7:0] fault_code;\n",1)[1].split("    assign fatal_edge",1)[0]
assert legacy.count("fault_code =")==6
legacy=legacy.replace("always_comb","always @*")
top="""module proof_rank(
input rq_mode, matched_rsp,data_fault,fault_write,native_err,
input [3:0] native_code,
input meta_bad,wrong_done,orphan,dma_agu_bad,timeout_event,p_invalid,q_invalid,
output ok, mutation_detected, precut_off
);
localparam [7:0] MEM_READ=8'h10,MEM_WRITE=8'h11,NATIVE=8'h12,STREAM_META=8'h13,INTERNAL=8'h14,TIMEOUT=8'h15;
reg [7:0] fault_code;
"""+legacy+"""
wire [7:0] a2,wrong;
wire [1:0] ms;
a2_priority actual(.rq_mode,.matched_rsp,.data_fault,.fault_write,.native_err,.native_code,.meta_bad,.wrong_done,.orphan,
 .dma_agu_bad,.timeout_event,.p_invalid,.q_invalid,.fault_code(a2),.meta_source(ms));
wire mem=matched_rsp&&data_fault;
wire n=native_err||native_code>=4;
wire md=meta_bad||wrong_done;
wire p=rq_mode&&p_invalid;
wire q=rq_mode&&q_invalid;
wire ow=orphan||dma_agu_bad;
reg [7:0] ref1;
reg [1:0] msref;
always @* begin
 msref=0;
 casez({mem,n,md,p,q,ow,timeout_event})
  7'b1??????: ref1=8'h10|{7'd0,fault_write};
  7'b01?????: ref1=8'h12;
  7'b001????: begin ref1=8'h13;msref=1;end
  7'b0001???: begin ref1=8'h13;msref=2;end
  7'b00001??: begin ref1=8'h13;msref=3;end
  7'b000001?: ref1=8'h14;
  7'b0000001: ref1=8'h15;
  default: ref1=0;
 endcase
end
assign precut_off=rq_mode||(a2==fault_code);
assign ok=(a2==ref1)&&(ms==msref)&&precut_off;
assign wrong=n?8'h12:a2;
assign mutation_detected=(n&&mem&&wrong!=ref1);
endmodule
"""
Path("tb/rank_formal.sv").write_text(top)
names=["writer_mem_ok","p_transport_ok","q_transport_ok","fatal_edge","c_ok","p_ok","q_ok","q_ack","complete_cond"]
clauses=[]
for var in names:
 matches=re.findall(rf"(?m)^ [ \t]*(?:assign |wire ){var}\s*=.*?;",source,re.S)
 assert len(matches)==1,(var,matches)
 clause=matches[0].replace("owner.kind","old_kind")
 if var in ("fatal_edge","c_ok","p_ok","q_ok","q_ack"):
  clause=clause.replace("assign ","wire ",1)
 clauses.append(clause)

raw=[]
for var in ("retire","good_ack"):
 hit=re.findall(rf"(?m)^ [ \t]*wire {var}\s*=.*?;",writer,re.S)
 assert len(hit)==1
 raw.append(hit[0].replace("write_ok","writer_mem_ok"))
top="""module proof_join(
 input [2:0] old_kind,input match_ok,live,measuring,
 input [7:0] cur_error,
 input done_seen,reader_end,
 input [8:0] raw_count,c_count,
 input [6:0] q_count,p_count,
 input raw_slot,u_out_v,u_active,u_busy,p_pending,q_pending,raw_v,d_req,held,debt,
 input halt,slot_full,pending,
 input [7:0] write_panel, input [4:0] committed, input [5:0] write_q, input [6:0] ack_words,
 input held_panel_end,
 output okay,mutkind,mutfatal,reachable_q,reachable_c
);
localparam [2:0] C=2,P=3,Q=4;
"""+ "\n".join(clauses+raw)+"""
wire c_panel_ack=good_ack&&held_panel_end;
wire complete_min=live&&cur_error==0&&done_seen&&reader_end&&raw_count==256&&c_count==256&&q_count==64&&p_count==96&&!d_req&&!held&&!debt;
assign okay= (!(c_ok&&q_ok))&&(!(c_panel_ack&&q_ack))&&
 (!fatal_edge||!(c_ok||p_ok||q_ok||c_panel_ack||q_ack||complete_cond))&&
 (!(complete_cond&&measuring)||complete_min)&&
 (!(q_ack)||match_ok&&old_kind==Q)&&(!(c_panel_ack)||match_ok&&old_kind==C);
assign mutkind=c_panel_ack&&c_ok&&q_count[3:0]==15;
assign mutfatal=fatal_edge&&q_transport_ok&&live&&q_count[3:0]==15;
assign reachable_q=q_ack;
assign reachable_c=c_panel_ack;
endmodule
"""
Path("tb/join_formal.sv").write_text(top)
