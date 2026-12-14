// Universal base and step obligations. Initial RTL state is arbitrary.
// 'link' supplies bus facts for every trace of the surrounding logic.
// No assumption of progress, eventual completion, or exclusion of timeout.
module global_check(input wire clk, input wire sys_rst_n, input wire [304:0] env);
    wire irq_gemm;
    r4_soc #(.A_ONLY(1), .RETAIN_A(1), .DMA_E1(1)) dut(.*);
    localparam IDLE=0, CLEAR=1, A=2, B=3, PLAN=4, READS=5, ISSUE=6, RETIRE=7,
               PACK=8, WAIT_LAST=9, DONE=10, FAILED=11, RESERVE=12;
    localparam CREDIT=1, GATHER=2, EMIT=3, END_JOB=4;
    wire [3:0] s=dut.core.state;
    wire [2:0] r=dut.reader.state;
    wire load=s==A || s==B;
    wire [1:0] ic=dut.core.icount;
    wire [3:0] oc=dut.core.ocount;
    wire [4:0] pa=dut.writer.p_accept, pc=dut.committed, total=dut.control.total;
    wire [5:0] wm=dut.writer.m0, wn=dut.writer.n0;
    wire [2:0] pn=dut.writer.pn_count;
    wire wf=dut.slot_full;
    wire ready=dut.rst_n;
    wire live=dut.live;
    wire pending=dut.control.state==1;
    wire measuring=ready && (live || pending);
    wire healthy=measuring && !dut.fatal_edge && !dut.core.fatal_now;
    wire normal=healthy && live;
    wire tick=dut.control.progress || dut.complete;
    wire silent=healthy && !tick;
    wire incoming=dut.iv && dut.ir;
    wire last_in=dut.core.fd[36];
    wire last_group=dut.core.last_group;
    wire last_chunk=dut.core.last_chunk;
    wire last_panel=dut.core.last_panel;
    wire [3:0] issue=dut.core.issue_ctx;
    // Each live row spans <=4 consecutive bytes. Every word it touches
    // contains the first or last byte. Retiring a read reserves at least
    // one previously uncovered endpoint, even with arbitrary 'required'.
    wire [31:0] missing = dut.core.need_a & ~dut.core.have_a &
                          ~(dut.core.response_valid ? dut.core.reserved_a : 32'd0);
    logic [7:0] remain_cost;
    always_comb begin
        remain_cost=0;
        for(int j=0;j<8;j++) begin
            remain_cost += 8'(missing[4*j]);
            case (dut.core.kg)
                2: remain_cost += 8'(missing[4*j+1]);
                3: remain_cost += 8'(missing[4*j+2]);
                4: remain_cost += 8'(missing[4*j+3]);
                default: ;
            endcase
        end
    end
    wire [31:0] wc=dut.control.watch_count, wl=dut.control.watch_limit;
    wire token=dut.dma_debt || dut.dma_held;
    // Consequences proved by ABC PDR on the enclosing shell with arbitrary core.
    `include "shell.svh"
    // A last marker in the circular FIFO can only be the tail in WAIT_LAST.
    wire [2:0] rp=dut.core.outfifo.rd_ptr;
    wire [2:0] wp=dut.core.outfifo.wr_ptr;
    wire [7:0] tag_ok;
    for (genvar i=0;i<8;i++) begin
        wire [2:0] offset=3'(i)-rp;
        assign tag_ok[i]=offset>=oc ||
            (dut.core.outfifo.data[i][36]==(s==WAIT_LAST && 4'(offset)+4'd1==oc));
    end
    wire out_ok = oc<=8 && wp==rp+oc[2:0] && (&tag_ok) &&
                  (s!=WAIT_LAST || oc!=0);
    wire clean = load || (!dut.core.accepted && !dut.core.written);
    wire in_ok = (!load || dut.core.written<dut.core.frame_words) && ic<=1 && dut.core.infifo.wr_ptr==(dut.core.infifo.rd_ptr ^ ic[0]) &&
                 (load || (ic==0 && dut.core.accepted==0 && dut.core.written==0));
    wire end_expected=load ? (ic==1 && last_in) :
                       (s>=PLAN && s<=RETIRE) ? (last_group && last_chunk && last_panel) :
                       s==PACK ? last_panel : (s==WAIT_LAST || s==DONE || s==IDLE);
    wire stream_ok = (!dut.reader.waiting || (r==GATHER && !dut.reader.hit)) && r>=CREDIT && r<=END_JOB && dut.reader_end==end_expected &&
                     (r!=EMIT || dut.ilast==(dut.reader.end_frame && dut.reader_b &&
                                     dut.reader.final_k && dut.reader.final_p));
    wire writer_ok = dut.writer.i<8 && dut.writer.j<8 && (pa!=total || (dut.writer.i==0 && dut.writer.j==0)) &&
                    (!dut.writer.pending || wf) && pa<=total && (wf && dut.writer.held_panel_end ?
                    pa==pc+5'd1 : pa==pc) && pc<=total &&
                    (!wf || (dut.writer.write_panel==pc && dut.writer.write_q==dut.writer.ack_words)) &&
                    (pa==total || (wm[2:0]==0 && wn[2:0]==0 && wm<dut.m && wn<dut.n &&
                     pa==((wm>>3)*pn+(wn>>3)))) &&
                    ((pa==total)==(s==DONE || s==IDLE));
    wire core_ok = s!=FAILED && dut.core.md==dut.m && dut.core.nd==dut.n && dut.core.kd==dut.k &&
                   (s!=IDLE || dut.control.done_seen) &&
                   (s!=DONE || dut.control.expected_done) &&
                   (!(s==ISSUE || s==RETIRE) || dut.core.c_owned);
    wire inv = in_ok && out_ok && stream_ok && writer_ok && core_ok;
    // A rank on edges without an external progress event. Leave room for a
    // single denied RAM offer. Invalid phases are checked, never assumed away.
    logic [7:0] rank;
    always_comb begin
        rank=0;
        if (silent) begin
            if (dut.dreq) rank=1;
            else case(s)
                CLEAR,RESERVE: rank=7;
                A,B: rank=ic!=0 ? 8'd44 : r==CREDIT ? 8'd6 : 8'd5-dut.reader.lane;
                PLAN: rank=43;
                READS: rank=26+remain_cost;
                ISSUE: rank=25-issue;
                RETIRE: rank=8+dut.core.p0_live;
                PACK: rank=2;
                default: rank=0;
            endcase
        end
    end
    // Count capacity already traversed, padding each panel to 512 input
    // beats (two A frames of 128 plus 32 B groups of eight words).
    wire [8:0] frame_pos = (s==CLEAR || s==RESERVE || s==A) ? dut.core.accepted :
                            (s==B) ? 9'd128+9'(dut.core.kb[5:2])*9'd8+dut.core.accepted :
                            (s>=PLAN && s<=RETIRE) ? 9'd136+9'(dut.core.kb[5:2])*9'd8 : 9'd256;
    wire [13:0] input_count = {1'b0,dut.core.m0[4:3],dut.core.n0[4:3],dut.core.k0[6],8'b0}
                                + 14'(frame_pos);
    wire [10:0] output_count = {pa,dut.writer.i[2:0],dut.writer.j[2:0]};
    wire [1:0] reader_credit = dut.reader.hit ? 3 :
        dut.reader.waiting ? (dut.dma_debt ? 2 : 1) : 0;
    wire [3:0] input_pos = r==EMIT ? 12 : r==GATHER ?
                                4'(dut.reader.lane)*4'd3+4'(reader_credit) : 0;
    wire [1:0] slot_pos = !wf ? 3 : !dut.writer.pending ? 0 : dut.dma_held ? 1 : 2;
    // An input (output) beat may reset at most 12 (3) substeps. Count
    // native done separately. None of these counters can wrap in this domain.
    wire [17:0] job_pos = 18'(input_count)*18'd13 + 18'(input_pos) +
                           18'(output_count)*18'd4 + 18'(slot_pos) + 18'(dut.control.done_seen);
    // Simultaneous induction (watchdog + silent countdown).
    wire budget = wc<=44 && wc+32'(rank)<=44;
    // In all normal transitions, (job_pos, 44-rank) increases strictly.
    // Lexicographic comparison avoids wide constant multiplication.
    wire [25:0] order = {job_pos,8'd44-rank};
    logic fresh=0;
    always @(posedge clk) begin
        fresh<=1;
        if (!ready) assert(clean);
        if (fresh && ready && $past(clean)) assert(clean);
        if(fresh && ready && $past(ready)) begin
            if($past(dut.launch && !dut.cmd)) assert(pending && (dut.cmd_fire || dut.fatal_edge));
            if ($past(dut.launch && !dut.cmd)) assert(wc==0);
            if ($past(pending && dut.cmd_fire && !dut.fatal_edge)) assert(live);
            if($past(dut.launch && !dut.cmd && !dut.core.fatal_now)) begin
                assert(pending && dut.cmd_fire && wc==0);
            end
            if($past(pending && dut.cmd_fire && healthy && shell && clean && wc==0) && healthy) begin
                assert(live && inv && budget);
            end
            cover($past(dut.launch && !dut.cmd) && pending && dut.cmd_fire && healthy);
            cover($past(pending && dut.cmd_fire && healthy && shell && clean && wc==0) && normal && inv);
            if($past(normal && shell && inv && !dut.complete) && normal && shell) begin
                cover(silent && $past(silent));
                cover($past(dut.control.progress && !incoming && !dut.outfire) && !tick);
                if($past(budget)) assert(budget);
                assert(in_ok);
                assert(out_ok);
                assert(stream_ok);
                assert(writer_ok);
                assert(core_ok);
                if($past(silent)) assert(rank<$past(rank));
                assert(input_count>=$past(input_count));
                assert(output_count>=$past(output_count));
                if ($past(incoming)) assert(input_count>$past(input_count));
                if ($past(dut.outfire)) assert(output_count>$past(output_count));
                assert(job_pos>=$past(job_pos));
                assert(order>$past(order));
                if ($past(tick)) assert(job_pos>$past(job_pos));
                if ($past(s==READS && dut.core.remain!=0))
                    assert(dut.core.remain==($past(dut.core.remain) & ~(128'b1<<$past(dut.core.read_index))));
                if ($past(s==PLAN)) assert(dut.core.remain==$past(dut.core.required));
                if ($past(s!=READS && s!=PLAN)) assert(s!=READS);
            end
            // This contract must also hold on entry to an error state.
            if($past(normal && inv && shell && s==READS && dut.core.remain==0))
                assert(s==ISSUE);
            if($past(normal && inv && shell && budget && !dut.complete))
                assert(live && wc<=44);
            if($past(measuring && wc<=44 && !dut.fatal_edge && !dut.complete))
                assert(wc<=45);
            if($past(measuring && wc<=45 && !dut.fatal_edge && !dut.complete))
                assert(wc<=46);
            if($past(measuring && dut.core.fatal_now && !dut.fatal_edge && !dut.complete))
                assert(dut.fatal_edge);
            if($past(measuring && wc<4095 && !dut.fatal_edge && !dut.complete))
                assert(wc==($past(dut.control.progress || wl==0) ? 0 : $past(wc)+1));
        end
        assert(measuring==dut.control.measuring);
        if(normal && shell && inv) begin
            assert(input_count<=8192 && output_count<=1024);
            assert(job_pos<=110608);
            assert(rank<=44);
            if(silent) assert(rank>=1);
            cover(silent && rank==44);
            cover(tick && wl==0 && dut.drv && dut.dreq && dut.dready);
            if(silent && !dut.dreq) assert(!wf && !dut.ov);
            if (s==PLAN) assert(dut.core.rm>=1 && dut.core.rm<=8 && dut.core.rk>=1 &&
                    dut.core.rk<=64 && dut.core.kg>=1 && dut.core.kg<=4 && dut.core.kb[1:0]==0);
            if (s==ISSUE) assert(dut.core.issue_fire);
            if (s==READS && dut.core.remain!=0) assert(dut.core.remain[dut.core.read_index]);
            cover(silent && s==READS && dut.core.remain!=0);
            cover(silent && s==B && last_in && ic==1);
            cover(silent && s==RETIRE && !last_group && !dut.core.p0_live);
            cover(silent && s==RETIRE && last_group && !last_chunk && !dut.core.p0_live);
            cover(silent && s==PACK && dut.core.pack_last && !last_panel);
            cover(s==WAIT_LAST && dut.outfire && dut.olast);
            cover(s==IDLE && dut.complete);
            cover(silent && dut.dreq);
        end
        if(measuring && shell && wc<4095) assert(!dut.control.timeout_event);
    end
endmodule
