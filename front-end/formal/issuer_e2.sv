// Boundary proof for the E2 and E1 issuers. All peer signals can change at any
// tick, including after a stall. Only the configuration and reset sequence
// are fixed. The reference debt is reconstructed from the request pins.
module issuer_e2_formal #(parameter bit FAST=0);
    (* gclk *) reg clk;
    reg rst_n = 0;
    always @(posedge clk) rst_n <= 1;
    (* anyseq *) logic want_r,want_w,halt,ready,rv,err,rv_ambiguous;
    (* anyseq *) logic reader_b,ra_overflow,wa_overflow;
    (* anyseq *) logic [31:0] ra,wa,wd;
    (* anyseq *) logic [7:0] in_panel,in_chunk,write_panel;
    wire take_r,take_w,read_ok,write_ok,fault,fault_write,quiet,req,write;
    wire dma_held,dma_debt,dma_quiet_next,dma_orphan,dma_agu_bad;
    wire dma_diag_valid,dma_diag_write,dma_diag_accepted;
    wire [31:0] addr,data,fault_addr,dma_diag_addr;
    wire [7:0] dma_diag_panel,dma_diag_chunk;

    r4_issuer #(.E1(FAST), .TK(FAST ? 64 : 32)) dut(.m(16'd32),.n(16'd32),.k(16'd128),
        .a(32'h1000),.end_a(32'h2000),.b(32'h2000),.end_b(32'h3000),
        .c(32'h3000),.end_c(32'h4000),.*);

    reg owed=0, was_write=0;
    reg [31:0] accepted_address;
    reg history=0;
    wire fire=req && ready;
    wire response=rv && owed && !rv_ambiguous;
    always @(posedge clk) begin
        history <= 1;
        if (!rst_n) owed<=0;
        else begin
            if(response) owed<=0;
            if(fire) begin owed<=1; was_write<=write; accepted_address<=addr; end
            assert(owed == dma_debt);
            if (owed && req) assert(FAST && response && !err);
            assert(!(dma_held && owed));
            assert(dma_orphan == (rv_ambiguous || (rv && !owed)));
            assert(fault == (response && err));
            assert(write_ok == (response && !err && was_write));
            assert(read_ok == (response && !err && !was_write));
            if(fault) begin
                assert(fault_addr==accepted_address);
                assert(fault_write==was_write);
                assert(dma_diag_accepted && dma_diag_valid && dma_diag_addr==accepted_address);
                assert(dma_diag_write==was_write);
            end
            assert(quiet == (!req && !owed));
            assert(dma_quiet_next == (!req && (!owed || response)));
            if(halt && !dma_held) assert(!req);
            if(dma_agu_bad) assert(!req && !take_r && !take_w);
            if(req) begin
                assert(addr[1:0]==0 && addr>=32'h1000 && addr<32'h4000);
                assert(write ? addr>=32'h3000 : addr<32'h3000);
            end
            if(dma_orphan) assert(!fault && !dma_diag_valid && !dma_diag_accepted);
            if(history && $past(rst_n && req && !ready)) begin
                assert(req);
                assert($stable({write,addr,data}));
            end
            cover(dma_held && halt && fire);
            cover(owed && halt && response && err && was_write);
            cover(dma_orphan && fire);
            cover(dma_agu_bad && !dma_orphan);
            if (FAST) begin
                // read_ok/write_ok refer to the old transaction on a replacement edge.
                cover(read_ok && fire && write);
                cover(write_ok && fire && !write);
                // The replacement offer can stall, then complete its handshake under halt.
                cover(history && $past(rst_n && response && req && !ready) && dma_held && halt && fire);
            end
        end
    end
endmodule
