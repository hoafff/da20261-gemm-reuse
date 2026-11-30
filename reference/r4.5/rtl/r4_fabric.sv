// 4096 x 32. P0 is a shared synchronous 1RW port, P1 is a fetch-only 1R port.
module r4_fabric #(parameter bit DMA_E1=0)(
    input logic clk, rst_n, lock,
    input logic [31:0] base_a, end_a, base_b, end_b, base_c, end_c,
    input logic fetch_req_valid, input logic [31:0] fetch_req_addr,
    output logic fetch_req_ready, fetch_rsp_valid, fetch_rsp_error,
    output logic [31:0] fetch_rsp_data,
    input logic c_valid, c_write, input logic [31:0] c_addr, c_wdata, input logic [3:0] c_strb,
    output logic c_ready, c_rvalid, c_error, output logic [31:0] c_rdata, input logic c_rsp_ready,
    input logic d_valid, d_write, input logic [31:0] d_addr, d_wdata, input logic [3:0] d_strb,
    output logic d_ready, d_rvalid, d_error, d_rsp_ambiguous, output logic [31:0] d_rdata, input logic d_rsp_ready
);
    logic [31:0] ram[0:4095];

    function automatic logic in_range(input logic [31:0] addr, lo, hi);
        return addr >= lo && addr < hi;
    endfunction
    function automatic logic ram_word(input logic [31:0] addr);
        return addr < 32'h4000 && addr[1:0] == 0;
    endfunction
    // Admission supplies aligned bases and rounded, exclusive word ends.
    function automatic logic in_footprints(input logic [31:0] addr, a_lo, a_hi, b_lo, b_hi, c_lo, c_hi);
        return in_range(addr, a_lo, a_hi) || in_range(addr, b_lo, b_hi) || in_range(addr, c_lo, c_hi);
    endfunction

    wire c_locked = lock && in_footprints(c_addr, base_a, end_a, base_b, end_b, base_c, end_c);
    wire c_bad = !ram_word(c_addr) || c_locked || (c_write ? c_strb == 0 : c_strb != 0);
    wire d_permit = lock && (d_write ? in_range(d_addr, base_c, end_c) :
                             (in_range(d_addr, base_a, end_a) || in_range(d_addr, base_b, end_b)));
    wire d_bad = !ram_word(d_addr) || !d_permit || d_strb != (d_write ? 4'hf : 4'h0);

    // One physical return slot plus one independent guard-error slot per master.
    // In the baseline a master regains credit after consuming its response (E2).
    logic p0_valid, p0_dma, p0_read, turn_dma, c_guard, d_guard;
    logic [31:0] p0_q, p1_q;
    assign c_rvalid = c_guard || (p0_valid && !p0_dma);
    wire d_ram_response = p0_valid && p0_dma;
    assign d_rvalid = d_guard || d_ram_response;
    assign d_rsp_ambiguous = d_guard && d_ram_response;
    assign c_error = c_guard;
    assign d_error = d_guard;
    assign c_rdata = p0_valid && !p0_dma && p0_read ? p0_q : 0;
    assign d_rdata = p0_valid &&  p0_dma && p0_read ? p0_q : 0;

    wire p0_free = !p0_valid || (p0_dma ? d_rsp_ready : c_rsp_ready);
    // TK64/E1 alone may replace a successful physical DMA return on its
    // consumption edge. Arbitration still gives a competing CPU its turn.
    wire dma_credit = !d_rvalid || (DMA_E1 && d_ram_response && d_rsp_ready && !d_error && !d_rsp_ambiguous);
    wire cpu_wants_ram = c_valid && !c_rvalid && !c_bad;
    wire dma_wants_ram = d_valid && dma_credit && !d_bad;
    assign c_ready = rst_n && !c_rvalid && (c_bad || (p0_free && (!dma_wants_ram || !turn_dma)));
    assign d_ready = rst_n && dma_credit && (d_bad || (p0_free && (!cpu_wants_ram ||  turn_dma)));
    wire cpu_access = c_valid && c_ready && !c_bad;
    wire dma_access = d_valid && d_ready && !d_bad;

    wire ce0 = cpu_access || dma_access;
    wire [11:0] word_index = dma_access ? d_addr[13:2] : c_addr[13:2];
    wire wr = dma_access ? d_write : c_write;
    wire [3:0] mask = dma_access ? d_strb : c_strb;
    wire [31:0] wd = dma_access ? d_wdata : c_wdata;

    // A denied fetch still consumes a lookup, but does not touch the array.
    // Only an accepted physical write can defer a permitted lookup.
    wire fetch_locked = lock && in_footprints(fetch_req_addr, base_a, end_a, base_b, end_b, base_c, end_c);
    wire fetch_allowed = ram_word(fetch_req_addr) && !fetch_locked;
    wire collision = fetch_req_valid && ce0 && wr && fetch_allowed && word_index == fetch_req_addr[13:2];
    assign fetch_req_ready = rst_n && !collision;
    wire fetch_fire = fetch_req_valid && fetch_req_ready;
    wire ce1 = fetch_fire && fetch_allowed;
    assign fetch_rsp_data = fetch_rsp_valid && !fetch_rsp_error ? p1_q : 0;

    always_ff @(posedge clk) begin
        if (ce1) p1_q <= ram[fetch_req_addr[13:2]];
        if (ce0) begin
            if (wr) begin
                for (int b = 0; b < 4; b++)
                    if (mask[b]) ram[word_index][8*b+:8] <= wd[8*b+:8];
            end else p0_q <= ram[word_index];
        end
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            turn_dma <= 0;
            p0_valid <= 0;
            p0_dma <= 0;
            p0_read <= 0;
            c_guard <= 0;
            d_guard <= 0;
            fetch_rsp_valid <= 0;
            fetch_rsp_error <= 0;
        end else begin
            fetch_rsp_valid <= fetch_fire;
            fetch_rsp_error <= fetch_fire && !fetch_allowed;
            if (ce0) begin
                p0_valid <= 1;
                p0_dma <= dma_access;
                p0_read <= !wr;
                turn_dma <= cpu_access;
            end else if (p0_free) p0_valid <= 0;

            if (c_valid && c_ready && c_bad) c_guard <= 1;
            else if (c_rsp_ready) c_guard <= 0;
            if (d_valid && d_ready && d_bad) d_guard <= 1;
            else if (d_rsp_ready) d_guard <= 0;
        end
    end
endmodule
