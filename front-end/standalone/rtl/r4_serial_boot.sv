// Synchronous host, no host-supplied address, no runtime memory command.
// 4096 little-endian words + reflected CRC-32 + low-valid delimiter.
// Verify the *actual* P0 array contents serially, not just RX transport.
module r4_serial_boot (
    input  logic clk, rst_n, load_valid, load_data,
    output logic load_ready, boot_run, boot_error, boot_timeout,
    output logic boot_ce, boot_we,
    output logic [11:0] boot_addr,
    output logic [31:0] boot_wdata,
    input  logic [31:0] boot_rdata
);
    typedef enum logic [3:0] {IDLE, PAYLOAD, TRAILER, STOP_BIT,
                              READ_WORD, LATCH_WORD, CHECK_BITS, RUN, FAIL} phase_t;
    phase_t phase;
    logic [19:0] wait_count;
    logic [4:0] bit_index;
    logic [31:0] shift, crc, expected;
    localparam logic [31:0] INIT = 32'hffff_ffff;

    // Standard reflected CRC-32 (same byte order and complement as zlib).
    function automatic logic [31:0] step_crc(input logic [31:0] c, input logic d);
        return {1'b0, c[31:1]} ^ ({32{d ^ c[0]}} & 32'hedb8_8320);
    endfunction
    wire [31:0] checked_crc = step_crc(crc, shift[0]);
    assign load_ready = rst_n && (phase == IDLE || phase == PAYLOAD || phase == TRAILER);
    assign boot_we = rst_n && phase == PAYLOAD && bit_index == 31 && load_valid;
    assign boot_ce = boot_we || (rst_n && phase == READ_WORD);
    assign boot_wdata = {load_data, shift[31:1]};

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase <= IDLE;
            boot_run <= 1'b0;
            boot_error <= 1'b0;
            boot_timeout <= 1'b0;
            boot_addr <= '0;
            bit_index <= '0;
            wait_count <= '0;
            shift <= '0;
            expected <= '0;
            crc <= INIT;
        end else begin
            case (phase)
                IDLE: begin
                    if (load_valid) begin
                        shift <= boot_wdata;
                        crc <= step_crc(crc, load_data);
                        bit_index <= 5'd1;
                        phase <= PAYLOAD;
                    end else if (&wait_count) begin
                        boot_error <= 1'b1;
                        boot_timeout <= 1'b1;
                        phase <= FAIL;
                    end else wait_count <= wait_count + 1'b1;
                end
                PAYLOAD, TRAILER: begin
                    if (load_valid) begin
                        shift <= boot_wdata;
                        bit_index <= bit_index + 1'b1;
                        if (phase == PAYLOAD) begin
                            crc <= step_crc(crc, load_data);
                            if (&bit_index) begin
                                boot_addr <= boot_addr + 1'b1;
                                if (&boot_addr) phase <= TRAILER;
                            end
                        end else if (&bit_index) begin
                            if (boot_wdata == ~crc) begin
                                expected <= boot_wdata;
                                phase <= STOP_BIT;
                            end else begin
                                boot_error <= 1'b1;
                                phase <= FAIL;
                            end
                        end
                    end else begin
                        boot_error <= 1'b1;
                        phase <= FAIL;
                    end
                end
                STOP_BIT: begin
                    if (!load_valid) begin
                        crc <= INIT;
                        phase <= READ_WORD;
                    end else begin
                        boot_error <= 1'b1;
                        phase <= FAIL;
                    end
                end
                // P0 captures on a rising edge, supplies Q after falling.
                READ_WORD: phase <= LATCH_WORD;
                LATCH_WORD: begin
                    shift <= boot_rdata;
                    phase <= CHECK_BITS;
                end
                CHECK_BITS: begin
                    crc <= checked_crc;
                    bit_index <= bit_index + 1'b1;
                    shift <= {1'b0, shift[31:1]};
                    if (&bit_index) begin
                        if (&boot_addr) begin
                            if (~checked_crc == expected) begin
                                boot_run <= 1'b1;
                                phase <= RUN;
                            end else begin
                                boot_error <= 1'b1;
                                phase <= FAIL;
                            end
                        end else begin
                            boot_addr <= boot_addr + 1'b1;
                            phase <= READ_WORD;
                        end
                    end
                end
                RUN: ;
                FAIL: ;
                default: begin
                    boot_run <= 1'b0;
                    boot_error <= 1'b1;
                    phase <= FAIL;
                end
            endcase
        end
    end
endmodule
