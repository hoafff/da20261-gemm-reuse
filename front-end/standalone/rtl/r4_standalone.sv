// Standalone digital top. Inputs other than sys_rst_n share clk; no UART CDC.
module r4_standalone (
    input  wire clk, sys_rst_n, load_valid, load_data,
    output wire load_ready, boot_run, boot_error, boot_timeout,
    output wire result_valid, result_data, irq_gemm
);
    (* async_reg = "true" *) logic boot_sync, boot_rst_n;
    always_ff @(posedge clk or negedge sys_rst_n) begin
        if (!sys_rst_n) begin
            boot_sync <= 1'b0;
            boot_rst_n <= 1'b0;
        end else begin
            boot_sync <= 1'b1;
            boot_rst_n <= boot_sync;
        end
    end

    wire boot_ce, boot_we, value_fire, exit_fire;
    wire [11:0] boot_addr;
    wire [31:0] boot_wdata, boot_rdata, report_word;
    r4_serial_boot u_boot (
        .clk, .rst_n(boot_rst_n), .load_valid, .load_data, .load_ready,
        .boot_run, .boot_error, .boot_timeout, .boot_ce, .boot_we,
        .boot_addr, .boot_wdata, .boot_rdata
    );
    // boot_run is a single FF held low until successful recheck. Never
    // re-enter load mode without resetting the whole system.
    r4_boot_soc #(.A_ONLY(1), .RETAIN_A(1), .DMA_E1(1)) u_soc (
        .clk, .rst_n(boot_run), .irq_gemm, .boot_ce, .boot_we, .boot_addr,
        .boot_wdata, .boot_rdata, .value_fire, .exit_fire, .report_word
    );

    // First EXIT snapshots the last full VALUE write. Keep the host ABI
    // separate from SRAM access: no read command or address/unlock pin.
    logic [31:0] exit_bits, value_bits;
    logic seen_value, reported;
    logic [6:0] remaining;
    assign result_valid = |remaining;
    assign result_data = (remaining > 33) ? exit_bits[0] :
                         (remaining > 1)  ? value_bits[0] :
                         (remaining == 1) && seen_value;
    always_ff @(posedge clk or negedge boot_run) begin
        if (!boot_run) begin
            reported <= 1'b0;
            seen_value <= 1'b0;
            exit_bits <= '0;
            value_bits <= '0;
            remaining <= '0;
        end else if (!reported) begin
            if (value_fire) begin
                value_bits <= report_word;
                seen_value <= 1'b1;
            end
            if (exit_fire) begin
                exit_bits <= report_word;
                remaining <= 7'd65;
                reported <= 1'b1;
            end
        end else if (remaining != 0) begin
            remaining <= remaining - 1'b1;
            if (remaining > 33) exit_bits <= {1'b0, exit_bits[31:1]};
            else value_bits <= {1'b0, value_bits[31:1]};
        end
    end
endmodule
