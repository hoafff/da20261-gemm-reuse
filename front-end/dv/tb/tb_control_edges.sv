`timescale 1ns/1ps
// Controller boundary. The RAM peer below accounts for the pre-edge offer and
// debt independently. Writer ACKs and metadata are stimuli, not DUT probes.
module tb_control_edges #(parameter bit EXPERIMENT=0);
    // K=65 ends in chunk 2 for TK32, chunk 1 for TK64.
    localparam int END_CHUNK = EXPERIMENT ? 1 : 2;
    bit clk;
    always #5 clk = !clk;
    bit rst_n, sel, enable, wr;
    bit [11:0] addr;
    bit [31:0] wd;
    bit [3:0] strb;
    wire [31:0] rd, a, b, c, end_a, end_b, end_c;
    wire [15:0] m, n, k;
    wire err, ready, irq, cmd, live, lock, halt, launch, complete, fatal_edge;
    bit cmd_ready, core_busy, native_done, native_err, native_tag_valid;
    bit [3:0] native_code;
    bit [7:0] native_panel, native_chunk, in_panel, in_chunk, stream_panel;
    bit cpu_debt, slot_full, reader_end, reader_b, infire, outfire, olast, in_stall, out_stall;
    bit [3:0] ikeep, okeep;
    bit meta_bad, last_ack, panel_ack;
    bit [4:0] committed;

    bit dreq, dready, dwr, drv, rsp_error, ambiguous, raw_error_injection;
    bit dma_held, dma_debt, dma_agu_bad, agu_addr_valid;
    bit [31:0] bus_addr, saved_addr;
    bit [7:0] bus_panel, bus_chunk, saved_panel, saved_chunk;
    bit saved_write;
    wire dma_orphan = ambiguous || (drv && !dma_debt);
    wire retires = dma_debt && drv && !ambiguous;
    wire held_after = dreq && !dready;
    wire debt_after = (dma_debt && !retires) || (dreq && dready);
    wire quiet = !dreq && !dma_held && !dma_debt;
    wire dma_quiet_next = !held_after && !debt_after;
    wire data_fault = (retires && rsp_error) || raw_error_injection;
    wire fault_write = data_fault && saved_write;
    wire [31:0] fault_addr = saved_addr;
    wire use_saved = (dma_debt || dma_held) && !dma_agu_bad;
    wire dma_diag_valid = dma_agu_bad ? agu_addr_valid : use_saved || dreq;
    wire dma_diag_write = use_saved ? saved_write : dwr;
    wire dma_diag_accepted = dma_debt && use_saved;
    wire [31:0] dma_diag_addr = use_saved ? saved_addr : bus_addr;
    wire [7:0] dma_diag_panel = use_saved ? saved_panel : bus_panel;
    wire [7:0] dma_diag_chunk = use_saved ? saved_chunk : bus_chunk;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            dma_held<=0; dma_debt<=0;
            saved_write<=0; saved_addr<=0; saved_panel<=0; saved_chunk<=0;
        end else begin
            dma_held<=held_after; dma_debt<=debt_after;
            if (dreq && !dma_held && (!dma_debt || retires)) begin
                saved_write<=dwr; saved_addr<=bus_addr;
                saved_panel<=bus_panel; saved_chunk<=bus_chunk;
            end
        end
    end
    r4_control #(.EXPERIMENT(EXPERIMENT)) ctl(.*);

    int incidents=0, completions=0, phase_mask=0, cmd_fires=0, jobs=0;
    always @(posedge clk) begin
        if (rst_n && cmd && cmd_ready) cmd_fires++;
        if (complete) completions++;
        if (launch) jobs++;
    end
    task automatic tick;
        @(posedge clk); #1;
    endtask
    task automatic idle_bus;
        sel=0; enable=0; wr=0; addr=0; wd=0; strb=0;
    endtask
    task automatic setup(input bit write_op, input int offset, value=0);
        sel=1; enable=0; wr=write_op; addr=12'(offset); wd=value; strb=write_op ? 15 : 0;
    endtask
    task automatic transfer(input bit write_op, input int offset, value=0, expect_rd=0,
                            input bit expect_err=0);
        setup(write_op,offset,value); tick(); enable=1; #1;
        if (!ready || err!==expect_err || rd!==expect_rd)
            $fatal(1,"APB offset=%h err=%d/%d rd=%h/%h",offset,err,expect_err,rd,expect_rd);
        tick(); idle_bus();
    endtask
    task automatic read32(input int offset, value);
        transfer(0,offset,0,value);
    endtask
    task automatic write32(input int offset, value);
        transfer(1,offset,value);
    endtask
    task automatic reset_ctl;
        rst_n=0; idle_bus();
        cmd_ready=1; core_busy=0; native_done=0; native_err=0; native_code=0;
        native_tag_valid=0; native_panel=4; native_chunk=1;
        stream_panel=0; in_panel=5; in_chunk=8'(END_CHUNK); cpu_debt=0;
        slot_full=0; reader_end=0; reader_b=0; infire=0; outfire=0; olast=0;
        in_stall=0; out_stall=0; ikeep=0; okeep=15;
        dreq=0; dready=1; dwr=0; drv=0; rsp_error=0; ambiguous=0; raw_error_injection=0;
        bus_addr='h1010; bus_panel=2; bus_chunk=8'(END_CHUNK); agu_addr_valid=0; dma_agu_bad=0;
        last_ack=0; panel_ack=0; committed=0; meta_bad=0;
        tick(); tick(); rst_n=1;
    endtask
    task automatic admit(input int limit=0, sm=9, sn=17, sk=65);
        reset_ctl();
        write32(32,sm); write32(36,sn); write32(40,sk); write32(56,limit);
        write32(24,1); cmd_ready=0;
        #1;
        if (!cmd || !lock || live || ctl.watch_count!=0 || ctl.counters[0]!=1)
            $fatal(1,"admission");
    endtask
    task automatic activate;
        cmd_ready=1; tick();
        if (!live || cmd || ctl.watch_count!=0) $fatal(1,"active command handshake");
    endtask

    // All expected fields below come from the test schedule. Check the whole
    // tuple and the registered state immediately after the detecting edge.
    function automatic logic [31:0] info(input int source, native, flags, phase, panel, chunk);
        return (chunk<<24) | (panel<<16) | (phase<<12) | (flags<<8) | (native<<4) | source;
    endfunction
    task automatic check_fault(input int code, address, detail, input bit liability);
        #1;
        if (ctl.err_code!==8'(code) || ctl.err_addr!==address || ctl.err_info!==detail ||
            ctl.state!==(liability ? 3'd5 : 3'd6) || !halt || !lock || live || complete ||
            ctl.pending!==2 || fatal_edge)
            $fatal(1,"fatal code=%h/%h addr=%h/%h info=%h/%h state=%d liability=%d pending=%h",
                   ctl.err_code,code,ctl.err_addr,address,ctl.err_info,detail,ctl.state,liability,ctl.pending);
        incidents++;
    endtask
    task automatic expect_fatal_edge;
        #1;
        if (!fatal_edge || complete) $fatal(1,"event did not win before rising edge");
        tick();
    endtask
    task automatic wait_min_minus_one;
        repeat(4095) tick();
        if (ctl.watch_count!==4095) $fatal(1,"4095 real idle edges, count=%h",ctl.watch_count);
    endtask

    task automatic pending_timeout;
        int handshakes;
        logic [63:0] cycles;
        admit(4096);
        handshakes=cmd_fires;
        // Complete a real APB read during the interval. Its two edges count.
        read32(28,'h121);
        repeat(4093) tick();
        if (ctl.watch_count!==4095) $fatal(1,"APB reset watchdog");
        expect_fatal_edge();
        check_fault('h15,0,'hff000005,0);
        if (ctl.watch_count!==4096 || ctl.counters[5]!==0 || ctl.counters[0]!==4097)
            $fatal(1,"pending timeout boundary");
        cycles=ctl.counters[0];
        repeat(5) begin
            if (!cmd || {m,n,k}!=={16'd9,16'd17,16'd65}) $fatal(1,"held command payload");
            tick();
        end
        write32(64,2); read32(28,'h635);
        cmd_ready=1; tick();
        if (cmd || live || !lock || !halt || cmd_fires!=handshakes+1 ||
            ctl.counters[0]!==cycles || ctl.watch_count!==4096)
            $fatal(1,"late CMD restarted work or lost offer");
        tick();
        if (cmd_fires!=handshakes+1) $fatal(1,"duplicate late CMD");
        read32(72,'h15); read32(76,0); read32(80,'hff000005); read32(64,0);

        // Also sample an already-visible fire on the detecting edge itself.
        admit(4096);
        handshakes=cmd_fires;
        cmd_ready=1; native_err=1; native_code=1;
        expect_fatal_edge();
        check_fault('h12,0,'hff000013,0);
        if (cmd || live || cmd_fires!=handshakes+1 || ctl.watch_count!==0)
            $fatal(1,"fatal edge cancelled or restarted an accepted command");
    endtask

    task automatic record_timeout(input bit is_write, accepted);
        int address, detail;
        logic [63:0] cycles;
        admit(4096); activate();
        reader_b=1; committed=1; stream_panel=3;
        address=is_write ? 'h3020 : 'h1010;
        bus_addr=address; dwr=is_write; bus_panel=2; bus_chunk=8'(END_CHUNK);
        dreq=1; dready=accepted;
        if (accepted) begin
            tick(); dreq=0;
            // Move the producer immediately. The saved transaction must win.
            bus_addr='h3ffc; bus_chunk=0; bus_panel=5; dwr=!is_write;
        end
        wait_min_minus_one();
        expect_fatal_edge();
        detail=info(5,0,1+2*int'(is_write)+4*int'(accepted),is_write ? 7 : 2,2,is_write ? 255 : END_CHUNK);
        check_fault('h15,address,detail,1);
        if (ctl.watch_count!==4096 || ctl.counters[5]!==4096 ||
            ctl.counters[is_write ? 2 : 1] !== (accepted ? 64'd4 : 64'd0))
            $fatal(1,"held/debt counter accepted=%d write=%d",accepted,is_write);
        cycles=ctl.counters[0];
        write32(64,2); read32(64,0);
        native_err=1; native_code=3; meta_bad=1;
        repeat(7) tick();
        if (!accepted) begin
            dready=1; tick(); dreq=0;
            if (!dma_debt || ctl.state!=5) $fatal(1,"late request acceptance lost debt");
        end
        drv=1; rsp_error=1; tick(); drv=0;
        if (ctl.state!==6 || !quiet || !lock || ctl.counters[0]!==cycles || ctl.counters[5]!==4096)
            $fatal(1,"post-edge drain retirement");
        read32(64,0); read32(72,'h15); read32(76,address); read32(80,detail);
    endtask

    task automatic new_offer_at_timeout;
        admit(4096); activate(); wait_min_minus_one();
        // Before this edge there is neither held nor debt. The actual stalled
        // offer on the pins must be charged, retained and reported at this edge.
        dready=0; dreq=1; dwr=1; bus_addr='h3030; bus_panel=2;
        #1; if (dma_held || dma_debt || !fatal_edge) $fatal(1,"threshold offer setup");
        tick();
        check_fault('h15,'h3030,info(5,0,3,7,2,255),1);
        if (!dma_held || ctl.counters[5]!==1) $fatal(1,"first visible offer suppressed");
    endtask

    task automatic threshold_progress;
        for (int source=0; source<4; source++) begin
            admit(4096);
            if (source!=0) activate();
            wait_min_minus_one();
            case (source)
                0: cmd_ready=1;
                1: begin infire=1; ikeep=1; end
                2: begin outfire=1; okeep=15; end
                3: begin dreq=1; dready=1; end
            endcase
            #1;
            if (fatal_edge) $fatal(1,"visible progress lost to timeout, source=%0d",source);
            tick();
            if (ctl.watch_count!==0 || !live || ctl.err_code!=0)
                $fatal(1,"threshold progress accounting source=%0d",source);
        end
    endtask

    task automatic arbitrate;
        int expect_detail;
        for (int w=0; w<2; w++) begin
            admit(4096); activate(); reader_b=1; committed=1; stream_panel=3;
            dreq=1; dwr=1'(w); bus_addr=w!=0 ? 'h3020 : 'h1010;
            tick(); dreq=0;
            // Align valid W1C with a matched error, native code 2 and bad output.
            setup(1,64,2); tick(); enable=1;
            native_tag_valid=1; native_err=1; native_code=2; meta_bad=1; drv=1; rsp_error=1;
            if (!dma_debt) $fatal(1,"missing response owner");
            expect_fatal_edge(); idle_bus(); drv=0;
            expect_detail=info(2,0,w!=0 ? 7 : 5,w!=0 ? 7 : 2,2,w!=0 ? 255 : END_CHUNK);
            check_fault('h10+w,w!=0 ? 'h3020 : 'h1010,expect_detail,0);
            if (ctl.watch_count!==0 || ctl.counters[5]!==1) $fatal(1,"matched response progress");
            read32(64,2); write32(64,2); read32(80,expect_detail); read32(64,0);
        end

        // Reserved native codes are fatal even with error low. The independent
        // native descriptor outranks both a bad output and an orphan response.
        admit(); activate(); reader_b=1; committed=1; stream_panel=3;
        native_code=7; native_tag_valid=1; meta_bad=1; drv=1; rsp_error=1;
        expect_fatal_edge(); drv=0;
        check_fault('h12,0,info(3,7,0,2,4,1),0);

        // Native error with code zero and no unique descriptor. Enable ERROR
        // on the detecting edge; the pending bit and IRQ must become visible.
        admit(); activate(); reader_end=1; committed=1; slot_full=1;
        setup(1,68,2); tick(); enable=1; native_err=1; native_code=0;
        expect_fatal_edge(); idle_bus();
        check_fault('h12,0,info(3,0,0,4,1,255),0);
        if (!irq) $fatal(1,"IRQ enable at fault");
        read32(64,2); write32(64,2);
        if (irq || !lock) $fatal(1,"W1C changed fault ownership");
        read32(80,info(3,0,0,4,1,255));

        // Stream metadata outranks INTERNAL and TIMEOUT. The unqualified early
        // done is not progress. The old native/in-reader/debt tags are poison.
        admit(4096); activate(); committed=1; stream_panel=3; reader_b=1;
        wait_min_minus_one();
        native_done=1; meta_bad=1; dma_agu_bad=1; agu_addr_valid=1;
        expect_fatal_edge();
        check_fault('h13,0,info(4,0,0,2,3,255),0);
        if (ctl.done_seen || ctl.watch_count!==4096) $fatal(1,"early done credited as progress");

        for (int errbit=0; errbit<2; errbit++) begin
            // Orphan outranks a simultaneous pre-offer AGU violation. An
            // error bit (even a misqualified data_fault input) cannot make MEM.
            admit(); activate(); committed=1; reader_end=1;
            drv=1; rsp_error=1'(errbit); raw_error_injection=1'(errbit);
            dma_agu_bad=1; agu_addr_valid=1; dwr=1; bus_addr='h4004;
            expect_fatal_edge(); drv=0;
            check_fault('h14,0,info(4,0,0,3,1,255),0);
        end
        // An orphan on the acceptance edge of a new request cannot retire it.
        admit(); activate(); committed=1; dreq=1; drv=1; rsp_error=1;
        expect_fatal_edge(); dreq=0; drv=0;
        check_fault('h14,0,info(4,0,0,1,1,255),1);
        if (!dma_debt || ctl.counters[1]!==4) $fatal(1,"new acceptance lost to orphan");
        drv=1; tick(); drv=0;
        if (ctl.state!=6) $fatal(1,"new debt did not drain");
        // Multiple owners claiming one response keep the original debt.
        admit(); activate(); dreq=1; tick(); dreq=0;
        ambiguous=1; drv=1; rsp_error=1; raw_error_injection=1;
        expect_fatal_edge(); drv=0; ambiguous=0;
        check_fault('h14,0,'hff001004,1);
        if (!dma_debt) $fatal(1,"ambiguous return retired debt");

        for (int mode=0; mode<3; mode++) begin
            admit(); activate(); committed=1; reader_b=1;
            dma_agu_bad=1; agu_addr_valid=mode!=2; dwr=mode==1;
            bus_panel=mode==2 ? 'hff : 2; bus_chunk=8'(END_CHUNK); bus_addr='h4004;
            expect_fatal_edge();
            case (mode)
                0: check_fault('h14,'h4004,info(4,0,1,2,2,END_CHUNK),0);
                1: check_fault('h14,'h4004,info(4,0,3,2,2,255),0);
                2: check_fault('h14,0,info(4,0,0,2,1,255),0);
            endcase
        end
    endtask

    task automatic phase_fault(input int ph);
        int expected_panel;
        admit();
        // The inactive writer may still show the cursor of the previous job.
        if (ph!=0) activate();
        reader_b=ph==2 || ph==7;
        reader_end=ph==3 || ph==4 || ph==6;
        committed=ph==6 ? 6 : 1;
        stream_panel=(ph==5 || ph==6) ? 'hff : 3;
        expected_panel=ph==0 ? 0 : (ph==5 || ph==6) ? 255 : 3;
        if (ph==4) begin
            dreq=1; dwr=1; tick(); dreq=0;
            // Drive no slot/offer/out_valid now. A C request is outstanding.
        end
        if (ph==6 || ph==7) out_stall=1;
        if (ph==5) begin
            reader_end=1; committed=5;
            slot_full=1; dreq=1; dwr=1; tick(); dreq=0;
            drv=1; panel_ack=1; last_ack=1; tick(); drv=0; panel_ack=0; last_ack=0;
            slot_full=0; committed=6;
        end
        #1;
        if (ctl.phase!==3'(ph)) $fatal(1,"phase expected=%0d got=%0d",ph,ctl.phase);
        meta_bad=1;
        expect_fatal_edge();
        check_fault('h13,0,info(4,0,0,ph,expected_panel,255),ph==4);
        phase_mask |= 1<<ph;
    endtask

    task automatic excess_at_ack;
        admit(0,8,9,32); activate();
        // 72/72 accepted, one committed panel, final write of panel 1. Quota
        // checking is in the writer. Supply its excess verdict with out_ready=0.
        committed=1; stream_panel='hff; reader_end=1; slot_full=1;
        dwr=1; bus_addr='h311c; bus_panel=1; dreq=1; tick(); dreq=0;
        last_ack=1; panel_ack=1; drv=1; out_stall=1; meta_bad=1;
        expect_fatal_edge(); drv=0;
        check_fault('h13,0,'hffff4004,0);
        if (ctl.commit_prev || ctl.counters[7]!==1) $fatal(1,"last ACK escaped fatal arbitration");
        read32(60,'h01000201); read32(28,'h635);
    endtask

    task automatic final_output;
        reader_end=1; okeep=15; olast=1; outfire=1; tick();
        outfire=0; olast=0; stream_panel='hff;
        if (!ctl.expected_done || ctl.done_seen) $fatal(1,"done window after t");
    endtask
    task automatic finish_job(input int collision);
        int before_complete;
        admit(0,1,1,1); activate();
        before_complete=completions;
        final_output();
        // At t+1 take done and accept the C request. At t+2 consume its ACK.
        dwr=1; bus_addr='h3000; bus_panel=0; slot_full=1; dreq=1;
        native_done=1; cmd_ready=0;
        case (collision)
            0: setup(1,24,1);
            1: setup(1,64,3);
            default: setup(0,28);
        endcase
        #1; if (complete || fatal_edge) $fatal(1,"completion at t+1");
        tick(); native_done=0; cmd_ready=1; dreq=0; enable=1;
        if (!ctl.done_seen || ctl.expected_done) $fatal(1,"done not latched exactly at t+1");
        drv=1; panel_ack=1; last_ack=1;
        #1;
        if (!complete || launch || fatal_edge || err!==(collision==0) ||
            (collision==2 && rd!==32'h4201))
            $fatal(1,"ACK/completion/APB arbitration, collision=%d rd=%h",collision,rd);
        tick(); idle_bus(); drv=0; panel_ack=0; last_ack=0; slot_full=0; committed=1;
        if (live || lock || completions!=before_complete+1) $fatal(1,"completion event count");
        read32(28,'h322); read32(64,1); read32(60,'hff000101); read32(96,0);
        // Late events do not rewrite a completed job.
        native_err=1; native_code=3; meta_bad=1; native_done=1; tick();
        read32(72,0); read32(76,0); read32(80,0); read32(64,1);
        native_err=0; native_code=0; meta_bad=0; native_done=0;
        write32(64,1);
        // A fault before the NEXT command fires must show fresh cursors, even
        // after its late cmd_fire retires; writer inputs still hold job one's state.
        write32(24,1); cmd_ready=0;
        native_done=1; expect_fatal_edge(); native_done=0;
        check_fault('h13,0,'hff000004,0);
        read32(60,'h00ff0100); cmd_ready=1; tick(); read32(60,'h00ff0100);
    endtask

    task automatic completion_negatives;
        // Missing t+1 closes the window. A pulse at t+2, or a repeat after a
        // legal sample, faults with the exhausted output cursor in both cases.
        for (int repeated=0; repeated<2; repeated++) begin
            admit(0,1,1,1); activate(); final_output();
            native_done=1'(repeated); cmd_ready=0; tick(); cmd_ready=1;
            if (ctl.done_seen!==1'(repeated) || ctl.expected_done) $fatal(1,"done sample");
            native_done=1; expect_fatal_edge();
            check_fault('h13,0,'hffff3004,0);
        end

        // At this boundary all non-native obligations can already be clean.
        // Even an early cmd_ready must not use the current done combinationally.
        admit(4096,1,1,1); activate(); final_output();
        committed=1; cmd_ready=1; native_done=1;
        #1; if (complete || fatal_edge) $fatal(1,"completion bypassed registered done");
        tick(); native_done=0;
        if (ctl.watch_count!==0) $fatal(1,"first legal done was not watchdog progress");
        core_busy=1; tick();
        cmd_ready=0; core_busy=0; tick();
        reader_end=0; cmd_ready=1; tick();
        reader_end=1; in_stall=1; tick(); in_stall=0;
        slot_full=1; tick(); slot_full=0;
        dreq=1; dready=0; tick(); dready=1; tick(); dreq=0;
        if (!live || !lock) $fatal(1,"completion ignored busy/ready/pack/slot/debt");
        drv=1; #1;
        if (!complete || fatal_edge) $fatal(1,"post-edge RAM retirement delayed completion");
        tick(); drv=0;
        if (ctl.state!=3) $fatal(1,"terminal state");

        // At a pipelined memory boundary an OK final C return and acceptance
        // of a distinct read can coincide. The latter creates a real new debt.
        admit(0,1,1,1); activate(); final_output();
        native_done=1; slot_full=1; dreq=1; dwr=1; bus_addr='h3000; tick();
        native_done=0; drv=1; panel_ack=1; last_ack=1;
        dwr=0; bus_addr='h1000; // dreq remains high for a new handshake
        #1; if (complete || fatal_edge) $fatal(1,"last ACK ignored replacement request");
        tick(); dreq=0; drv=0; panel_ack=0; last_ack=0; slot_full=0; committed=1;
        if (!dma_debt || !live || !lock) $fatal(1,"new request lost at last ACK");
        drv=1; #1; if (!complete) $fatal(1,"remaining response delayed success");
        tick(); drv=0;

        // No done at t+1 and no later pulse. An ACK may still commit the last
        // panel. With no native done_seen, wait all 4096 following idle edges.
        admit(4096,1,1,1); activate(); final_output();
        slot_full=1; dwr=1; dreq=1; tick(); dreq=0;
        drv=1; panel_ack=1; last_ack=1; tick();
        drv=0; panel_ack=0; last_ack=0; slot_full=0; committed=1;
        wait_min_minus_one(); expect_fatal_edge();
        check_fault('h15,0,'hffff6005,0);
        if (ctl.done_seen || ctl.watch_count!==4096) $fatal(1,"missing done credited");

        // A stray last_ack cannot certify a missing panel, nor can a read ACK
        // empty a result slot. Leave the job live after each attempted close.
        admit(0,8,9,32); activate(); final_output();
        native_done=1; tick(); native_done=0;
        slot_full=1; dwr=1; dreq=1; tick(); dreq=0;
        drv=1; panel_ack=1; last_ack=1; tick(); drv=0;
        if (!live || !lock || complete) $fatal(1,"spurious final ACK bypassed panel count");
        committed=1; dwr=0; dreq=1; tick(); dreq=0;
        drv=1; tick(); drv=0;
        if (!live || !lock || complete) $fatal(1,"read ACK counted as C write");
        dwr=1; dreq=1; tick(); dreq=0;
        panel_ack=0; drv=1; tick(); drv=0;
        if (!live || !lock || complete) $fatal(1,"last_ack alone counted as panel commit");
    endtask

    // Exercise real idle edges at the reset-default limit, with no preload.
    task automatic default_limit;
        for(int scenario=0;scenario<3;scenario++) begin
            admit(8192); activate(); dreq=1; tick(); dreq=0;
            repeat(8191) tick();
            if (ctl.watch_count!=8191 || !dma_debt) $fatal(1,"default boundary");
            drv=scenario!=0; rsp_error=scenario==2;
            #1;
            if (fatal_edge!==(scenario!=1)) $fatal(1,"threshold response");
            tick(); drv=0;
            case(scenario)
                0: begin
                    check_fault('h15,'h1010,info(5,0,5,1,2,END_CHUNK),1);
                    if(ctl.watch_count!=8192 || ctl.counters[5]!=8192) $fatal(1,"timeout edge");
                    drv=1; tick(); drv=0;
                    if(ctl.state!=6 || ctl.watch_count!=8192 || ctl.counters[5]!=8192)
                        $fatal(1,"drain changed frozen timeout");
                end
                1: if(ctl.watch_count!=0 || !live || dma_debt) $fatal(1,"OK progress");
                2: begin
                    check_fault('h10,'h1010,info(2,0,5,1,2,END_CHUNK),0);
                    if(ctl.watch_count!=0) $fatal(1,"error response is progress");
                end
            endcase
        end
        // Invalid chunk 2 on TK64 is not allowed to alias a valid diagnostic tag.
        admit(); activate(); bus_chunk=2; dreq=1; tick(); dreq=0;
        drv=1; rsp_error=1; expect_fatal_edge(); drv=0;
        check_fault('h10,'h1010,info(2,0,5,1,2,EXPERIMENT ? 255 : 2),0);
        $display("DEFAULT_LIMIT experiment=%0d chunk=%0d wait=8192 progress=1 error=1 drain=1",EXPERIMENT,END_CHUNK);
    endtask

    task automatic watchdog_bounds;
        admit(32'hffff_ffff); activate(); dreq=1; tick(); dreq=0;
        // The only watchdog preloads are these explicit full-width max cases.
        ctl.watch_count=32'hffff_fffd; tick();
        if (ctl.watch_count!==32'hffff_fffe) $fatal(1,"max watchdog off by one");
        drv=1; #1;
        if (fatal_edge) $fatal(1,"OK response at threshold lost progress");
        tick(); drv=0;
        if (ctl.watch_count!==0 || !live) $fatal(1,"OK response at threshold");
        dreq=1; tick(); dreq=0; ctl.watch_count=32'hffff_fffe;
        drv=1; rsp_error=1; expect_fatal_edge(); drv=0;
        check_fault('h10,'h1010,info(2,0,5,1,2,END_CHUNK),0);
        if (ctl.watch_count!==0) $fatal(1,"error response at threshold did not reset count");

        admit(32'hffff_ffff); activate(); ctl.watch_count=32'hffff_fffe;
        expect_fatal_edge(); check_fault('h15,0,'hff001005,0);
        if (ctl.watch_count!==32'hffff_ffff) $fatal(1,"unsigned max timeout");

        admit(0); activate(); repeat(4098) tick();
        if (ctl.watch_count!==0 || fatal_edge || !live) $fatal(1,"disabled watchdog");
        // Reset wins over the otherwise fatal edge, clears the offer, event
        // and all sampled status even without waiting for the next handshake.
        admit(4096); wait_min_minus_one(); native_err=1; #1;
        if (!fatal_edge || !cmd) $fatal(1,"reset collision setup");
        rst_n=0; #1;
        if (cmd || fatal_edge || irq || ctl.err_code!=0 || ctl.pending!=0 || ctl.watch_count!=0)
            $fatal(1,"asynchronous reset dominance");
        tick(); native_err=0; rst_n=1;
    endtask

    task automatic counter_stim(input int index, input bit on);
        case (index)
            1,2: begin dwr=index==2; dreq=on; end
            3: begin infire=on; ikeep=4'b1011; end
            4: begin outfire=on; okeep=4'b1001; end
            5: begin dreq=on; dready=!on; end
            6: in_stall=on;
            7: out_stall=on;
            default: ;
        endcase
    endtask
    task automatic perf_edges;
        int amount;
        logic [63:0] initial_value;
        for (int i=0; i<8; i++) begin
            case (i)
                1,2: amount=4;
                3: amount=3;
                4: amount=2;
                default: amount=1;
            endcase
            for (int overflow=0; overflow<2; overflow++) begin
                admit(); activate(); write32(84,i);
                // Boundary preload does not replace any handshake or fault.
                setup(0,88); tick(); enable=1;
                ctl.counters[i]=64'h1234_5678_ffff_ffff; counter_stim(i,1); #1;
                if (rd!==32'hffff_ffff || err) $fatal(1,"PERF_LO pre-edge sample i=%d",i);
                tick(); idle_bus(); counter_stim(i,0);
                if (ctl.counters[i] !== 64'h1234_5678_ffff_ffff + 64'(amount))
                    $fatal(1,"counter i=%d rollover amount=%d",i,amount);
                read32(92,'h12345678); read32(92,'h12345678);
                if (dma_debt) begin drv=1; tick(); drv=0; end
                initial_value=64'hffff_ffff_ffff_ffff - 64'(amount) + 64'(overflow);
                ctl.counters[i]=initial_value; counter_stim(i,1); tick(); counter_stim(i,0);
                if (ctl.counters[i]!==64'hffff_ffff_ffff_ffff || !ctl.sat)
                    $fatal(1,"counter i=%d failed exact/overflow saturation mode=%d",i,overflow);
                // An IRQ W1C cannot invalidate either PERF_SAT or the LO/HI pair.
                write32(64,3); read32(92,'h12345678);
                if (!ctl.sat) $fatal(1,"PERF_SAT not sticky");
            end
        end

        // Both wait predicates may be injected at the controller boundary.
        // E2 excludes simultaneous held offer and older debt in the SoC.
        admit(); activate(); dreq=1; tick(); dready=0;
        in_stall=1; out_stall=1; native_err=1; native_code=2;
        expect_fatal_edge();
        if (ctl.counters[5]!==1 || ctl.counters[6]!==1 || ctl.counters[7]!==1)
            $fatal(1,"MEM_WAIT OR or simultaneous fatal-edge stalls");
        // Actual handshakes are counted even for a rejected output payload.
        admit(); activate(); infire=1; ikeep=4'b1101; outfire=1; okeep=4'b1011;
        dreq=1; dwr=1; meta_bad=1; expect_fatal_edge(); dreq=0;
        check_fault('h13,0,info(4,0,0,7,0,255),1);
        if (ctl.counters[2]!==4 || ctl.counters[3]!==3 || ctl.counters[4]!==3)
            $fatal(1,"fatal-edge fires not counted");
    endtask

    initial begin
        pending_timeout();
        for (int w=0; w<2; w++)
            for (int accepted=0; accepted<2; accepted++)
                record_timeout(1'(w),1'(accepted));
        new_offer_at_timeout();
        threshold_progress();
        arbitrate();
        for (int ph=0; ph<8; ph++) phase_fault(ph);
        excess_at_ack();
        for (int event_kind=0; event_kind<3; event_kind++) finish_job(event_kind);
        completion_negatives();
        if(EXPERIMENT) default_limit();
        watchdog_bounds();
        perf_edges();
        if (phase_mask!=255) $fatal(1,"phase coverage");
        $display("CONTROL_EDGES_PASS jobs=%0d first_fault_checks=%0d completions=%0d phases=%02h counters=8",
                 jobs,incidents,completions,phase_mask);
        $finish;
    end
    initial begin
        repeat(140000) @(posedge clk);
        $fatal(1,"controller TB exceeded cycle budget");
    end
endmodule
