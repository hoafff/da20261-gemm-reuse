`timescale 1ns / 1ps

// Two consecutive, fully tagged fetch words. The return bypass uses the tag
// of the previous handshake, including for synthetic (permission/range) errors.
module stage_if #(
    parameter DATA_WIDTH = 32,
    parameter ADDR_WIDTH = 32
)(
    input  wire                  i_clk, i_rst_n, i_stall,
    input  wire                  i_flush,       // permission change at this edge
    input  wire [ADDR_WIDTH-1:0] i_restart_pc,  // oldest younger instruction
    input  wire                  i_csr_pc_sel,
    input  wire [ADDR_WIDTH-1:0] i_csr_pc,
    input  wire                  i_jalr_en,
    input  wire [ADDR_WIDTH-1:0] i_jalr_target,
    input  wire                  i_branch_mispredict,
    input  wire [ADDR_WIDTH-1:0] i_branch_recovery_target,

    output wire                  fetch_req_valid,
    output wire [ADDR_WIDTH-1:0] fetch_req_addr,
    input  wire                  fetch_req_ready,
    input  wire                  fetch_rsp_valid, fetch_rsp_error,
    input  wire [DATA_WIDTH-1:0] fetch_rsp_data,

    output wire [ADDR_WIDTH-1:0] o_pc, o_pc_plus_4,
    output wire [DATA_WIDTH-1:0] o_instr,
    output wire                  o_pred_taken, o_valid
);
    `include "riscv_core_defines.vh"

    reg [ADDR_WIDTH-1:0] pc, next_lookup, return_addr;
    reg return_pending;
    reg [1:0] word_valid, word_error;
    reg [ADDR_WIDTH-1:0] word_addr [0:1];
    reg [DATA_WIDTH-1:0] word_data [0:1];

    wire [ADDR_WIDTH-1:0] head = {pc[ADDR_WIDTH-1:2], 2'b00};
    wire [ADDR_WIDTH-1:0] following = head + 4;
    wire h = head[2], s = following[2];
    wire reply = return_pending && fetch_rsp_valid;
    wire bypass_head = reply && return_addr == head;
    wire bypass_second = reply && return_addr == following;
    wire have_head = bypass_head || (word_valid[h] && word_addr[h] == head);
    wire have_second = bypass_second || (word_valid[s] && word_addr[s] == following);
    wire [31:0] first_word = bypass_head ? fetch_rsp_data : word_data[h];
    wire [31:0] second_word = bypass_second ? fetch_rsp_data : word_data[s];
    wire first_error = bypass_head ? fetch_rsp_error : word_error[h];
    wire second_error = bypass_second ? fetch_rsp_error : word_error[s];

    wire [15:0] halfword = pc[1] ? first_word[31:16] : first_word[15:0];
    wire compressed = halfword[1:0] != 2'b11;
    wire split = pc[1] && !compressed;
    wire [31:0] expanded;
    wire illegal_rvc;
    rvc_decompressor u_rvc_dec(.i_c_instr(halfword), .o_decomp_instr(expanded),
                               .o_illegal_instr(illegal_rvc));

    // Decode the fault token *after* decompression. The ordinary illegal
    // opcode takes the in-order MEM/WB exception path with the original PC.
    wire assembled = have_head && (first_error || !split || have_second);
    wire illegal = first_error || (split && second_error) || (compressed && illegal_rvc);
    wire [31:0] raw = split ? {second_word[15:0], halfword} : first_word;
    assign o_instr = illegal ? 32'hffffffff : compressed ? expanded : raw;
    assign o_pc = pc;
    assign o_pc_plus_4 = pc + ((compressed && !first_error) ? 2 : 4);

    wire recovery = i_csr_pc_sel || i_flush || i_jalr_en || i_branch_mispredict;
    assign o_valid = i_rst_n && assembled && !recovery;
    wire consume = o_valid && !i_stall;

    // Keep early JAL and the upstream backward-taken branch policy. A
    // prediction only changes the stream when IF/ID actually takes the opcode.
    wire jal = o_instr[`OPCODE_FIELD] == OP_JAL;
    wire [31:0] j_imm = {{12{o_instr[31]}}, o_instr[19:12], o_instr[20], o_instr[30:21], 1'b0};
    wire [31:0] b_imm = {{20{o_instr[31]}}, o_instr[7], o_instr[30:25], o_instr[11:8], 1'b0};
    assign o_pred_taken = o_valid && o_instr[`OPCODE_FIELD] == OP_BRANCH && b_imm[31];
    wire redirect = recovery || (consume && (jal || o_pred_taken));
    wire [ADDR_WIDTH-1:0] target = i_csr_pc_sel ? i_csr_pc :
                                   i_flush ? i_restart_pc :
                                   i_jalr_en ? {i_jalr_target[ADDR_WIDTH-1:1], 1'b0} :
                                   i_branch_mispredict ? i_branch_recovery_target :
                                   pc + (jal ? j_imm : b_imm);
    wire [ADDR_WIDTH-1:0] target_word = {target[ADDR_WIDTH-1:2], 2'b00};

    // Only issue for a slot in the current two-word window. On redirect both
    // slots are available. A permission edge still sees OLD fabric rights, so
    // postpone its first lookup until the new map is effective.
    assign fetch_req_addr = redirect ? target_word : next_lookup;
    assign fetch_req_valid = i_rst_n && !i_flush &&
                             (redirect || next_lookup == head || next_lookup == following);
    wire accepted = fetch_req_valid && fetch_req_ready;

    // Data and address have no reset load. Only valid/error bits describe
    // live tokens. This also leaves the payload flops with ordinary enables.
    always @(posedge i_clk) begin
        if (i_rst_n && !redirect && reply) begin
            word_addr[return_addr[2]] <= return_addr;
            word_data[return_addr[2]] <= fetch_rsp_data;
        end
    end

    always @(posedge i_clk or negedge i_rst_n) begin
        if (!i_rst_n) begin
            pc <= RESET_VEC;
            next_lookup <= RESET_VEC;
            return_pending <= 0;
            return_addr <= 0;
            word_valid <= 0;
            word_error <= 0;
        end else begin
            return_pending <= accepted;
            if (accepted) begin
                return_addr <= fetch_req_addr;
                next_lookup <= fetch_req_addr + 4;
            end else if (redirect) next_lookup <= target_word;

            if (redirect) begin
                pc <= target;
                word_valid <= 0;
            end else begin
                if (consume) pc <= o_pc_plus_4;
                if (reply) begin
                    word_valid[return_addr[2]] <= 1;
                    word_error[return_addr[2]] <= fetch_rsp_error;
                end
            end
        end
    end
endmodule
