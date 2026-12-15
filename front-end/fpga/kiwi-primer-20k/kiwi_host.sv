// One immutable 16 KiB demo per build. All logic runs on the board oscillator;
// the registered forwarded clock is an OUTPUT only. No user-memory command.
module kiwi_host #(
    parameter bit DEMO = 1'b1
) (
    input  wire       ref_clk, reset_n,
    output wire       chip_clk,
    output reg        sys_rst_n, load_valid, load_data,
    input  wire       load_ready, boot_run, boot_error, boot_timeout,
    input  wire       result_valid, result_data,
    output reg [2:0]  status
);
    localparam [31:0] CRC = DEMO ? 32'h672594f4 : 32'hc6f4e5ca;
    localparam [31:0] VALUE = DEMO ? 32'hffff823c : 32'h00002912;
    localparam [2:0] BUSY = 0, PASS = 1, TIMEOUT = 2, BOOT_FAIL = 3,
                     PROTOCOL = 4, MISMATCH = 5, SHORT = 6, LONG = 7;
    localparam [2:0] RESET = 0, WAIT_READY = 1, PAYLOAD = 2, TRAILER = 3,
                     VERIFY = 4, WAIT_EXIT = 5, RECEIVE = 6, END_PACKET = 7;

    // Free-running, including during chip and button reset (no clipped pulse).
    // Requires FPGA configuration initialization and an initial reset assertion.
    reg [3:0] phase;
    initial phase = 4'd0;
    always @(posedge ref_clk) phase <= phase + 1'b1;
    assign chip_clk = phase[3];
    (* async_reg = "true" *) reg meta, host_rst_n;
    always @(posedge ref_clk) {host_rst_n, meta} <= {meta, reset_n};

    // Capture the return pins into first-stage registers seven ref clocks
    // after the forwarded rise. One further ref period to decide/launch.
    reg ready_i, run_i, error_i, timeout_i, valid_i, data_i;
    always @(posedge ref_clk)
        if (phase == 14) begin
            {ready_i, run_i, error_i, timeout_i} <=
                {load_ready, boot_run, boot_error, boot_timeout};
            {valid_i, data_i} <= {result_valid, result_data};
        end

    reg armed;
    reg [2:0] state;
    reg [17:0] count;
    reg [64:0] packet;
    reg [31:0] rom [0:4095];
    reg [31:0] word;
    initial begin
        if (DEMO) $readmemh("demo1.hex", rom);
        else $readmemh("demo0.hex", rom);
    end
    // Next word indexed at least 15 ref_clk edges before its bit 0 is used.
    always @(posedge ref_clk) word <= rom[count[16:5]];

    task automatic reject(input [2:0] reason);
        begin
            status <= reason;
            sys_rst_n <= 1'b0;
            load_valid <= 1'b0;
            load_data <= 1'b0;
        end
    endtask

    // Configuration holds the pins inactive until board reset has been sampled.
    initial begin
        armed = 0;
        sys_rst_n = 0;
        load_valid = 0;
        load_data = 0;
        status = BUSY;
        state = RESET;
        count = 0;
        packet = 0;
    end

    // Change every ASIC-bound control only at the forwarded falling edge,
    // even when reset is requested while a transfer is in progress.
    always @(posedge ref_clk) begin
        if (&phase && !host_rst_n) begin
            armed <= 1;
            sys_rst_n <= 0;
            load_valid <= 0;
            load_data <= 0;
            status <= BUSY;
            state <= RESET;
            count <= 0;
            packet <= 0;
        end else if (&phase && armed && status == BUSY) begin
            if (state != RESET && (error_i || timeout_i))
                reject(timeout_i ? TIMEOUT : BOOT_FAIL);
            else if ((state == WAIT_READY || state == PAYLOAD || state == TRAILER) &&
                     (run_i || valid_i))
                reject(PROTOCOL);
            else if ((state == WAIT_EXIT || state == RECEIVE || state == END_PACKET) &&
                     (!run_i || ready_i))
                reject(PROTOCOL);
            else case (state)
                RESET: begin
                    if (count == 4) begin
                        sys_rst_n <= 1;
                        count <= 0;
                        state <= WAIT_READY;
                    end else count <= count + 1'b1;
                end
                WAIT_READY: begin
                    if (ready_i) begin
                        // Arm with a full period to prefetch word 0.
                        count <= 0;
                        state <= PAYLOAD;
                    end else if (count == 4095) reject(TIMEOUT);
                    else count <= count + 1'b1;
                end
                PAYLOAD: begin
                    if (!ready_i) reject(PROTOCOL);
                    else begin
                        load_valid <= 1;
                        load_data <= word[count[4:0]];
                        if (count == 131071) begin
                            count <= 0;
                            state <= TRAILER;
                        end else count <= count + 1'b1;
                    end
                end
                TRAILER: begin
                    if (!ready_i) reject(PROTOCOL);
                    else begin
                        // Pinned trailer: a corrupt ROM must not synthesize its own valid CRC.
                        load_data <= CRC[count[4:0]];
                        if (count == 31) begin
                            count <= 0;
                            state <= VERIFY;
                        end else count <= count + 1'b1;
                    end
                end
                VERIFY: begin
                    // count=0 just after final CRC sample; delimiter next, then 4096*34.
                    load_valid <= 0;
                    load_data <= 0;
                    if (ready_i || valid_i) reject(PROTOCOL);
                    else if (count == 139265) begin
                        if (!run_i) reject(TIMEOUT);
                        else begin
                            count <= 0;
                            state <= WAIT_EXIT;
                        end
                    end else if (run_i) reject(PROTOCOL);
                    else count <= count + 1'b1;
                end
                WAIT_EXIT: begin
                    if (valid_i) begin
                        packet <= {data_i, 64'd0};
                        count <= 1;
                        state <= RECEIVE;
                    end else if (count == 99999) reject(TIMEOUT);
                    else count <= count + 1'b1;
                end
                RECEIVE: begin
                    if (!valid_i) reject(SHORT);
                    else begin
                        packet <= {data_i, packet[64:1]};
                        if (count == 64) state <= END_PACKET;
                        else count <= count + 1'b1;
                    end
                end
                END_PACKET: begin
                    if (valid_i) reject(LONG);
                    else if (packet != {1'b1, VALUE, 32'd0}) reject(MISMATCH);
                    else status <= PASS;
                end
                default: reject(PROTOCOL);
            endcase
        end
    end
endmodule
