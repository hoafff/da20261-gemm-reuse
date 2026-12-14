`timescale 1ns/1ps
module tb_compact_write;
    `include "compact_boot.svh"
    localparam int C0='h3400, GUARD='h6d0fb154;
    const int depths[11]='{63,64,65,73,74,85,86,102,103,127,128};
    const int widths[4]='{8,9,16,32};
    int jobs, finished, checked, steps, fault, m, n, k, size, panels, irqs;
    int results[512], order[512], panel_of[512];
    bit tail[512];
    bit [511:0] seen;
    int native_words, writes, replies, commits, reads, stalls, longest, gap, selector, lo, hi;
    int perf[8];
    int held_addr, held_data, expected_response, irq_before, ack_count;
    bit running, waiting_sw, previous_write, held, cpu_return, snap, injected, stall_dma;
    int forced_stalls, quota_words, guard_lo, guard_hi;
    initial if (!$value$plusargs("FAULT=%d",fault)) fault=0;

    // Independent of gather, packed SRAM layout, DMA tags and the writer's cursor.
    function automatic int byte_at(input int address);
        return int'($signed(image[address/4][8*(address%4)+:8]));
    endfunction
    task automatic predict(input int pair_id);
        int pos, sum;
        m=9+pair_id/44; n=widths[(pair_id/11)%4]; k=depths[pair_id%11];
        size=m*n;
        for(int i=0;i<m;i++) for(int j=0;j<n;j++) begin
            sum=0;
            for(int t=0;t<k;t++) sum+=byte_at('h1000+i*k+t)*byte_at('h2000+t*n+j);
            results[i*n+j]=sum;
        end
        pos=0; panels=0;
        for(int x=0;x<m;x+=8) for(int y=0;y<n;y+=8) begin
            for(int row=x;row<m && row<x+8;row++)
                for(int col=y;col<n && col<y+8;col++) begin
                    order[pos]=row*n+col; panel_of[pos]=panels; tail[pos]=0; pos++;
                end
            tail[pos-1]=1; panels++;
        end
        if(pos!=size) $fatal(1,"oracle size");
    endtask

    // Stall admission, never fabricate the RAM response. Mutants are local
    // to this simulation. The first panel is always 8x8.
    initial forever begin
        @(negedge clk);
        if (running && writes<size && dut.wr_want && dut.dreq && dut.dwr) begin
            if (!injected && fault!=0 && writes==64) begin
                injected=1;
                $display("INJECT_WRITE fault=%0d at=%0d",fault,writes);
                if (fault==1) force dut.wa=C0;
                if (fault==2) force dut.wd=32'h6d0fb154;
                if (fault==3) force dut.panel_ack=1'b1;
            end else if (jobs%2==0 && tail[writes]) begin
                stall_dma=1; force dut.fabric.dma_credit=1'b0;
                repeat(3) begin
                    @(posedge clk);
                    if (!dut.dreq || !dut.dwr || dut.dready || dut.fabric.dma_access)
                        $fatal(1,"stall fixture missed");
                end
                @(negedge clk); release dut.fabric.dma_credit; stall_dma=0;
            end
        end
    end

    always @(posedge clk) if(dut.rst_n) begin
        steps++;
        if (steps>30_000_000 || dut.fatal_edge || dut.perr || dut.derr || dut.c_err)
            $fatal(1,"unexpected error or timeout jobs=%0d fatal=%b code=%x perr=%b derr=%b cerr=%b pc_addr=%h paddr=%h caddr=%h daddr=%h at=%0d gap=%0d",
                jobs,dut.fatal_edge,dut.control.fault_code,dut.perr,dut.derr,dut.c_err,
                dut.fetch_req_addr,dut.paddr,dut.c_addr,dut.daddr,writes,gap);
        if (dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req) irqs++;
        if (cpu_return && (!dut.c_rv || dut.c_rd!==expected_response)) $fatal(1,"CPU data mismatch");
        cpu_return=0;
        if (dut.launch) begin
            if(running || waiting_sw || jobs!=checked || dut.lock || dut.control.pending!=0)
                $fatal(1,"job overlap");
            predict(jobs/2);
            running=1; irq_before=irqs; jobs++;
            seen='0; native_words=0; writes=0; replies=0; commits=0; stalls=0; forced_stalls=0; reads=0;
            longest=0; gap=0; quota_words=0; ack_count=0;
            selector=-1; lo=0; hi=0; snap=0;
            for(int i=0;i<8;i++) perf[i]=0;
            perf[0]=1;
        end else if(running) begin
            if (!dut.lock || int'(dut.m)!=m || int'(dut.n)!=n || int'(dut.k)!=k || dut.c!=C0 ||
                dut.a!='h1000 || dut.b!='h2000 || dut.control.irq_enable!=(((jobs-1)/2)%2==1 ? 3:0))
                $fatal(1,"descriptor or ownership");
            if (dut.live && int'(dut.committed)!=commits) $fatal(1,"wrong panel total");
            perf[0]++;
            if(dut.dreq && dut.dready) perf[dut.dwr ? 2:1]+=4;
            if(dut.iv && dut.ir) perf[3]+=$countones(dut.ik);
            if(dut.ov && dut.ordy) perf[4]+=$countones(dut.ok);
            if((dut.dreq && !dut.dready) || (dut.dma_debt && !dut.drv)) perf[5]++;
            if(dut.iv && !dut.ir) perf[6]++;
            if(dut.ov && !dut.ordy) perf[7]++;
            if((dut.cmd && dut.cmd_ready) || (dut.iv && dut.ir) || (dut.ov && dut.ordy) ||
               (dut.dreq && dut.dready) || dut.drv || dut.native_done) gap=0;
            else gap++;
            if(gap>longest) longest=gap;
            if (dut.wr_ok!==previous_write || dut.panel_ack!==(previous_write && tail[replies]) ||
                dut.last_ack!==(previous_write && replies==size-1))
                $fatal(1,"WRITE_ACK_MISMATCH at=%0d",replies);
            if(previous_write) begin
                if (!dut.drv || !dut.dma_debt || !dut.dma_diag_write || !dut.slot_full ||
                    dut.dma_diag_addr!=C0+4*order[replies] || int'(dut.dma_diag_panel)!=panel_of[replies] ||
                    dut.wd!==results[order[replies]]) $fatal(1,"response owner");
                if(tail[replies]) commits++;
                replies++;
            end
            if(dut.ov && dut.ordy) begin
                if(native_words>=size || native_words>=quota_words || panel_of[native_words]!=commits ||
                   native_words!=replies || dut.ok!=15 || dut.olast!=(native_words==size-1) ||
                   dut.od!==results[order[native_words]]) $fatal(1,"native output order, quota or value");
                native_words++;
            end
            quota_words+=int'(dut.quota);
            if (held && (!dut.dreq || !dut.dwr || dut.daddr!=held_addr || dut.ddata!=held_data))
                $fatal(1,"held write changed");
            held=dut.dreq && dut.dwr && !dut.dready;
            if(held) begin
                held_addr=dut.daddr; held_data=dut.ddata; stalls++;
                if(stall_dma) begin
                    if(!tail[writes]) $fatal(1,"forced stall outside panel end");
                    forced_stalls++;
                end else if(!dut.fabric.cpu_access) $fatal(1,"unexplained contention");
            end
            if (dut.fabric.dma_access!==(dut.dreq && dut.dready)) $fatal(1,"fabric access mismatch");
            if (dut.fabric.dma_access && dut.dwr) begin
                int index;
                index=order[writes];
                if(writes>=size || writes>=native_words || seen[index] || dut.daddr!=C0+4*index ||
                   32'(dut.fabric.word_index)*4!=C0+4*index)
                    $fatal(1,"WRITE_ADDR_MISMATCH at=%0d",writes);
                if (dut.ddata!==results[index] || dut.fabric.wd!==results[index] ||
                    !dut.fabric.wr || dut.fabric.mask!=15 || !dut.fabric.ce0)
                    $fatal(1,"WRITE_DATA_MISMATCH at=%0d",writes);
                seen[index]=1; writes++;
            end
            previous_write=dut.fabric.dma_access && dut.dwr;
            if (dut.complete) begin
                if (native_words!=size || writes!=size || replies!=size || commits!=panels ||
                    quota_words!=size || $countones(seen)!=size || previous_write || held ||
                    forced_stalls!=((jobs%2==0)?3*panels:0)) $fatal(1,"incomplete job");
                running=0; finished++; waiting_sw=1;
            end
        end else if(dut.dreq || dut.drv || dut.wr_ok || dut.panel_ack || dut.complete || dut.lock)
            $fatal(1,"activity outside job");
        if(waiting_sw && !dut.complete) begin
            if(dut.lock || dut.control.state!=3 || int'(dut.committed)!=panels || dut.slot_full ||
               dut.dma_held || dut.dma_debt) $fatal(1,"release");
            if(dut.psel && dut.pen && dut.pready) begin
                case(dut.paddr[11:0])
                    12'h040: if(dut.pwrite && dut.pstrb[0] && dut.pwd==1) ack_count++;
                    12'h054: begin
                        if(!dut.pwrite || dut.pwd!=selector+1 || snap) $fatal(1,"counter selection");
                        selector++;
                    end
                    12'h058: begin
                        if(dut.pwrite || snap || selector!=lo || dut.prd!=perf[lo])
                            $fatal(1,"PERF_LO sel=%0d expected=%0d actual=%0d",lo,perf[lo],dut.prd);
                        lo++; snap=1;
                    end
                    12'h05c: begin
                        if(dut.pwrite || !snap || selector!=hi || dut.prd!=0) $fatal(1,"PERF_HI");
                        hi++; snap=0;
                    end
                    default: ;
                endcase
            end
        end
        if (dut.fabric.cpu_access) begin
            if(!dut.fabric.wr && dut.c_addr>=C0-4 && dut.c_addr<=C0+4*size) begin
                if(!waiting_sw || dut.lock) $fatal(1,"early read");
                if(dut.c_addr==C0-4) begin guard_lo++; expected_response=GUARD; end
                else if(dut.c_addr==C0+4*size) begin guard_hi++; expected_response=GUARD; end
                else begin
                    if(dut.c_addr!=C0+4*reads) $fatal(1,"out-of-order CPU read");
                    expected_response=results[reads]; reads++;
                end
                cpu_return=1;
            end
            if(dut.fabric.wr && dut.c_addr=='hf90) begin
                if(!waiting_sw || reads!=size || dut.c_wd!=jobs || guard_lo!=jobs ||
                   guard_hi!=jobs || irqs-irq_before!=((jobs-1)/2)%2 || ack_count!=1 ||
                   dut.control.pending!=0 || dut.irq || lo!=8 || hi!=8 || snap)
                    $fatal(1,"firmware verification job=%0d reads=%0d",jobs,reads);
                checked++; waiting_sw=0;
                $display("WRITE_JOB id=%0d m=%0d n=%0d k=%0d irq=%0d words=%0d ack=%0d stalls=%0d forced=%0d gap=%0d cycles=%0d dma_r=%0d",
                    jobs,m,n,k,irqs-irq_before,reads,commits,stalls,forced_stalls,longest,perf[0],perf[1]);
            end
            if(dut.fabric.wr && dut.c_addr=='hff8) begin
                if (dut.c_wd!=0 || fault!=0 || jobs!=image['hf80/4]*2 || jobs!=finished ||
                    jobs!=checked || running || waiting_sw || jobs==0) $fatal(1,"exit %0d",dut.c_wd);
                $display("WRITE_PASS jobs=%0d irqs=%0d",jobs,irqs);
                $finish;
            end
        end
    end
endmodule
