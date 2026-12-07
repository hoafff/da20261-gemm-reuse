// Pack both TK64 A chunks consecutively when the entire row strip fits.
// Four signed Dot4 units, a single 128x32 1RW operand store and one K4 slab.
// The TK64 experiment streams B directly into that same slab.
module r4_core #(parameter bit A_ONLY=0, RETAIN_A=0)(
    input logic clk,rst_n,cmd_valid, output logic cmd_ready, input logic [15:0] m,n,k,
    input logic iv, output logic ir, input logic [31:0] idata, input logic [3:0] ikeep, input logic ilast,
    output logic ov, input logic ordy, output logic [31:0] od, output logic [3:0] okeep, output logic olast,
    output logic done,busy,error, output logic [3:0] error_code,
    output logic ram_re,ram_we,
    output logic native_tag_valid, output logic [7:0] native_panel,native_chunk
);
    localparam int TK = A_ONLY ? 64 : 32;
    localparam int KB_W = $clog2(TK);
`include "r4_a_pack.svh"
    typedef enum logic [3:0] {IDLE,CLEAR_C,LOAD_A,LOAD_B,PLAN,READ_WORDS,ISSUE,
                               RETIRE,PACK,WAIT_LAST,DONE_PULSE,FAILED,RESERVE} state_t;
    typedef struct packed {
        logic [3:0] panel;
        logic [1:0] chunk;
    } owner_t;
    typedef struct packed {
        owner_t owner;
        logic [3:0] rm, rn;
        logic [KB_W:0] rk;
    } chunk_desc_t;
    typedef struct packed {
        owner_t owner;
        logic [KB_W-1:0] kbase;
    } slab_tag_t;
    typedef struct packed {
        slab_tag_t slab;
        logic [3:0] ctx;
    } dot_tag_t;

    function automatic logic valid_dims(input logic [15:0] dm,dn,dk);
        return dm>=1 && dm<=32 && dn>=1 && dn<=32 && dk>=1 && dk<=128;
    endfunction

    state_t state;
    logic [15:0] md,nd,kd;
    logic [5:0] m0,n0;
    logic [7:0] k0;
    logic [KB_W-1:0] kb;
    wire [15:0] rows_left = md-16'(m0), cols_left = nd-16'(n0), depth_left = kd-16'(k0);
    wire [3:0] rm = rows_left>8 ? 4'd8 : rows_left[3:0];
    wire [3:0] rn = cols_left>8 ? 4'd8 : cols_left[3:0];
    wire last_chunk = depth_left<=16'(TK);
    wire [KB_W:0] rk = last_chunk ? depth_left[KB_W:0] : (KB_W+1)'(TK);
    wire [KB_W:0] group_left = rk-{1'b0,kb};
    wire last_group = group_left<=4;
    wire [2:0] kg = last_group ? group_left[2:0] : 3'd4;
    wire last_col = cols_left<=8;
    wire last_panel = last_col && rows_left<=8;
    wire [2:0] panel_cols = 3'((nd+16'd7)>>3);
    wire owner_t owner = {4'((m0>>3)*panel_cols+(n0>>3)), 2'(k0>>KB_W)};
    wire chunk_desc_t descriptor = {owner,rm,rn,rk};
    wire slab_tag_t group_tag = {owner,kb};

    logic chunk_reserved, a_written, b_written, strip_a_retained;
    chunk_desc_t chunk_desc;
    logic c_owned, slab_valid;
    logic [3:0] c_panel;
    slab_tag_t slab_tag;
    wire load = state==LOAD_A || state==LOAD_B;
    wire gather = state==READ_WORDS;
    wire compute = state==ISSUE || state==RETIRE;
    wire chunk_phase = load || state==PLAN || gather || compute;
    wire c_matches = c_owned && c_panel==owner.panel;
    wire chunk_matches = chunk_reserved && chunk_desc==descriptor && c_matches;
    wire multi_fit = a_strip_fits(rm, kd);
    wire retain_next = A_ONLY && RETAIN_A && multi_fit && !last_col;
    // Each row of the first complete TK64 chunk occupies 16 words.
    // Keep gather, tags and bitmap in chunk-relative coordinates. Translate
    // the selected word only at the SRAM port, shared by all gather lanes.
    wire [7:0] a_base_word = a_chunk_base(rm, A_ONLY && RETAIN_A && multi_fit, k0[6]);
    wire fatal_now;
    assign cmd_ready = rst_n && state==IDLE;
    assign done = rst_n && state==DONE_PULSE;
    assign busy = rst_n && state!=IDLE && state!=DONE_PULSE && state!=FAILED;
    assign error = rst_n && error_code!=0;
    wire cmd_fire = cmd_valid && cmd_ready;
    wire flush = cmd_fire || fatal_now || state==FAILED;

    // Admission counts external handshakes. Written counts FIFO heads committed
    // to this frame. The final head must be the last liability of the frame.
    wire [9:0] frame_bytes = state==LOAD_A ? rm*rk : (A_ONLY ? kg*rn : rk*rn);
    wire [8:0] frame_words = 9'((frame_bytes+10'd3)>>2);
    wire [8:0] frame_limit = state==LOAD_A && A_ONLY ? 128 :
                             state==LOAD_B && A_ONLY ? 8 : 64;
    logic [8:0] accepted,written;
    wire admit = load && accepted<frame_words;
    wire [1:0] icount;
    wire [36:0] fd;
    wire loader_ready = rst_n && chunk_reserved && (!a_written || !b_written);
    wire load_head = loader_ready && icount!=0;
    // rv_fifo's synchronous clear also gates its pins combinationally. Keep the
    // external offers visible up to the abort edge; flush discards their epoch.
    assign ir = rst_n && admit && (icount<2 || load_head);
    rv_fifo #(.WIDTH(37),.DEPTH(2)) infifo(.clk,.rst_n,.clear(flush),
        .in_valid(iv && admit),.in_ready(),.in_data({ilast,ikeep,idata}),
        .out_valid(),.out_ready(loader_ready),.out_data(fd),.count(icount));
    wire final_word = written+1==frame_words;
    wire [3:0] expected_keep = !final_word || frame_bytes[1:0]==0 ? 4'hf :
                               (4'b0001<<frame_bytes[1:0])-1'b1;
    wire expected_last = state==LOAD_B && final_word && last_chunk && last_panel &&
                         (!A_ONLY || last_group);
    wire frame_error = load_head && {fd[36],fd[35:32]}!={expected_last,expected_keep};
    wire load_intent = load_head && !frame_error;
    wire write_request = load_intent && (!a_written || !A_ONLY);
    wire [9:0] write_word = operand_word(state==LOAD_B ? 8'd64 : a_base_word, written);

    // Each live byte has one destination. Issue each distinct word once, reserve
    // its fan-out lanes, and consume the registered SRAM output one edge later.
    logic [31:0] ram_q;
    logic [7:0] slab_a[0:31], slab_b[0:31];
    logic [127:0] required,remain;
    logic [6:0] read_index,response_index;
    logic response_valid;
    slab_tag_t response_tag;
    logic [31:0] reserved_a,reserved_b,have_a,have_b;
    wire [31:0] need_a,need_b,a_in_range,b_in_range;
    wire [31:0] read_a,read_b,return_a,return_b,stream_b;
    wire [10:0] a_byte[0:31],b_byte[0:31];
    wire [8:0] a_word[0:31],b_word[0:31];
    wire [5:0] stream_byte[0:31];
    for(genvar i=0;i<8;i++) begin : coords
        for(genvar t=0;t<4;t++) begin : k_lane
            localparam int A = 4*i+t;
            localparam int B = 8*t+i;
            assign need_a[A] = i<rm && t<kg;
            assign need_b[B] = i<rn && t<kg;
            assign a_byte[A] = 11'(i)*11'(rk)+11'(kb)+11'(t);
            assign b_byte[B] = (11'(kb)+t)*rn+i;
            assign a_word[A] = a_byte[A][10:2];
            assign b_word[B] = 9'd64+b_byte[B][10:2];
            assign a_in_range[A] = a_word[A]<(A_ONLY ? 128 : 64);
            assign b_in_range[B] = b_byte[B]<256;
            assign read_a[A] = need_a[A] && a_word[A]==9'(read_index);
            assign read_b[B] = !A_ONLY && need_b[B] && b_word[B]==9'(read_index);
            assign return_a[A] = need_a[A] && a_word[A]==9'(response_index);
            assign return_b[B] = !A_ONLY && need_b[B] && b_word[B]==9'(response_index);
            assign stream_byte[B] = t*rn+i;
            assign stream_b[B] = need_b[B] && 9'(stream_byte[B][5:2])==written;
        end
    end
    always_comb begin
        required='0;
        for(int i=0;i<32;i++) begin
            if(need_a[i] && a_in_range[i]) required[a_word[i][6:0]]=1;
            if(!A_ONLY && need_b[i] && b_in_range[i]) required[b_word[i][6:0]]=1;
        end
        read_index='0;
        for(int w=127;w>=0;w--) if(remain[w]) read_index=7'(w);
    end
    // Requests originate in the two owners' credits. Check the scheduler's
    // phase separately before granting either request on the shared port.
    wire read_request = |remain;
    assign ram_re = rst_n && gather && read_request && !fatal_now;
    assign ram_we = rst_n && load && write_request && !fatal_now;
    wire [9:0] read_word = operand_word(a_base_word, {2'b00,read_index});
    wire [6:0] operand_addr = ram_we ? write_word[6:0] : read_word[6:0];
    r4_operand_sram u_operand (
        .clk, .re(ram_re), .we(ram_we), .addr(operand_addr),
        .wmask(fd[35:32]), .wdata(fd[31:0]), .rdata(ram_q)
    );

    // A-only uses the B half of this slab as the stream destination. Padded
    // lanes are literal zero even if an earlier panel left nonzero SRAM bytes.
    always_ff @(posedge clk) begin
        if(rst_n && !fatal_now && state!=FAILED) begin
            for(int i=0;i<32;i++) begin
                if(state==PLAN) slab_a[i]<=0;
                else if(response_valid && return_a[i])
                    slab_a[i]<=ram_q[8*a_byte[i][1:0]+:8];
                if(!A_ONLY && state==PLAN) slab_b[i]<=0;
                else if(response_valid && return_b[i])
                    slab_b[i]<=ram_q[8*b_byte[i][1:0]+:8];
                else if(A_ONLY && state==LOAD_B && load_intent) begin
                    if(!need_b[i]) slab_b[i]<=0;
                    else if(stream_b[i]) slab_b[i]<=fd[8*stream_byte[i][1:0]+:8];
                end
            end
        end
    end

    logic [3:0] issue_ctx,retire_ctx;
    wire [3:0] last_ctx = {2'((rm-4'd1)>>1),2'((rn-4'd1)>>1)};
    function automatic logic [3:0] next_ctx(input logic [3:0] id,input logic [1:0] last_cn);
        if(id[1:0]==last_cn) return {id[3:2]+2'd1,2'b00};
        return id+1'b1;
    endfunction
    function automatic logic ctx_live(input logic [3:0] id, last_id);
        return id[3:2]<=last_id[3:2] && id[1:0]<=last_id[1:0];
    endfunction

    logic p0_live,p1_live;
    dot_tag_t p0_tag,p1_tag;
    logic [15:0] pending;
    logic [63:0] pipe_a,pipe_b;
    logic signed [17:0] sums[0:3];
    logic signed [31:0] accum[0:15][0:3];
    wire [31:0] b_column[0:1];
    for(genvar j=0;j<2;j++) begin : columns
        for(genvar t=0;t<4;t++) begin : byte_lane
            assign b_column[j][8*t+:8]=pipe_b[8*(2*t+j)+:8];
        end
    end
    wire signed [17:0] lane_sum[0:3];
    for (genvar u=0; u<4; u++) begin : dot_lanes
        r4_dot4 u_dot4 (.a(pipe_a[(u/2)*32+:32]), .b(b_column[u%2]), .sum(lane_sum[u]));
    end
    wire [3:0] overflow_lane;
    wire signed [32:0] updated[0:3];
    for(genvar u=0;u<4;u++) begin : add_lane
        wire signed [31:0] old_c = accum[p1_tag.ctx][u];
        assign updated[u] = $signed({old_c[31],old_c}) +
                            $signed({{15{sums[u][17]}},sums[u]});
        assign overflow_lane[u] = updated[u][32]!=updated[u][31];
    end

    // The C bank accepts a result each compute cycle. Both pipeline stages
    // have independent valid/ready enables, including when a consumer stalls.
    wire commit_ready = rst_n && compute && c_owned;
    wire p1_ready = !p1_live || commit_ready;
    wire p0_ready = !p0_live || p1_ready;
    wire issue_intent = state==ISSUE && p0_ready;
    wire commit_intent = p1_live && commit_ready;
    wire issue_fire = rst_n && issue_intent && !fatal_now;
    wire commit_fire = commit_intent && !fatal_now;
    wire [15:0] issue_bit = 16'b1<<issue_ctx;
    wire [15:0] p0_bit = p0_live ? 16'b1<<p0_tag.ctx : 0;
    wire [15:0] p1_bit = p1_live ? 16'b1<<p1_tag.ctx : 0;

    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            p0_live<=0; p1_live<=0; pending<=0;
            p0_tag<='0; p1_tag<='0;
        end else if(flush) begin
            p0_live<=0; p1_live<=0; pending<=0;
            p0_tag<='0; p1_tag<='0;
        end else begin
            if(p0_ready) begin
                p0_live<=issue_fire;
                if(issue_fire) p0_tag<={slab_tag,issue_ctx};
            end
            if(p1_ready) begin
                p1_live<=p0_live;
                if(p0_live) p1_tag<=p0_tag;
            end
            pending<=(pending & ~(commit_fire ? p1_bit : 16'b0)) |
                                  (issue_fire ? issue_bit : 16'b0);
        end
    end
    always_ff @(posedge clk) begin
        if(issue_fire) begin
            for(int lane=0;lane<2;lane++) for(int t=0;t<4;t++) begin
                pipe_a[8*(4*lane+t)+:8]<=slab_a[4*(2*issue_ctx[3:2]+lane)+t];
                pipe_b[8*(2*t+lane)+:8]<=slab_b[8*t+2*issue_ctx[1:0]+lane];
            end
        end
        if(p1_ready && p0_live && rst_n && !flush)
            for(int u=0;u<4;u++) sums[u]<=lane_sum[u];
        if(rst_n && state==CLEAR_C && !fatal_now) begin
            for(int ctx=0;ctx<16;ctx++) for(int u=0;u<4;u++) accum[ctx][u]<=0;
        end else if(commit_fire)
            for(int u=0;u<4;u++) accum[p1_tag.ctx][u]<=updated[u][31:0];
    end

    logic [3:0] oi,oj;
    wire pack_last = oi+1==rm && oj+1==rn;
    wire [3:0] pack_ctx = {oi[2:1],oj[2:1]};
    wire [1:0] pack_lane = {oi[0],oj[0]};
    wire pack_ready;
    wire [36:0] out_packet;
    wire [3:0] ocount;
    rv_fifo #(.WIDTH(37),.DEPTH(8)) outfifo(.clk,.rst_n,.clear(flush),
        .in_valid(state==PACK),.in_ready(pack_ready),
        .in_data({last_panel && pack_last,4'hf,accum[pack_ctx][pack_lane]}),
        .out_valid(),.out_ready(ordy),.out_data(out_packet),.count(ocount));
    assign ov = busy && ocount!=0;
    assign {olast,okeep,od} = out_packet;

    // First-fault selection uses pre-edge reservations, never a DMA cursor.
    // An orphan, contradictory ownership, or an output FIFO credit fault has
    // no unique descriptor (queued outputs can belong to an earlier panel).
    logic illegal_state;
    always_comb begin
        case(state)
            IDLE,CLEAR_C,RESERVE,LOAD_A,LOAD_B,PLAN,READ_WORDS,ISSUE,RETIRE,
            PACK,WAIT_LAST,DONE_PULSE,FAILED: illegal_state=0;
            default: illegal_state=1;
        endcase
    end
    wire geometry_bad = busy && (!valid_dims(md,nd,kd) || 16'(m0)>=md || 16'(n0)>=nd ||
        16'(k0)>=kd || {1'b0,kb}>=rk || m0[2:0]!=0 || n0[2:0]!=0 || k0[KB_W-1:0]!=0 || kb[1:0]!=0);
    wire reuse_bad = state==CLEAR_C && strip_a_retained &&
        (!A_ONLY || !RETAIN_A || !multi_fit || n0==0 || !a_written ||
         chunk_desc.owner.panel+1!=owner.panel || chunk_desc.rm!=rm ||
         chunk_desc.owner.chunk!=2'(kd>64) ||
         chunk_desc.rk!=7'(kd>64 ? kd-64 : kd));
    wire port_fault = (read_request && (!gather || write_request)) || (write_request && !load);
    wire ownership_fault = (chunk_phase && !chunk_matches) ||
        (state==CLEAR_C && (c_owned || chunk_reserved)) ||
        (state==RESERVE && (!c_matches || chunk_reserved || a_written || b_written)) ||
        (state==PACK && !c_matches) || (slab_valid!=(gather || compute)) ||
        (slab_valid && slab_tag.owner!=chunk_desc.owner);
    wire orphan = (!load && icount!=0) || (!busy && ocount!=0) ||
                  (state==WAIT_LAST && ocount==0) || (response_valid && !gather) ||
                  (!compute && (p0_live || p1_live || pending!=0));
    wire unattributed_fault = illegal_state || geometry_bad || reuse_bad || port_fault ||
                              ownership_fault || orphan || ocount>8;
    wire loader_fault = load && (accepted>frame_words || written>accepted || icount>2 ||
        ({1'b0,written}+10'(icount))!={1'b0,accepted} || frame_words==0 || frame_words>frame_limit ||
        (load_head && (written>=frame_words || (final_word && (icount!=1 || accepted!=frame_words)))) ||
        (write_request && (written>=frame_limit || write_word>=128)) ||
        (state==LOAD_A ? (a_written || b_written) : (!a_written || b_written)) ||
        (A_ONLY && state==LOAD_B && load_intent && (stream_b==0 || |(stream_b & have_b))));
    wire reader_fault = (state==PLAN || gather || compute) &&
        (!a_written || !b_written || |(need_a & ~a_in_range) ||
         (!A_ONLY && |(need_b & ~b_in_range)) || (slab_valid && slab_tag!=group_tag) ||
         (state==PLAN && A_ONLY && have_b!=need_b));
    wire issue_read_fault = read_request && (read_word>=128 || !remain[read_index] || !required[read_index] ||
        (read_a|read_b)==0 || |(read_a & have_a) || |(read_b & have_b) ||
        (response_valid && (|(read_a & reserved_a) || |(read_b & reserved_b))));
    wire response_fault = response_valid && (response_tag!=slab_tag || remain[response_index] ||
        (reserved_a|reserved_b)==0 || return_a!=reserved_a || return_b!=reserved_b ||
        |(return_a & have_a) || |(return_b & have_b));
    wire missing_lanes = gather && remain==0 && (!response_valid ||
        (have_a|return_a)!=need_a || (have_b|return_b)!=need_b);
    wire pipeline_fault = compute && (have_a!=need_a || have_b!=need_b ||
        pending!=(p0_bit|p1_bit) || |(p0_bit & p1_bit) ||
        (issue_intent && (!ctx_live(issue_ctx,last_ctx) || pending[issue_ctx])) ||
        (p0_live && (p0_tag.slab!=slab_tag || !ctx_live(p0_tag.ctx,last_ctx))) ||
        (p1_live && (p1_tag.slab!=slab_tag || !ctx_live(p1_tag.ctx,last_ctx) ||
                     p1_tag.ctx!=retire_ctx || |overflow_lane ||
                     (p1_tag.ctx==last_ctx && (state!=RETIRE || p0_live)))) ||
        (state==RETIRE && !p0_live && (!p1_live || p1_tag.ctx!=last_ctx)));
    wire pack_fault = state==PACK && (oi>=rm || oj>=rn);
    wire internal_error = unattributed_fault || loader_fault || reader_fault ||
                          issue_read_fault || response_fault || missing_lanes || pipeline_fault || pack_fault;
    assign fatal_now = rst_n && state!=FAILED && (internal_error || frame_error);
    wire known_fault_tag = !unattributed_fault &&
                           ((chunk_phase && chunk_matches) || (state==PACK && c_matches));

    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            state<=IDLE; error_code<=0; native_tag_valid<=0; native_panel<='1; native_chunk<='1;
            md<=0; nd<=0; kd<=0; m0<=0; n0<=0; k0<=0; kb<=0;
            accepted<=0; written<=0; strip_a_retained<=0; a_written<=0; b_written<=0;
            chunk_reserved<=0; chunk_desc<='0; c_owned<=0; c_panel<=0;
            slab_valid<=0; slab_tag<='0; remain<=0; have_a<=0; have_b<=0;
            response_valid<=0; response_tag<='0; response_index<=0; reserved_a<=0; reserved_b<=0;
            issue_ctx<=0; retire_ctx<=0; oi<=0; oj<=0;
        end else if(fatal_now) begin
            state<=FAILED; error_code<=internal_error ? 4'd3 : 4'd2;
            native_tag_valid<=known_fault_tag;
            native_panel<=known_fault_tag ? {4'd0,(state==PACK ? c_panel : chunk_desc.owner.panel)} : 8'hff;
            native_chunk<=known_fault_tag && chunk_phase ? {6'd0,chunk_desc.owner.chunk} : 8'hff;
            accepted<=0; written<=0; strip_a_retained<=0; a_written<=0; b_written<=0;
            chunk_reserved<=0; c_owned<=0; slab_valid<=0; response_valid<=0;
            remain<=0; have_a<=0; have_b<=0; reserved_a<=0; reserved_b<=0;
        end else if(state!=FAILED) begin
            response_valid<=ram_re;
            if(ram_re) begin
                remain[read_index]<=0; response_index<=read_index; response_tag<=slab_tag;
                reserved_a<=read_a; reserved_b<=read_b;
            end
            if(response_valid) begin
                have_a<=have_a | return_a; have_b<=have_b | return_b;
            end
            if(iv && ir) accepted<=accepted+1'b1;
            if(load_intent) written<=written+1'b1;
            if(commit_fire) retire_ctx<=next_ctx(retire_ctx,last_ctx[1:0]);

            case(state)
                IDLE: if(cmd_fire) begin
                    if(!valid_dims(m,n,k)) error_code<=1;
                    else begin
                        md<=m; nd<=n; kd<=k; m0<=0; n0<=0; k0<=0; kb<=0;
                        strip_a_retained<=0; error_code<=0; state<=CLEAR_C;
                    end
                end
                CLEAR_C,RESERVE: begin
                    if(state==CLEAR_C) begin c_owned<=1; c_panel<=owner.panel; end
                    chunk_reserved<=1; chunk_desc<=descriptor;
                    a_written <= strip_a_retained;
                    b_written <= 0;
                    state <= strip_a_retained ? LOAD_B : LOAD_A;
                end
                LOAD_A,LOAD_B: if(load_intent) begin
                    if(A_ONLY && state==LOAD_B) have_b<=have_b | stream_b;
                    if(final_word) begin
                        accepted<=0; written<=0;
                        if(state==LOAD_A) begin a_written<=1; state<=LOAD_B; end
                        else begin b_written<=1; state<=PLAN; end
                    end
                end
                PLAN: begin
                    slab_valid<=1; slab_tag<=group_tag; remain<=required;
                    have_a<=0; if(!A_ONLY) have_b<=0;
                    issue_ctx<=0; retire_ctx<=0; state<=READ_WORDS;
                end
                READ_WORDS: if(remain==0 && response_valid) state<=ISSUE;
                ISSUE: if(issue_fire) begin
                    if(issue_ctx==last_ctx) state<=RETIRE;
                    else issue_ctx<=next_ctx(issue_ctx,last_ctx[1:0]);
                end
                RETIRE: if(commit_fire && p1_tag.ctx==last_ctx) begin
                    slab_valid<=0; have_a<=0; have_b<=0;
                    if(!last_group) begin
                        kb<=kb+4;
                        if(A_ONLY) begin b_written<=0; state<=LOAD_B; end
                        else state<=PLAN;
                    end else begin
                        chunk_reserved<=0; b_written<=0;
                        a_written<=last_chunk && retain_next;
                        if(!last_chunk) begin k0<=k0+8'(TK); kb<=0; state<=RESERVE; end
                        else begin oi<=0; oj<=0; state<=PACK; end
                    end
                end
                PACK: if(pack_ready) begin
                    if(pack_last) begin
                        c_owned<=0;
                        if(last_panel) state<=WAIT_LAST;
                        else begin
                            k0<=0; kb<=0; state<=CLEAR_C;
                            strip_a_retained <= retain_next;
                            if(last_col) begin n0<=0; m0<=m0+8; end
                            else n0<=n0+8;
                        end
                    end else if(oj+1==rn) begin oj<=0; oi<=oi+1'b1; end
                    else oj<=oj+1'b1;
                end
                WAIT_LAST: if(ov && ordy && olast) state<=DONE_PULSE;
                DONE_PULSE: state<=IDLE;
                default: ;
            endcase
        end
    end
endmodule
