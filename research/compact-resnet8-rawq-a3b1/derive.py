"""Two narrow scratch-only adaptations: real CPU-debt/reset ports then aperture splice."""
from hashlib import sha256
from pathlib import Path
expected={
 "src/a3a_top.sv":"fc17c83eed3e93113edd62b528516313e7a3823d8a5f3ce8b2ef934c8f8aecbb",
 "capsule.sv":"7da58f50962a5b4684beeb4fb22cda24e19a5b286b26495957f2efc482af7d5d",
}
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
for n,h in expected.items():
    assert sha256(Path(n).read_bytes()).hexdigest()==h
body=Path("src/a3a_top.sv").read_text()
body=replace(body,"module a3a_top (","module a3b1_datapath (")
body=replace(body," input logic clk,sys_rst_n,sel,enable,wr,"," input logic clk,rst_n,cpu_debt,sel,enable,wr,")
body=replace(body," output logic cr,crv,ce,fr,frv,fe,output logic[31:0] cdata,fdata\n",
""" output logic cr,crv,ce,fr,frv,fe,output logic[31:0] cdata,fdata,
 output wire job_launch,job_complete,job_lock,job_halt,
 output wire active_rq,output wire[31:0] snap_p,snap_p_end,snap_q,snap_q_end,
 output wire[7:0] snap_epoch,output wire[6:0] committed_q
""")
old_sync=body.split("    (* async_reg",1)[1].split(" localparam [2:0]",1)[0]
old_sync="    (* async_reg"+old_sync
assert "rst_sync <= 1'b0;" in old_sync and old_sync.count("always_ff")==1
body=replace(body,old_sync,"")
body=replace(body," wire cpu_debt=rst_n&&(cv||crv);\n","")
body=replace(body," wire start_streams=cmd&&cmd_ready&&!halt&&!fatal_edge;",
""" assign job_launch=launch;
 assign job_complete=complete;
 assign job_lock=lock;
 assign job_halt=halt;
 assign active_rq=rq_active;
 assign snap_p=rq_p;
 assign snap_p_end=rq_p_end;
 assign snap_q=rq_q;
 assign snap_q_end=rq_q_end;
 assign snap_epoch=rq_epoch;
 assign committed_q=rq_q_committed;
 wire start_streams=cmd&&cmd_ready&&!halt&&!fatal_edge;""")
Path("a3b1_datapath.sv").write_text(body)
raw=Path("capsule.sv").read_text()
head,tail=raw.split(" // The precise A2b controller, unmodified.",1)
head=replace(head,"module capsule #(parameter bit RQ_MMIO=0)(input logic clk,sys_rst_n, output bit finished);",
                  "module a3b1_soc #(parameter bit RQ_MMIO=0)(input logic clk,sys_rst_n);")
head=replace(head," wire [31:0] a,b,c,end_a,end_b,end_c;","") if " wire [31:0] a,b,c,end_a,end_b,end_c;" in head else head
head=replace(head," wire stage_policy=!lock&&ctl.pending==0;"," wire stage_policy=!lock&&livecore.ctl.pending==0;")
head=replace(head," 12'h018:rdata={8'd0,cap_epoch,3'd0,rq_active,vq,vp,halt,1'b0,lock,q_count};",
                  " 12'h018:rdata={8'd0,cap_epoch,3'd0,rq_active,vq,vp,halt,q_valid,lock,q_count};")
head=replace(head," logic vp,vq;"," logic vp,vq;\n logic q_valid;")
head=replace(head,"   if(!rst_n)begin staged_p<=0;staged_q<=0;vp<=0;vq<=0;end",
                  "   if(!rst_n)begin staged_p<=0;staged_q<=0;vp<=0;vq<=0;q_valid<=0;end")
head=replace(head,"     if(launch)begin vp<=0;vq<=0;end",
                  "     if(launch)begin vp<=0;vq<=0;q_valid<=0;end\n     else if(complete && rq_active)q_valid<=1;")
# Preserve actual capsule CPU/IF/P0/bridge connections byte-for-byte.
Path("a3b1_soc.sv").write_text(head+"""
 wire [31:0] route_addr=start_cand?32'h40001018:paddr;
 a3b1_datapath livecore(
   .clk,.rst_n,.cpu_debt,.sel(psel&&(old_dev||start_cand)),.enable(pen),.wr(pwrite),
   .addr(route_addr),.wd(start_cand?32'd1:pwd),.strb(pstrb),
   .rd(reg_data),.ready(reg_ready),.err(reg_err),.irq,
   .rq_requested(start_cand),.rq_p_i(staged_p),.rq_q_i(staged_q),.rq_epoch_i(8'd1),
   .cv(c_valid),.cw(c_write),.fv,.ca(c_addr),.cd(c_wd),.fa,.cm(c_strb),
   .cr(c_ready),.crv(c_rv),.ce(c_err),.fr,.frv,.fe,.cdata(c_rd),.fdata(frdata),
   .job_launch(launch),.job_complete(complete),.job_lock(lock),.job_halt(halt),
   .active_rq(rq_active),.snap_p(cap_p),.snap_p_end(cap_p_end),.snap_q(cap_q),.snap_q_end(cap_q_end),
   .snap_epoch(cap_epoch),.committed_q(q_count)
 );
endmodule
""")
