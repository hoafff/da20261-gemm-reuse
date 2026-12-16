"""Build integration monitor from exact A3a old-owner/native monitor plus actual CPU/APB seam audit."""
from pathlib import Path
import hashlib
base=Path("a3a_tb.basis.sv").read_bytes()
assert hashlib.sha256(base).hexdigest()=="aa6ab7c35a67e96403fcf5e8edfa881ec60b1e900e5b0630ba7e5173c0df3017"
text=base.decode()
begin=text.index(" logic[31:0] seed")
end=text.index(" task low;",begin)
native=text[begin:end]
native=native.replace("dut.","soc.livecore.")
native=native.replace("if(!sel||!enable||addr!=32'h40001018||soc.livecore.lock||!rq_requested||soc.livecore.rq_active)",
 """if(!soc.psel||!soc.pen||soc.paddr!=32'h40002014||soc.livecore.lock||!soc.start_cand||
      !soc.start_route||soc.livecore.rq_active||soc.cpu_debt||soc.fv||
      soc.staged_p!==32'h3400||soc.staged_q!==32'h3800||!soc.vp||!soc.vq||n_marker!=1)""")
native=native.replace('$display("A3_LAUNCH %0d %08h",rise,addr);','$display("A3_LAUNCH %0d %08h",rise,soc.paddr);')
native=native.replace("    prior_hold=soc.livecore.dreq&&!soc.livecore.dready;prev_payload=payload;",
"""    if(soc.livecore.dreq&&!soc.livecore.dready&&soc.livecore.fab.cpu_access&&soc.c_addr==32'h3ffc) begin
      physical_contenders++;
      $display("B1_HELD %0d %0d %08h %08h",rise,soc.livecore.req_kind,soc.livecore.daddr,soc.c_addr);
    end
    prior_hold=soc.livecore.dreq&&!soc.livecore.dready;prev_payload=payload;""")
for anchor in ("32'h40002014","B1_HELD","A3_CACHE","A3_NATIVE_DONE","A3_COMPLETE"):
    assert anchor in native
suffix=Path("tb_suffix.sv.txt").read_text()
preamble="""`timescale 1ns/1ps
module a3b1_tb;
 localparam [2:0] A=0,B=1,C=2,P=3,Q=4;
 localparam [31:0] AA=32'h1c00,BB=32'h2800,CC=32'h2000,PP=32'h3400,QQ=32'h3800;
 logic clk=0;always #6 clk=~clk;
 logic sys_rst_n=0;
 a3b1_soc #(.RQ_MMIO(1)) soc(.clk,.sys_rst_n);
 int n_marker=0,physical_contenders=0;
"""
Path("a3b1_tb.sv").write_text(preamble+native+suffix)
