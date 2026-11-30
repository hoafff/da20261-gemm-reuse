module r4_control #(parameter bit EXPERIMENT = 0) (
    input logic clk, rst_n, sel, enable, wr,
    input logic [11:0] addr,
    input logic [31:0] wd,
    input logic [3:0] strb,
    output logic [31:0] rd,
    output logic ready, err, irq,
    output logic [15:0] m, n, k,
    output logic [31:0] a, b, c, end_a, end_b, end_c,
    output logic cmd, live, lock, halt, launch, complete, fatal_edge,
    input logic cmd_ready, core_busy, native_done, native_err,
    input logic [3:0] native_code,
    input logic quiet, cpu_debt, slot_full, reader_end, reader_b,
    input logic [7:0] in_panel, in_chunk,
    input logic infire, outfire, olast, in_stall, out_stall,
    input logic [3:0] ikeep, okeep,
    input logic dreq, dready, dwr, drv, data_fault, fault_write,
    input logic [31:0] fault_addr,
    input logic meta_bad, last_ack, panel_ack,
    input logic [4:0] committed,

    input logic dma_held, dma_debt, dma_quiet_next, dma_orphan, dma_agu_bad,
    input logic dma_diag_valid, dma_diag_write, dma_diag_accepted,
    input logic [31:0] dma_diag_addr,
    input logic [7:0] dma_diag_panel, dma_diag_chunk, stream_panel,
    input logic native_tag_valid,
    input logic [7:0] native_panel, native_chunk
);
    localparam logic [2:0] IDLE=0, PENDING=1, ACTIVE=2, SUCCESS=3, REJECT=4, DRAIN=5, HALT=6;
    localparam logic [7:0] MEM_READ=8'h10, MEM_WRITE=8'h11, NATIVE=8'h12,
                           STREAM_META=8'h13, INTERNAL=8'h14, TIMEOUT=8'h15;
    localparam int TK = EXPERIMENT ? 64 : 32;

    logic [2:0] state, phase, perf_sel;
    logic [1:0] pending, irq_enable;
    logic [31:0] cfg[0:6], watch_limit, watch_count, err_addr, err_info;
    logic [7:0] err_code;
    logic [4:0] total;
    logic cmd_offered, streams_started, done_seen, expected_done, commit_prev;
    logic [63:0] counters[0:7], snap;
    logic sat, snap_valid;

    assign cmd = rst_n && cmd_offered;
    assign live = rst_n && state == ACTIVE;
    assign halt = state == DRAIN || state == HALT;
    wire measuring = rst_n && (state == PENDING || state == ACTIVE);
    assign lock = state == PENDING || state == ACTIVE || halt;

    wire input_offer = infire || in_stall;
    wire admissible = rst_n && (state == IDLE || state == SUCCESS || state == REJECT)
                      && pending == 0 && quiet && !slot_full && !input_offer && cmd_ready && !cpu_debt;
    assign irq = rst_n && |(pending & irq_enable);

    // APB reads sample the live value before the ACCESS edge. Only a successful
    // ACCESS has software side effects, except an eligible START rejected by preflight.
    wire [9:0] ix = addr[11:2];
    wire fire = rst_n && sel && enable;
    assign ready = rst_n;
    wire [31:0] bytemask = {{8{strb[3]}}, {8{strb[2]}}, {8{strb[1]}}, {8{strb[0]}}};
    wire [31:0] effective = wd & bytemask;

    // Only use the bounded products after the full-width dimension checks.
    wire [32:0] hi_a = ({1'b0,cfg[3]} + cfg[0][5:0]*cfg[2][7:0] + 33'd3) & ~33'd3;
    wire [32:0] hi_b = ({1'b0,cfg[4]} + cfg[1][5:0]*cfg[2][7:0] + 33'd3) & ~33'd3;
    wire [32:0] hi_c = {1'b0,cfg[5]} + ((33'(cfg[0][5:0]) * cfg[1][5:0]) << 2);
    wire [4:0] panel_rows = 5'((cfg[0][5:0] + 6'd7) >> 3);
    wire [4:0] panel_cols = 5'((cfg[1][5:0] + 6'd7) >> 3);

    logic [7:0] config_error;
    logic [31:0] config_addr;
    always_comb begin
        config_error = 0;
        config_addr = 0;
        if (cfg[0]<1 || cfg[0]>32 || cfg[1]<1 || cfg[1]>32 || cfg[2]<1 || cfg[2]>128)
            config_error = 1;
        else if (|{cfg[3][2:0], cfg[4][2:0], cfg[5][2:0]}) begin
            config_error = 2;
            config_addr = |cfg[3][2:0] ? cfg[3] : |cfg[4][2:0] ? cfg[4] : cfg[5];
        end else if (hi_a>33'h4000 || hi_b>33'h4000 || hi_c>33'h4000) begin
            config_error = 3;
            config_addr = hi_a>33'h4000 ? cfg[3] : hi_b>33'h4000 ? cfg[4] : cfg[5];
        end else if ({1'b0,cfg[3]}<hi_b && {1'b0,cfg[4]}<hi_a) begin
            config_error = 4;
            config_addr = cfg[4];
        end else if (({1'b0,cfg[3]}<hi_c && {1'b0,cfg[5]}<hi_a) ||
                     ({1'b0,cfg[4]}<hi_c && {1'b0,cfg[5]}<hi_b)) begin
            config_error = 4;
            config_addr = cfg[5];
        end else if (cfg[6]!=0 && cfg[6]<4096)
            config_error = 5;
    end

    wire start_req = fire && wr && ix == 6 && addr[1:0] == 0 && effective == 1;
    wire config_reject = start_req && admissible && config_error != 0;
    assign launch = start_req && admissible && config_error == 0;

    logic access_bad;
    always_comb begin
        access_bad = |addr[1:0] || ix>24 || (!wr && (strb!=0 || ix==6 || (ix==23 && !snap_valid)));
        if (wr) begin
            case (ix)
                6: if (|effective[31:1] || (effective[0] && (!admissible || config_error!=0)))
                       access_bad = 1;
                8,9,10,11,12,13,14: if (lock) access_bad = 1;
                16,17: if (|effective[31:2]) access_bad = 1;
                21: if (|effective[31:3]) access_bad = 1;
                default: access_bad = 1;
            endcase
        end
    end
    assign err = fire && access_bad;
    wire apb_ok = fire && !access_bad;
    wire [1:0] irq_ack = apb_ok && wr && ix == 16 ? effective[1:0] : 2'b00;

    // The writer initializes its counters on the live command handshake. Hide
    // its previous job from admission through any fatal preceding that handshake.
    wire [4:0] panels_now = streams_started ? committed : 5'd0;
    wire [7:0] current_panel = lock && panels_now < total ? {3'b0,panels_now} : 8'hff;
    wire [7:0] last_panel = panels_now == 0 ? 8'hff : {3'b0,panels_now} - 8'd1;
    wire [7:0] panel_limit = {3'b0,total};
    wire [7:0] chunk_limit = 8'((32'(k) + TK - 1) / TK);

    wire writer_work = slot_full || outfire || out_stall || (dreq && dwr)
                       || ((dma_held || dma_debt) && dma_diag_write);
    always_comb begin
        if (!live)                    phase = 0;
        else if (commit_prev)         phase = 5;
        else if (panels_now == total) phase = 6;
        else if (writer_work)         phase = reader_end ? 4 : 7;
        else if (reader_end)          phase = 3;
        else                          phase = reader_b ? 2 : 1;
    end

    wire cmd_fire = cmd && cmd_ready;
    wire req_fire = dreq && dready;
    // drv is the response handshake. The issuer checks the pre-edge record
    // and supplies dma_orphan even for an ambiguous response with error set.
    wire orphan = dma_orphan || (drv && !dma_debt);
    wire matched_rsp = drv && dma_debt && !orphan;
    wire valid_last_output = live && outfire && olast && okeep == 4'hf && !meta_bad;
    wire sample_done = live && native_done && expected_done && !done_seen;
    wire wrong_done = native_done && !sample_done;
    // A real panel commit already implies a response handshake. Using the
    // writer's fatal-qualified ACK here would feed the watchdog back into itself.
    wire progress = cmd_fire || infire || outfire || req_fire || drv || sample_done;
    wire timeout_event = watch_limit != 0 && !progress && watch_count == watch_limit - 32'd1;
    wire [32:0] wd_incremented = {1'b0,watch_count} + 33'd1;

    logic [7:0] fault_code;
    always_comb begin
        if (matched_rsp && data_fault)         fault_code = fault_write ? MEM_WRITE : MEM_READ;
        else if (native_err || native_code>=4) fault_code = NATIVE;
        else if (meta_bad || wrong_done)       fault_code = STREAM_META;
        else if (orphan || dma_agu_bad)        fault_code = INTERNAL;
        else if (timeout_event)                fault_code = TIMEOUT;
        else                                   fault_code = 0;
    end
    assign fatal_edge = measuring && fault_code != 0;

    typedef struct packed {
        logic [7:0] chunk, panel;
        logic [3:0] phase;
        logic reserved, accepted, write, addr_valid;
        logic [3:0] native_code, source;
    } info_t;
    info_t fault_info;
    logic [31:0] selected_addr;

    wire dma_panel_valid = dma_diag_panel < panel_limit;
    wire [7:0] record_panel = dma_panel_valid ? dma_diag_panel : current_panel;
    wire [7:0] record_chunk = dma_panel_valid && dma_diag_chunk < chunk_limit ? dma_diag_chunk : 8'hff;
    always_comb begin
        selected_addr = 0;
        fault_info = '0;
        fault_info.phase = {1'b0,phase};
        fault_info.panel = current_panel;
        fault_info.chunk = 8'hff;
        case (fault_code)
            MEM_READ, MEM_WRITE: begin
                selected_addr = fault_addr;
                fault_info.source = 2;
                fault_info.addr_valid = 1;
                fault_info.write = fault_write;
                fault_info.accepted = 1;
                fault_info.panel = record_panel;
                fault_info.chunk = fault_write ? 8'hff : record_chunk;
            end
            NATIVE: begin
                fault_info.source = 3;
                fault_info.native_code = native_code;
                if (native_tag_valid && native_panel < panel_limit) begin
                    fault_info.panel = native_panel;
                    fault_info.chunk = native_chunk < chunk_limit ? native_chunk : 8'hff;
                end
            end
            STREAM_META: begin
                fault_info.source = 4;
                // Before cmd_fire the current job expects its first output.
                fault_info.panel = !streams_started ? 8'd0 :
                                   stream_panel < panel_limit ? stream_panel : 8'hff;
            end
            INTERNAL: begin
                fault_info.source = 4;
                if (!orphan && dma_agu_bad) begin
                    selected_addr = dma_diag_valid ? dma_diag_addr : 0;
                    fault_info.addr_valid = dma_diag_valid;
                    fault_info.write = dma_diag_valid && dma_diag_write;
                    fault_info.panel = record_panel;
                    fault_info.chunk = dma_diag_write ? 8'hff : record_chunk;
                end
            end
            TIMEOUT: begin
                fault_info.source = 5;
                // A result slot alone is not a RAM offer. Include a first
                // visible request stalled at this edge, before it becomes held.
                if (dreq || dma_held || dma_debt) begin
                    selected_addr = dma_diag_addr;
                    fault_info.addr_valid = 1;
                    fault_info.write = dma_diag_write;
                    fault_info.accepted = dma_diag_accepted;
                    fault_info.panel = record_panel;
                    fault_info.chunk = dma_diag_write ? 8'hff : record_chunk;
                end
            end
            default: ;
        endcase
    end

    // Both ACK flags belong to the writer. Qualify the terminal edge against
    // the matching OK write, occupied result slot, and pre-edge panel count.
    wire commit_fire = live && panel_ack && slot_full && matched_rsp && dma_diag_write
                       && !data_fault && !fatal_edge && panels_now < total;
    wire final_commit = commit_fire && last_ack && panels_now + 5'd1 == total;
    assign complete = live && !fatal_edge && done_seen && !core_busy && cmd_ready
                      && (panels_now == total || final_commit) && reader_end && !input_offer
                      && !cmd && !outfire && (!slot_full || final_commit) && dma_quiet_next;

    always_comb begin
        rd = 0;
        if (rst_n && sel && !wr && !access_bad) case (ix)
            0: rd = 32'h44413236;
            1: rd = EXPERIMENT ? 32'h80030001 : 32'h00030000;
            2: rd = EXPERIMENT ? 32'h0000707f : 32'h0000f07f;
            3: rd = EXPERIMENT ? 32'h40080802 : 32'h20080802;
            4: rd = 32'h00802020;
            5: rd = 32'h10048001;
            7: rd = {16'd0, 1'b0,phase, 1'b0,state, 1'b0,sat,quiet,halt,admissible,
                     |err_code,state==SUCCESS,lock};
            8,9,10,11,12,13,14: rd = cfg[ix-8];
            15: rd = {current_panel,last_panel,3'b0,total,3'b0,panels_now};
            16: rd = {30'd0,pending};
            17: rd = {30'd0,irq_enable};
            18: rd = {24'd0,err_code};
            19: rd = err_addr;
            20: rd = err_info;
            21: rd = {29'd0,perf_sel};
            22: rd = counters[perf_sel][31:0];
            23: rd = snap[63:32];
            24: rd = watch_count;
            default: ;
        endcase
    end

    logic [2:0] increment[0:7];
    always_comb begin
        increment[0] = 1;
        increment[1] = req_fire && !dwr ? 4 : 0;
        increment[2] = req_fire && dwr ? 4 : 0;
        increment[3] = infire ? 3'($countones(ikeep)) : 0;
        increment[4] = outfire ? 3'($countones(okeep)) : 0;
        increment[5] = 3'((dreq && !dready) || (dma_debt && !drv));
        increment[6] = 3'(in_stall);
        increment[7] = 3'(out_stall);
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            pending <= 0;
            irq_enable <= 0;
            cfg[0] <= 0; cfg[1] <= 0; cfg[2] <= 0;
            cfg[3] <= 'h1000; cfg[4] <= 'h2000; cfg[5] <= 'h3000; cfg[6] <= 8192;
            m <= 0; n <= 0; k <= 0;
            a <= 0; b <= 0; c <= 0; end_a <= 0; end_b <= 0; end_c <= 0;
            total <= 0;
            cmd_offered <= 0;
            streams_started <= 0;
            done_seen <= 0;
            expected_done <= 0;
            commit_prev <= 0;
            err_code <= 0; err_addr <= 0; err_info <= 0;
            watch_limit <= 0; watch_count <= 0;
            perf_sel <= 0; snap <= 0; snap_valid <= 0; sat <= 0;
            for (int i=0; i<8; i++) counters[i] <= 0;
        end else begin
            pending <= (pending & ~irq_ack) | {fatal_edge || config_reject, complete};
            if (cmd_fire) cmd_offered <= 0;
            expected_done <= valid_last_output && !fatal_edge;
            if (sample_done) done_seen <= 1;
            commit_prev <= commit_fire;

            if (apb_ok && wr) case (ix)
                8,9,10,11,12,13,14: cfg[ix-8] <= (cfg[ix-8] & ~bytemask) | effective;
                17: if (strb[0]) irq_enable <= effective[1:0];
                21: if (strb[0]) begin
                    perf_sel <= effective[2:0];
                    snap_valid <= 0;
                end
                default: ;
            endcase
            if (apb_ok && !wr && ix == 22) begin
                snap <= counters[perf_sel];
                snap_valid <= 1;
            end

            if (launch) begin
                state <= PENDING;
                m <= cfg[0][15:0]; n <= cfg[1][15:0]; k <= cfg[2][15:0];
                a <= cfg[3]; b <= cfg[4]; c <= cfg[5];
                end_a <= hi_a[31:0]; end_b <= hi_b[31:0]; end_c <= hi_c[31:0];
                total <= panel_rows * panel_cols;
                cmd_offered <= 1;
                streams_started <= 0;
                done_seen <= 0;
                err_code <= 0; err_addr <= 0; err_info <= 0;
                watch_limit <= cfg[6]; watch_count <= 0;
                snap_valid <= 0; sat <= 0;
                for (int i=0; i<8; i++) counters[i] <= i==0 ? 64'd1 : 64'd0;
            end else if (config_reject) begin
                state <= REJECT;
                if (err_code == 0) begin
                    err_code <= config_error;
                    err_addr <= config_addr;
                    err_info <= {16'hffff, 7'd0, (config_error>=2 && config_error<=4), 8'd1};
                end
            end else if (measuring) begin
                for (int i=0; i<8; i++) begin
                    if (increment[i]!=0 && counters[i]>=64'hffff_ffff_ffff_ffff - 64'(increment[i])) begin
                        counters[i] <= '1;
                        sat <= 1;
                    end else counters[i] <= counters[i] + 64'(increment[i]);
                end
                if (watch_limit==0 || progress || complete) watch_count <= 0;
                else watch_count <= wd_incremented[32] ? 32'hffff_ffff : wd_incremented[31:0];

                if (fatal_edge) begin
                    state <= dma_quiet_next ? HALT : DRAIN;
                    err_code <= fault_code;
                    err_addr <= selected_addr;
                    err_info <= fault_info;
                end else if (cmd_fire) begin
                    state <= ACTIVE;
                    streams_started <= 1;
                end else if (complete)
                    state <= SUCCESS;
            end else if (state == DRAIN && dma_quiet_next)
                state <= HALT;
        end
    end
endmodule
