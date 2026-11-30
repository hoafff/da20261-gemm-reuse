// The fabric supplies one DMA response channel, always ready outside reset.
// A held request and an accepted request use the same immutable record.
module r4_issuer #(parameter bit E1=0, parameter int TK=32)(
    input logic clk,rst_n,halt,want_r,want_w,
    input logic [31:0] ra,wa,wd,
    output logic take_r,take_w,read_ok,write_ok,fault,fault_write,
    output logic [31:0] fault_addr, output logic quiet,
    output logic req,write, output logic [31:0] addr,data, input logic ready,rv,err,
    input logic [31:0] a,end_a,b,end_b,c,end_c,
    input logic [15:0] m,n,k,
    input logic reader_b, input logic [7:0] in_panel,in_chunk,write_panel,
    input logic ra_overflow,wa_overflow,rv_ambiguous,
    output logic dma_held,dma_debt,dma_quiet_next,dma_orphan,dma_agu_bad,
    output logic dma_diag_valid,dma_diag_write,dma_diag_accepted,
    output logic [31:0] dma_diag_addr,
    output logic [7:0] dma_diag_panel,dma_diag_chunk
);
    typedef enum logic [1:0] {A_READ, B_READ, C_WRITE} kind_t;
    typedef struct packed {
        kind_t       kind;
        logic [31:0] addr;
        logic [31:0] data;
        logic [7:0]  panel;
        logic [7:0]  chunk;
    } record_t;

    logic held,debt;
    record_t record,candidate;
    logic [31:0] object_base,object_end;
    logic overflow;
    always_comb begin
        if (want_w) candidate.kind = C_WRITE;
        else if (reader_b) candidate.kind = B_READ;
        else candidate.kind = A_READ;
        candidate.addr  = want_w ? wa : ra;
        candidate.data  = want_w ? wd : 32'd0;
        candidate.panel = want_w ? write_panel : in_panel;
        candidate.chunk = want_w ? 8'hff : in_chunk;
        object_base = want_w ? c : (reader_b ? b : a);
        object_end  = want_w ? end_c : (reader_b ? end_b : end_a);
        overflow    = want_w ? wa_overflow : ra_overflow;
    end

    // A response can retire only the pre-edge debt. Even a simultaneous
    // acceptance cannot supply a missing or ambiguous response owner.
    wire matched_rsp = rst_n && rv && debt && !rv_ambiguous;
    assign dma_orphan = rst_n && (rv_ambiguous || (rv && !debt));
    assign fault = matched_rsp && err;
    assign fault_write = fault && record.kind==C_WRITE;
    assign fault_addr = fault ? record.addr : 32'd0;
    assign write_ok = matched_rsp && !err && record.kind==C_WRITE;
    assign read_ok  = matched_rsp && !err && record.kind!=C_WRITE;

    // E2 never replaces a transaction on its response edge. E1 is the
    // explicit research profile and may replace a successful response.
    wire credit = !debt || (E1 && matched_rsp && !err);
    wire examine = rst_n && !halt && !held && credit && (want_w || want_r);
    wire [32:0] word_end = {1'b0,candidate.addr} + 33'd4;
    wire address_ok = !overflow && candidate.addr[1:0]==0 &&
                      candidate.addr>=object_base && word_end<={1'b0,object_end} &&
                      word_end<=33'h4000;
    // Admitted jobs have at most 4x4 panels and four TK32 chunks.
    // Compare the entire incoming tags so an exhausted or corrupt cursor
    // cannot alias a low index when the counter width is narrowed.
    wire [2:0] pm_count = 3'((m+16'd7)>>3);
    wire [2:0] pn_count = 3'((n+16'd7)>>3);
    wire [4:0] panels = pm_count*pn_count;
    wire [2:0] chunks = 3'((17'(k)+17'(TK-1))/TK);
    wire tag_ok = candidate.panel < 8'(panels) &&
                  (want_w || candidate.chunk < 8'(chunks));
    assign dma_agu_bad = examine && !(address_ok && tag_ok);
    wire offer = examine && address_ok && tag_ok;
    // take_* reserves the producer at first offer, even when ready is low.
    assign take_w = offer && want_w;
    assign take_r = offer && !want_w;
    assign req = rst_n && (held || offer);
    assign write = req && (held ? record.kind==C_WRITE : want_w);
    assign addr = held ? record.addr : (offer ? candidate.addr : 32'd0);
    assign data = held ? record.data : (offer ? candidate.data : 32'd0);

    assign dma_held = held;
    assign dma_debt = debt;
    assign quiet = !req && !debt;
    // A visible request leaves either an offer or a fresh debt after this
    // edge. Its response cannot be the one sampled on the same edge.
    assign dma_quiet_next = !req && (!debt || matched_rsp);

    // The error selector uses these fields for AGU, matched memory errors
    // and watchdog. Orphans carry no access metadata. Without a descriptor
    // the controller supplies its live p_commit fallback.
    always_comb begin
        dma_diag_valid = 0;
        dma_diag_write = 0;
        dma_diag_accepted = 0;
        dma_diag_addr = 0;
        dma_diag_panel = 8'hff;
        dma_diag_chunk = 8'hff;
        if (rst_n && !dma_orphan) begin
            if (dma_agu_bad) begin
                // A tag-only invariant carries no address. For a real AGU
                // violation retain the intended address only if it fits.
                dma_diag_valid = !address_ok && !overflow;
                dma_diag_addr = dma_diag_valid ? candidate.addr : 32'd0;
                dma_diag_write = dma_diag_valid && want_w;
                if (tag_ok) begin
                    dma_diag_panel = candidate.panel;
                    dma_diag_chunk = candidate.chunk;
                end
            end else if (held || debt) begin
                dma_diag_valid = 1;
                dma_diag_addr = record.addr;
                dma_diag_write = record.kind==C_WRITE;
                dma_diag_accepted = debt;
                dma_diag_panel = record.panel;
                dma_diag_chunk = record.chunk;
            end else if (offer) begin
                dma_diag_valid = 1;
                dma_diag_addr = candidate.addr;
                dma_diag_write = want_w;
                dma_diag_panel = candidate.panel;
                dma_diag_chunk = candidate.chunk;
            end
        end
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            held <= 0;
            debt <= 0;
            record <= '0;
        end else begin
            held <= req && !ready;
            debt <= (debt && !matched_rsp) || (req && ready);
            if (offer) record <= candidate;
        end
    end
endmodule
