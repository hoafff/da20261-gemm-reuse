#!/usr/bin/env python3
"""Derive bounded runners from the exact previous two studies. No baseline edits."""
import hashlib,re,sys
from pathlib import Path
H=Path(__file__).resolve().parent
P=H.parent/'compact-samegroup-ab-pilot-v1'
M=H.parent/'compact-samegroup-ab-core-map-v1'
C='295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897'
D='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
def sha(b):return hashlib.sha256(b).hexdigest()
def original(d,n,digest=None):
    b=(d/n).read_bytes()
    if digest:assert sha(b)==digest,(n,sha(b))
    print(n,sha(b),flush=True)
    return b.decode()
def edit(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
def put(n,s):
    with (H/n).open('x') as f:f.write(s)
orig=original(P,'r4_core_candidate.sv',C)
original(H,'r4_core_candidate.sv',D)
put('r4_core_previous.sv',edit(orig,'module r4_core #','module r4_core_previous #'))
s=original(P,'tb_native.sv','495926ec68659e016a39a765c36a2ab6d13c82d885772b8af28927446f2629cc')
s=edit(s,'  localparam bit OVER=', '''  logic old_cmd_ready,old_ir,old_ov,old_olast,old_done,old_busy,old_error,old_ram_re,old_ram_we,old_tag_valid;
  logic [31:0] old_od;
  logic [3:0] old_keep,old_code;
  logic [7:0] old_panel,old_chunk;
  integer paired_edges=0, paired_reset_edges=0, paired_reads=0, paired_writes=0, paired_issues=0;
  r4_core_previous #(.A_ONLY(TEST_A_ONLY),.RETAIN_A(TEST_A_ONLY),.SAMEGROUP_AB(TEST_OVERLAP)) older (
    .clk(clk),.rst_n(rst_n),.cmd_valid(cmd_valid),.cmd_ready(old_cmd_ready),.m(m),.n(n),.k(k),
    .iv(iv),.ir(old_ir),.idata(idata),.ikeep(ikeep),.ilast(ilast),.ov(old_ov),.ordy(ordy),
    .od(old_od),.okeep(old_keep),.olast(old_olast),.done(old_done),.busy(old_busy),.error(old_error),
    .error_code(old_code),.ram_re(old_ram_re),.ram_we(old_ram_we),.native_tag_valid(old_tag_valid),
    .native_panel(old_panel),.native_chunk(old_chunk));
  // Both cores have their own real 1RW model with input writes. Compare RAM
  // traffic and valid read responses, not arbitrary power-on or idle payload.
  always @(posedge clk) begin
    if ({cmd_ready,ir,ov,done,busy,error,error_code,ram_re,ram_we,native_tag_valid}
      !== {old_cmd_ready,old_ir,old_ov,old_done,old_busy,old_error,old_code,old_ram_re,old_ram_we,old_tag_valid})
      $fatal(1,"C/D public controls");
    if (rst_n) begin
      paired_edges++;
      if ({dut.state,dut.a_started,dut.slab_valid,dut.ab_group,dut.ab_join,dut.issue_fire,dut.commit_fire}
        !== {older.state,older.a_started,older.slab_valid,older.ab_group,older.ab_join,older.issue_fire,older.commit_fire})
        $fatal(1,"C/D reachable state or scheduler");
      if (ov && {od,okeep,olast}!=={old_od,old_keep,old_olast})
        $fatal(1,"C/D native output");
      if (native_tag_valid && {native_panel,native_chunk}!=={old_panel,old_chunk})
        $fatal(1,"C/D valid result tag");
      if ((ram_re || ram_we) && dut.operand_addr!==older.operand_addr)
        $fatal(1,"C/D qualified SRAM address");
      if (ram_we) begin
        paired_writes++;
        if (dut.fd[35:0]!==older.fd[35:0]) $fatal(1,"C/D SRAM wdata/mask");
      end
      if (dut.response_valid!==older.response_valid) $fatal(1,"C/D SRAM return valid");
      if (dut.response_valid) begin
        paired_reads++;
        if ({dut.response_index,dut.response_tag,dut.ram_q}!==
            {older.response_index,older.response_tag,older.ram_q}) $fatal(1,"C/D SRAM return data/tag");
      end
      if (dut.issue_fire || dut.commit_fire) paired_issues++;
    end else begin
      paired_reset_edges++;
      if ({dut.a_started,older.a_started,dut.ab_group_q}!==3'b000)
        $fatal(1,"C/D no history after reset");
    end
  end
  localparam bit OVER=''')
s=edit(s,'    $finish;','''    $display("PAIRED_NATIVE edges=%0d reset_edges=%0d rd=%0d wr=%0d issue_commit=%0d",
      paired_edges,paired_reset_edges,paired_reads,paired_writes,paired_issues);
    $finish;''')
put('tb_native.sv',s)
s=original(P,'native.sh','c64b9703aecfff20b779be1a142d08ce63d74625c483edb3452c9083fd943e54')
s=edit(s,C,D)
s=edit(s,'"$here/tb_native.sv"','"$here/r4_core_previous.sv" "$here/tb_native.sv"')
s=edit(s,'^(SCALAR_PASS|NATIVE_PASS)','^(SCALAR_PASS|NATIVE_PASS|PAIRED_NATIVE)')
put('native.sh',s)
# R2 publication gets the BASE manifest blob guard too.
s=original(P,'integrated.py','1f5854d4420d00339dd107aab304701ee0b7f5b9fb2183e1cc1d8fae69d9a977')
s=edit(s,C,D)
put('integrated.py',s)
put('phase.svh',original(P,'phase.svh','07583d9a70a5d3703c211b88bc06014f2d200705602b83f0da10d28809eeeefc'))
put('verify_integrated.py',original(P,'verify_integrated.py','14b2791afb090e5de5ba85570892a048b70e573e4016159199ba503072da2c64'))
for n,x in [('map-template.ys','b4cde38eda579e9bc643e7c6f6c5c7b7d01e9f93f4e6cc207334dfded41115ca'),
            ('screen.tcl','5a57df69c1057d53e8fe210d9d7ac87bf5759266a408e819f8d7711893625aba'),
            ('census.tcl','1b669040ddaad124905ebe3cae51616de9115063db707a8f8e2763087966f119')]:
    put(n,original(M,n,x))
s=original(M,'map.py','fcd2eee0dccf7358db20b950888c641916149653026a86863430c1d2e97030e9')
s=edit(s,C,D)
s=edit(s,"(('reference',None),('serial',0),('overlap',1))","(('history',1),)")
s=s.split('rows=[json.loads')[0]
put('map.py',s)
s=original(M,'screen.sh','7a90707f3fd7b5be949adca97ff2e0c8df9add74f0ba3c9f5ecd74666c243fd1')
put('screen.sh',edit(s,'for arm in reference serial overlap; do','for arm in history; do'))
