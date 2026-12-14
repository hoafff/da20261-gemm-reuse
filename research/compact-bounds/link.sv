// Arbitrary requester on the production SoC. Every output of a black box
// is unconstrained. No fairness assumptions on the CPU or on the core.
module link(input wire clk, input wire [304:0] env);
    logic sys_rst_n=0;
    logic reset_seen=0;
    always @(posedge clk) begin
        reset_seen<=1;
        sys_rst_n<=reset_seen;
    end
    wire irq_gemm;
    r4_soc #(.A_ONLY(1), .RETAIN_A(1), .DMA_E1(1)) dut(.*);
    wire run = dut.live && !dut.fatal_edge;
    wire fire = dut.dreq && dut.dready;
    wire wait_r = dut.reader.waiting;
    wire wait_w = dut.writer.pending;
    wire token = dut.dma_held || dut.dma_debt;
    wire denial = run && dut.dreq && !dut.dready;
    wire event_seen = dut.cmd_fire || (dut.iv && dut.ir) || (dut.ov && dut.ordy)
                     || fire || dut.drv || dut.control.sample_done;
    `include "shell.svh"
    logic fresh=0, prev_drain=0;
    wire drain = dut.control.state==5;
    wire halted = dut.control.state==6;
    always @(posedge clk) begin
        fresh <= dut.rst_n;
        prev_drain <= dut.rst_n && drain;
        if (dut.rst_n) begin
            assert(shell);
            if(dut.launch) assert(!dut.cmd);
            if(fresh && $past(dut.complete))
                assert(dut.control.state==3 && !dut.lock && dut.control.pending[0]);
            if(fresh && $past(dut.fatal_edge))
                assert((drain || halted) && dut.lock && dut.control.pending[1]);
            if(prev_drain) assert(halted || (drain && dut.dma_quiet_next));
            if(fresh && $past(drain && dut.dma_quiet_next)) assert(halted);
            if(halted) assert(!token && dut.quiet);
            cover(prev_drain && halted);
            assert(dut.control.progress == event_seen);
            if (dut.control.measuring && !dut.live) assert(dut.cmd);
            if (run && dut.dreq && !dut.dready) assert(!dut.complete);
            if(dut.launch) assert(dut.cmd_ready && !dut.slot_full && dut.quiet && !dut.lock);
            if(!dut.lock) assert(!dut.cmd);
            if(dut.control.measuring) begin
                assert(!dut.halt && dut.lock);
                assert(dut.m>=1 && dut.m<=32 && dut.n>=1 && dut.n<=32 && dut.k>=1 && dut.k<=128);
                assert(dut.control.total==dut.writer.panels && dut.control.total>0 && dut.control.total<=16);
                assert(dut.control.watch_limit==0 || dut.control.watch_limit>=4096);
                assert(!dut.live || dut.control.streams_started);
                if(dut.native_done && !dut.fatal_edge) assert(dut.control.sample_done);
            end
            if(run) begin
                assert(!dut.bad_meta && !dut.native_cancel && !dut.native_err);
                if(dut.control.done_seen && dut.cmd_ready && !dut.core_busy && dut.reader_end
                   && !dut.slot_full && dut.committed==dut.control.total && !event_seen)
                    assert(dut.complete);
                if(dut.slot_full && !wait_w && !token) assert(dut.wr_take);
                if (dut.wr_take) assert(!dut.rd_take);
                if (dut.wr_ok && dut.writer.held_panel_end &&
                    dut.writer.write_panel==dut.committed && dut.writer.write_q==dut.writer.ack_words)
                    assert(dut.panel_ack);
                assert(!dut.halt && dut.lock && dut.control.streams_started && !dut.cmd);
                assert(dut.dma_debt==dut.drv);
                assert(!dut.dma_orphan && !dut.derr);
                assert(!(dut.dma_debt && dut.dma_held));
                assert((wait_r || wait_w)==token && !(wait_r && wait_w));
                assert(!dut.wr_ok || wait_w);
                assert(!dut.rd_ok || wait_r);
                assert(!dut.wr_take || dut.wr_want);
                assert(!dut.rd_take || dut.rd_want);
                assert(!dut.dma_held || (dut.dreq && dut.dready));
                if(!event_seen) begin
                    assert(!token);
                    if (dut.rd_want || dut.slot_full) assert(denial);
                    if (!dut.dreq) assert(!dut.rd_want && !dut.slot_full && !dut.wr_want);
                end
                if (fresh && $past(denial)) assert(fire);
                if (fresh && $past(run)) begin
                    assert(dut.m==$past(dut.m) && dut.n==$past(dut.n) && dut.k==$past(dut.k));
                end
            end
            if (fresh && $past(denial)) begin
                assert(fire && dut.dma_held);
                assert(dut.daddr==$past(dut.daddr) && dut.dwr==$past(dut.dwr));
                if (dut.dwr) assert(dut.ddata==$past(dut.ddata));
            end
            if(fresh && $past(run && fire)) assert(dut.drv);
            if(fresh && $past(run && dut.control.sample_done)) assert(dut.control.done_seen);
            if(fresh && $past(run && dut.outfire && dut.olast)) assert(dut.control.expected_done);
            if(fresh && $past(dut.launch)) begin
                assert(dut.cmd && !dut.live && dut.lock && !dut.halt);
                assert(dut.control.watch_count==0);
            end
            if(fresh && $past(dut.start_streams)) begin
                assert(dut.live && !dut.slot_full && !wait_r && !wait_w);
                assert(dut.reader.state==1 && dut.committed==0);
            end
            if(fresh && $past(run && !dut.complete)) assert(dut.live);
            cover(dut.launch);
            cover(dut.start_streams);
            cover(run && dut.complete);
            cover(run && wait_r && dut.rd_ok);
            cover(run && wait_w && dut.wr_ok);
            cover(run && dut.drv && fire);
            cover(fresh && $past(denial) && run && fire);
        end
    end
endmodule
