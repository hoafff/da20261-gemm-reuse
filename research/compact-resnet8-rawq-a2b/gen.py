from pathlib import Path

old = Path("inputs/src/r4_control.sv").read_text()
changes = [
("module r4_control #(", "module r4_control_a2b #("),
("    input logic [7:0] native_panel, native_chunk\n", """    input logic [7:0] native_panel, native_chunk,
    // Test-only sideband. Never exposed in APB register decoding.
    input logic rq_requested,
    input logic [31:0] rq_p_i,rq_q_i,
    input logic [7:0] rq_epoch_i,
    input logic rq_peer_ready,
    input logic [2:0] rq_ret_kind,
    input logic [7:0] rq_ret_epoch,rq_ret_panel,rq_ret_seq,
    input logic [31:0] rq_ret_addr,
    output logic rq_active,
    output logic [31:0] rq_p,rq_p_end,rq_q,rq_q_end,
    output logic [7:0] rq_epoch,
    output logic [6:0] rq_q_committed,
    output logic rq_q_ack
"""),
("    logic [7:0] config_error;\n", """    wire [32:0] rq_p_hi = {1'b0,rq_p_i}+33'd192;
    wire [32:0] rq_q_hi = {1'b0,rq_q_i}+33'd256;
    function automatic logic rq_disjoint(input logic [31:0] x,y,input logic [32:0] xh,yh);
        rq_disjoint = xh<={1'b0,y} || yh<={1'b0,x};
    endfunction
    wire rq_alias_p = !rq_disjoint(rq_p_i,cfg[3],rq_p_hi,hi_a) ||
        !rq_disjoint(rq_p_i,cfg[4],rq_p_hi,hi_b) || !rq_disjoint(rq_p_i,cfg[5],rq_p_hi,hi_c);
    wire rq_alias_q = !rq_disjoint(rq_q_i,cfg[3],rq_q_hi,hi_a) ||
        !rq_disjoint(rq_q_i,cfg[4],rq_q_hi,hi_b) || !rq_disjoint(rq_q_i,cfg[5],rq_q_hi,hi_c) ||
        !rq_disjoint(rq_q_i,rq_p_i,rq_q_hi,rq_p_hi);

    logic [7:0] config_error;
"""),
("        end else if (cfg[6]!=0 && cfg[6]<4096)\n", """        end else if (rq_requested && (cfg[0]!=16 || cfg[1]!=16 || cfg[2]!=28))
            config_error = 1;
        else if (rq_requested && |{rq_p_i[2:0],rq_q_i[2:0]}) begin
            config_error = 2;
            config_addr = |rq_p_i[2:0] ? rq_p_i : rq_q_i;
        end else if (rq_requested && (cfg[3]<32'h1000 || cfg[4]<32'h1000 || cfg[5]<32'h1000 ||
                     rq_p_i<32'h1000 || rq_q_i<32'h1000 || rq_p_hi>33'h4000 || rq_q_hi>33'h4000)) begin
            config_error = 3;
            config_addr = cfg[3]<32'h1000 ? cfg[3] : cfg[4]<32'h1000 ? cfg[4] : cfg[5]<32'h1000 ? cfg[5] :
                          rq_p_i<32'h1000 || rq_p_hi>33'h4000 ? rq_p_i : rq_q_i;
        end else if (rq_requested && (rq_alias_p || rq_alias_q)) begin
            config_error = 4;
            config_addr = rq_alias_p ? rq_p_i : rq_q_i;
        end
        else if (cfg[6]!=0 && cfg[6]<4096)
"""),
("    wire valid_last_output  ", "    wire valid_last_output  "), # removed below; shared words stay untouched
("    wire valid_last_output = ", """    wire rq_q_ok_before_fault = rq_active && matched_rsp && !data_fault && rq_ret_kind==3'd4;
    wire [32:0] rq_expected_q = {1'b0,rq_q} + 33'(16*(8*rq_q_committed[5]+
         (rq_q_committed[3:0]>>1))) + 33'(8*rq_q_committed[4]) + 33'(4*rq_q_committed[0]);
    wire rq_bad_q_return = rq_q_ok_before_fault &&
        (rq_q_committed>=64 || !dma_diag_write || rq_ret_epoch!=rq_epoch ||
         rq_ret_panel!={6'b0,rq_q_committed[5:4]} || rq_ret_seq!={4'b0,rq_q_committed[3:0]} ||
         rq_expected_q!={1'b0,rq_ret_addr});
    wire rq_q_good = live && rq_q_ok_before_fault && !rq_bad_q_return && !fatal_edge;
    assign rq_q_ack = rq_q_good && rq_q_committed[3:0]==15;
    wire valid_last_output = """),
("else if (meta_bad || wrong_done)       fault_code", "else if (meta_bad || wrong_done || rq_bad_q_return) fault_code"),
("""    assign complete = live && !fatal_edge && done_seen && !core_busy && cmd_ready
                      && (panels_now == total || final_commit) && reader_end && !input_offer
                      && !cmd && !outfire && (!slot_full || final_commit) && dma_quiet_next;
""", """    wire raw_complete = live && !fatal_edge && done_seen && !core_busy && cmd_ready
                      && (panels_now == total || final_commit) && reader_end && !input_offer
                      && !cmd && !outfire && (!slot_full || final_commit) && dma_quiet_next;
    assign complete = raw_complete && (!rq_active ||
        (panels_now == total && !slot_full && rq_q_committed == 64 && rq_peer_ready &&
         !dma_held && !dma_debt && !dreq));
"""),
("            state <= IDLE;\n", """            rq_active <= 0; rq_p <= 0; rq_p_end <= 0; rq_q <= 0; rq_q_end <= 0;
            rq_epoch <= 0; rq_q_committed <= 0;
            state <= IDLE;
"""),
("            if (launch) begin\n", """            if (rq_q_good) rq_q_committed <= rq_q_committed + 1'b1;
            if (launch) begin
                rq_active <= rq_requested;
                rq_p <= rq_requested ? rq_p_i : 0; rq_p_end <= rq_requested ? rq_p_hi[31:0] : 0;
                rq_q <= rq_requested ? rq_q_i : 0; rq_q_end <= rq_requested ? rq_q_hi[31:0] : 0;
                rq_epoch <= rq_requested ? rq_epoch_i : 0;
                rq_q_committed <= 0;
"""),
]
changes.pop(4)
new = old
for before, after in changes:
    assert new.count(before) == 1, before
    new = new.replace(before, after)
# Reverse exact change anchors and verify complete RTL byte identity before staging.
check = new
for before, after in reversed(changes):
    assert check.count(after) == 1, after
    check = check.replace(after, before)
assert check.encode() == Path("inputs/src/r4_control.sv").read_bytes()
Path("r4_control_a2b.sv").write_text(new)
