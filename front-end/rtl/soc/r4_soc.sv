// Single-clock RISC-V / APB / DMA / GEMM system. The public base profile
// uses TK32, an E2 data master and four Dot4 lanes.
module r4_soc #(
    parameter bit A_ONLY = 0,
    parameter bit RETAIN_A = 0,
    parameter bit DMA_E1 = A_ONLY
) (
    input  wire clk,
    input  wire sys_rst_n,
    output wire irq_gemm
);
    (* async_reg = "true" *) logic rst_sync, rst_n;
    always_ff @(posedge clk or negedge sys_rst_n) begin
        if (!sys_rst_n) begin
            rst_sync <= 1'b0;
            rst_n <= 1'b0;
        end else begin
            rst_sync <= 1'b1;
            rst_n <= rst_sync;
        end
    end

    wire fetch_req_valid, fetch_req_ready, fetch_rsp_valid, fetch_rsp_error;
    wire [31:0] fetch_req_addr, fetch_rsp_data;
    wire c_valid, c_ready, c_write, c_rv, c_err, cpu_mem_debt;
    wire [31:0] c_addr, c_wd, c_rd;
    wire [3:0] c_strb, pstrb;
    wire psel, pen, pwrite, pready, perr, reg_ready, reg_err, irq;
    wire [31:0] paddr, pwd, prd, reg_data;

    wire [15:0] m, n, k;
    wire [31:0] a, b, c, end_a, end_b, end_c;
    wire cmd, cmd_ready, live, lock, halt, launch, complete, fatal_edge;
    wire core_busy, native_done, native_err, native_tag_valid;
    wire [3:0] native_code;
    wire [7:0] native_panel, native_chunk;
    wire iv, ir, ilast, ov, ordy, olast;
    wire [31:0] id, od;
    wire [3:0] ik, ok;
    wire rd_want, rd_take, rd_ok, wr_want, wr_take, wr_ok;
    wire dreq, dwr, dready, drv, derr;
    wire [31:0] ra, wa, wd, daddr, ddata, dread, fault_addr;
    wire quiet, fault, fault_write, slot_full, reader_end, reader_b;
    wire bad_meta, last_ack, panel_ack, outfire, ram_re, ram_we;
    wire [7:0] in_panel, in_chunk, stream_panel, write_panel;
    wire [6:0] quota;
    wire [4:0] committed;
    wire dma_held, dma_debt, dma_quiet_next, dma_orphan, dma_agu_bad;
    wire ra_overflow, wa_overflow, d_rsp_ambiguous;
    wire native_cancel = native_err && (native_code == 4'd2 || native_code == 4'd3);
    wire dma_diag_valid, dma_diag_write, dma_diag_accepted;
    wire [31:0] dma_diag_addr;
    wire [7:0] dma_diag_panel, dma_diag_chunk;

    // A command that was already visible when the job faulted can still fire.
    // It consumes the held offer, but cannot restart reader or writer state.
    wire cmd_fire = cmd && cmd_ready;
    wire start_streams = cmd_fire && !halt && !fatal_edge;
    wire dev = paddr[31:12] == 20'h40001;
    assign irq_gemm = irq;
    assign pready = dev ? reg_ready : rst_n;
    assign prd = dev ? reg_data : 32'd0;
    assign perr = dev ? reg_err : (rst_n && psel && pen);

    riscv_core_top cpu (
        .i_clk(clk), .i_rst_n(rst_n), .i_ext_irq(irq), .i_timer_irq(1'b0),
        .fetch_req_valid, .fetch_req_addr, .fetch_req_ready,
        .fetch_rsp_valid, .fetch_rsp_data, .fetch_rsp_error,
        .fetch_perm_change(launch || complete), .cpu_mem_debt,
        .cpu_valid(c_valid), .cpu_ready(c_ready), .cpu_write(c_write),
        .cpu_addr(c_addr), .cpu_wdata(c_wd), .cpu_wstrb(c_strb),
        .cpu_rsp_valid(c_rv), .cpu_rsp_error(c_err), .cpu_rdata(c_rd),
        .o_apb_paddr(paddr), .o_apb_pwrite(pwrite), .o_apb_pstrb(pstrb),
        .o_apb_psel(psel), .o_apb_penable(pen), .o_apb_pwdata(pwd),
        .i_apb_prdata(prd), .i_apb_pready(pready), .i_apb_pslverr(perr)
    );

    r4_control #(.EXPERIMENT(A_ONLY)) control (
        .clk, .rst_n, .sel(psel && dev), .enable(pen), .wr(pwrite),
        .addr(paddr[11:0]), .wd(pwd), .strb(pstrb),
        .rd(reg_data), .ready(reg_ready), .err(reg_err), .irq,
        .m, .n, .k, .a, .b, .c, .end_a, .end_b, .end_c,
        .cmd, .live, .lock, .halt, .launch, .complete, .fatal_edge,
        .cmd_ready, .core_busy, .native_done, .native_err, .native_code,
        .native_tag_valid, .native_panel, .native_chunk,
        .quiet, .cpu_debt(cpu_mem_debt), .slot_full, .reader_end, .reader_b,
        .in_panel, .in_chunk, .stream_panel,
        .infire(iv && ir), .outfire, .olast,
        .in_stall(iv && !ir), .out_stall(ov && !ordy), .ikeep(ik), .okeep(ok),
        .dreq, .dready, .dwr, .drv, .data_fault(fault), .fault_write, .fault_addr,
        .dma_held, .dma_debt, .dma_quiet_next, .dma_orphan, .dma_agu_bad,
        .dma_diag_valid, .dma_diag_write, .dma_diag_accepted, .dma_diag_addr,
        .dma_diag_panel, .dma_diag_chunk,
        .meta_bad(bad_meta), .last_ack, .panel_ack, .committed
    );

    r4_reader #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) reader (
        .clk, .rst_n, .start(start_streams), .halt, .fatal_edge, .m, .n, .k, .a, .b,
        .native_cancel, .ra_overflow, .want(rd_want), .read_addr(ra), .chosen(rd_take), .response(rd_ok),
        .rdata(dread), .iv, .ir, .idata(id), .ikeep(ik), .ilast,
        .finished(reader_end), .is_b(reader_b), .quota_increment(quota),
        .panel(in_panel), .chunk(in_chunk)
    );
    r4_core #(.A_ONLY(A_ONLY), .RETAIN_A(RETAIN_A)) core (
        .clk, .rst_n, .cmd_valid(cmd), .cmd_ready, .m, .n, .k,
        .iv, .ir, .idata(id), .ikeep(ik), .ilast,
        .ov, .ordy, .od, .okeep(ok), .olast,
        .done(native_done), .busy(core_busy), .error(native_err), .error_code(native_code),
        .native_tag_valid, .native_panel, .native_chunk, .ram_re, .ram_we
    );
    r4_writer writer (
        .clk, .rst_n, .start(start_streams), .live, .monitor_live(lock), .halt, .fatal_edge,
        .m, .n, .c, .quota_increment(quota), .ov, .ordy, .od, .ok, .olast,
        .want(wr_want), .chosen(wr_take), .write_ok(wr_ok), .wa, .wd,
        .committed, .last_ack, .panel_ack, .bad_meta, .had_output(outfire),
        .slot_full, .stream_panel, .write_panel, .wa_overflow
    );
    r4_issuer #(.E1(A_ONLY && DMA_E1), .TK(A_ONLY ? 64 : 32)) issuer (
        .clk, .rst_n, .halt, .want_r(rd_want), .want_w(wr_want), .ra, .wa, .wd,
        .a, .end_a, .b, .end_b, .c, .end_c, .m, .n, .k, .reader_b, .in_panel, .in_chunk,
        .write_panel, .ra_overflow, .wa_overflow, .rv_ambiguous(d_rsp_ambiguous),
        .take_r(rd_take), .take_w(wr_take),
        .read_ok(rd_ok), .write_ok(wr_ok), .fault, .fault_write, .fault_addr, .quiet,
        .dma_held, .dma_debt, .dma_quiet_next, .dma_orphan, .dma_agu_bad,
        .dma_diag_valid, .dma_diag_write, .dma_diag_accepted, .dma_diag_addr,
        .dma_diag_panel, .dma_diag_chunk,
        .req(dreq), .write(dwr), .addr(daddr), .data(ddata),
        .ready(dready), .rv(drv), .err(derr)
    );

    // The two masters consume all data responses outside reset. The fabric
    // itself supports independent backpressure at its stand-alone boundary.
    r4_fabric #(.DMA_E1(A_ONLY && DMA_E1)) fabric (
        .clk, .rst_n, .lock, .base_a(a), .end_a, .base_b(b), .end_b, .base_c(c), .end_c,
        .fetch_req_valid, .fetch_req_addr, .fetch_req_ready,
        .fetch_rsp_valid, .fetch_rsp_data, .fetch_rsp_error,
        .c_valid, .c_write, .c_addr, .c_wdata(c_wd), .c_strb, .c_ready,
        .c_rsp_ready(rst_n), .c_rvalid(c_rv), .c_error(c_err), .c_rdata(c_rd),
        .d_valid(dreq), .d_write(dwr), .d_addr(daddr), .d_wdata(ddata),
        .d_strb(dwr ? 4'hf : 4'h0), .d_ready(dready), .d_rsp_ready(rst_n),
        .d_rvalid(drv), .d_error(derr), .d_rdata(dread), .d_rsp_ambiguous
    );
endmodule
