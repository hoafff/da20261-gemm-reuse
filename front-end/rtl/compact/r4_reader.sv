// Skip both A frames on later column panels when the whole row strip fits.
module r4_reader #(parameter bit A_ONLY=0, RETAIN_A=0)(
    input logic clk,rst_n,start,halt, input logic [15:0] m,n,k, input logic [31:0] a,b,
    output logic want, output logic [31:0] read_addr, input logic chosen,response,
    input logic [31:0] rdata,
    output logic iv, input logic ir, output logic [31:0] idata,
    output logic [3:0] ikeep, output logic ilast,
    output logic finished,is_b, output logic [6:0] quota_increment,
    output logic [7:0] panel,chunk,
    input logic fatal_edge,native_cancel, output logic ra_overflow
);
    localparam int TK = A_ONLY ? 64 : 32;
`include "r4_a_pack.svh"
    typedef enum logic [2:0] {OFF, CREDIT, GATHER, EMIT, END_JOB, DRAIN_EMIT} state_t;
    state_t state;
    logic [5:0] m0,n0;
    logic [7:0] k0;
    wire [15:0] remaining_m=m-16'(m0), remaining_n=n-16'(n0), remaining_k=k-16'(k0);
    wire [4:0] rm = remaining_m>16'd8 ? 5'd8 : remaining_m[4:0];
    wire [4:0] rn = remaining_n>16'd8 ? 5'd8 : remaining_n[4:0];
    wire [6:0] rk = remaining_k>16'(TK) ? 7'(TK) : remaining_k[6:0];
    wire final_k = remaining_k<=16'(TK);
    wire final_n = remaining_n<=16'd8;
    wire final_p = final_n && remaining_m<=16'd8;
    wire retain_a_strip = A_ONLY && RETAIN_A && a_strip_fits(rm[3:0], k);

    logic [32:0] a_panel,b_chunk,byte_addr;
    logic [31:0] cache,tag,pack_data;
    logic [3:0] pack_keep;
    logic cache_valid,waiting,end_frame,pack_last;
    logic [6:0] col,row;
    logic [1:0] lane;
    wire [6:0] cols = is_b ? 7'(rn) : rk;
    wire [6:0] rows = is_b ? rk : 7'(rm);
    wire row_end = col+1==cols;
    wire frame_end = row_end && row+1==rows;

    wire fast_word   = !ra_overflow && (lane == 2'd0) && (byte_addr[1:0] == 2'b00) && ((cols - col) >= 7'd4);
    wire row_end_4   = (col + 7'd4 == cols);
    wire frame_end_4 = row_end_4 && (row + 1'b1 == rows);

    assign read_addr = {byte_addr[31:2],2'b0};
    assign ra_overflow = byte_addr[32];
    wire hit = cache_valid && !ra_overflow && tag==read_addr;
    wire fast_hit = (state == GATHER) && fast_word && (hit || (response && waiting));

    wire emit_prefetch = (state == EMIT) && ir && !end_frame && !waiting && !hit;
    // The issuer checks this candidate before control selects the first fault.
    // A registered halt blocks new work in drain. Cancel state at the edge.
    assign want = rst_n && !halt &&
                  (((state == GATHER) && !waiting && !hit) || emit_prefetch);

    assign iv = rst_n && (state==EMIT || state==DRAIN_EMIT);
    assign idata = pack_data;
    assign ikeep = iv ? pack_keep : 4'd0;
    assign ilast = iv && pack_last;
    assign finished = state==END_JOB;
    assign quota_increment = rst_n && !halt && state==EMIT && ir &&
                             end_frame && is_b && final_k ? 7'(rm*rn) : 7'd0;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state<=OFF; waiting<=0; cache_valid<=0; is_b<=0;
            m0<=0; n0<=0; k0<=0; panel<=0; chunk<=0;
            a_panel<=0; b_chunk<=0; byte_addr<=0; cache<=0; tag<=0;
            row<=0; col<=0; lane<=0; pack_data<=0; pack_keep<=0; pack_last<=0; end_frame<=0;
        end else if (halt || fatal_edge || native_cancel) begin
            if (iv && !ir && !native_cancel) state<=DRAIN_EMIT;
            else state<=OFF;
            waiting<=0; cache_valid<=0;
        end else if (start) begin
            state<=CREDIT; waiting<=0; cache_valid<=0; is_b<=0;
            m0<=0; n0<=0; k0<=0; panel<=0; chunk<=0;
            a_panel<={1'b0,a}; b_chunk<={1'b0,b};
        end else begin
            if (chosen) begin
                waiting<=1; tag<=read_addr; cache_valid<=0;
            end
            if (response && waiting) begin
                waiting<=0;
                if (!fast_hit) begin
                    cache<=rdata; cache_valid<=1;
                end
            end
            case (state)
                CREDIT: if (ir) begin
                    row<=0; col<=0; lane<=0; pack_data<=0; pack_keep<=0; pack_last<=0;
                    cache_valid<=0;
                    byte_addr <= is_b ? b_chunk+33'(n0) : a_panel+33'(k0);
                    state<=GATHER;
                end
                GATHER: if (fast_hit) begin
                    pack_data <= hit ? cache : rdata;
                    pack_keep <= 4'hf;
                    if (row_end_4) begin row<=row+1'b1; col<=0; end
                    else col<=col+7'd4;
                    byte_addr <= byte_addr+33'd4+
                                 (row_end_4 ? (is_b ? 33'(n)-33'(rn) : 33'(k)-33'(rk)) : 33'd0);
                    end_frame <= frame_end_4;
                    pack_last <= is_b && frame_end_4 && final_k && final_p;
                    state <= EMIT;
                end else if (hit) begin
                    pack_data[8*lane+:8]<=cache[8*byte_addr[1:0]+:8];
                    pack_keep[lane]<=1;
                    if (row_end) begin row<=row+1'b1; col<=0; end
                    else col<=col+1'b1;
                    byte_addr <= byte_addr+33'd1+
                                 (row_end ? (is_b ? 33'(n)-33'(rn) : 33'(k)-33'(rk)) : 33'd0);
                    if (lane==3 || frame_end) begin
                        end_frame<=frame_end; pack_last<=is_b && frame_end && final_k && final_p;
                        state<=EMIT;
                    end else lane<=lane+1'b1;
                end
                EMIT: if (ir) begin
                    lane<=0; pack_data<=0; pack_keep<=0; pack_last<=0;
                    if (!end_frame) state<=GATHER;
                    else begin
                        state<=CREDIT;
                        if (!is_b) is_b<=1;
                        else begin
                            is_b<=0;
                            if (!final_k) begin
                                k0<=k0+8'(TK); chunk<=chunk+1'b1; b_chunk<=b_chunk+33'(TK)*n;
                                is_b <= (n0 != 0) && retain_a_strip;
                            end else if (final_p) state<=END_JOB;
                            else begin
                                k0<=0; chunk<=0; b_chunk<={1'b0,b}; panel<=panel+1'b1;
                                if (final_n) begin
                                    n0<=0; m0<=m0+6'd8; a_panel<=a_panel+33'd8*k;
                                end else begin
                                    n0<=n0+6'd8; is_b<=retain_a_strip;
                                end
                            end
                        end
                    end
                end
                DRAIN_EMIT: if (ir) state<=OFF;
                default: ;
            endcase
        end
    end
endmodule
