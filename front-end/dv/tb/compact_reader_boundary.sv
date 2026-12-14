// Compose the production reader and issuer with the same handshake wires as r4_soc.
// The external test drives the memory peer, native input sink, and competing C offers.
module compact_reader_boundary(
    input logic clk, rst_n, start, ready, rv, ir, want_w,
    input logic [15:0] m, n, k,
    input logic [31:0] a, b, c, end_a, end_b, end_c, rdata, wa, wd,
    output logic req, wr, iv, last, is_b, done, want_r, take_r, take_w,
                 read_ok, write_ok, held, debt, agu, orphan, overflow,
    output logic [31:0] ra, addr, data, idata,
    output logic [3:0] keep,
    output logic [6:0] quota,
    output logic [7:0] panel, chunk
);
    r4_reader #(.A_ONLY(1), .RETAIN_A(1)) reader(
        .clk, .rst_n, .start, .halt(1'b0), .m, .n, .k, .a, .b,
        .want(want_r), .read_addr(ra), .chosen(take_r), .response(read_ok), .rdata,
        .iv, .ir, .idata, .ikeep(keep), .ilast(last), .finished(done), .is_b,
        .quota_increment(quota), .panel, .chunk, .fatal_edge(1'b0), .native_cancel(1'b0),
        .ra_overflow(overflow)
    );
    r4_issuer #(.E1(1), .TK(64)) issuer(
        .clk, .rst_n, .halt(1'b0), .want_r, .want_w, .ra, .wa, .wd,
        .take_r, .take_w, .read_ok, .write_ok, .fault(), .fault_write(), .fault_addr(), .quiet(),
        .req, .write(wr), .addr, .data, .ready, .rv, .err(1'b0),
        .a, .end_a, .b, .end_b, .c, .end_c, .m, .n, .k, .reader_b(is_b),
        .in_panel(panel), .in_chunk(chunk), .write_panel(8'd0),
        .ra_overflow(overflow), .wa_overflow(1'b0), .rv_ambiguous(1'b0),
        .dma_held(held), .dma_debt(debt), .dma_quiet_next(), .dma_orphan(orphan), .dma_agu_bad(agu),
        .dma_diag_valid(), .dma_diag_write(), .dma_diag_accepted(), .dma_diag_addr(),
        .dma_diag_panel(), .dma_diag_chunk()
    );
endmodule
