from pathlib import Path
import hashlib
a=Path('a0.sv').read_text()
# Exact source extraction of issuer combinational E1/debt/held equations.
parts=[
 " wire matched = rst_n&&rsp_v&&debt&&!rsp_ambiguous;",
 " assign orphan=rst_n&&(rsp_ambiguous||(rsp_v&&!debt));",
 " assign match_ok=matched&&!rsp_err;",
 " wire examine=live&&!held&&!orphan&&(!debt||match_ok)&&(c_want||q_want||p_want||ab_v);",
 " assign first_offer=examine&&address_ok;",
 " assign d_req=rst_n&&(held||first_offer);",
 " assign quiet_next=!d_req&&(!debt||matched);",
 " wire rq_accept=d_req&&d_ready;",
 "   held<=0;debt<=0;owner<='0;",
 "   held<=d_req&&!d_ready;",
 "   debt<=(debt&&!matched)||rq_accept;",
 "   if(first_offer)owner<=candidate;",
]
for s in parts: assert a.count(s)==1, s
q="""module e1check(
 input wire clk,rst_n,live,rsp_v,rsp_err,rsp_ambiguous,d_ready,c_want,q_want,p_want,ab_v,address_ok,
 input wire [85:0] candidate, output wire invariant,safety,hold_same,reset_safe
);
 reg held,debt;
 reg [85:0] owner;
 wire orphan,match_ok,first_offer,d_req,quiet_next;
"""+'\n'.join(parts[:8])+"""
 // Sampled edge version of the exact reset and next-state assignments.
 always @(posedge clk) begin
  if(!rst_n) begin
"""+parts[8]+"""
  end else begin
"""+'\n'.join(parts[9:])+"""
  end
 end
 reg prev_blocked;
 reg [85:0] prev_record;
 wire [85:0] visible=held?owner:candidate;
 always @(posedge clk) begin
  if(!rst_n)prev_blocked<=0;
  else begin prev_blocked<=d_req&&!d_ready;prev_record<=visible;end
 end
 assign invariant=!(held&&debt);
 assign hold_same=!rst_n||!prev_blocked||(d_req&&held&&visible==prev_record);
 assign reset_safe=!held&&!debt&&(owner==0);
 assign safety=(!first_offer||!orphan)&&
   (!(rst_n&&debt&&rsp_v&&rsp_err)||!first_offer)&&
   (!orphan||!matched)&&
   (!(rq_accept&&debt)||match_ok)&&
   (!matched||debt)&&
   (!rst_n? !d_req: (d_req==(held||first_offer)));
endmodule
"""
assert len(q)>100
Path('e1-cut.sv').write_text(q)
assert q.count('if(first_offer)owner<=candidate;')==1
Path('e1-mut.sv').write_text(q.replace('if(first_offer)owner<=candidate;','if(first_offer||held)owner<=candidate;'))
print("A0 source SHA",hashlib.sha256(a.encode()).hexdigest())
