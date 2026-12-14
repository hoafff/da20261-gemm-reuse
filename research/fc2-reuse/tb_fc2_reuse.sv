`timescale 1ns/1ps
module tb_fc2_reuse;
    `include "compact_boot.svh"
    logic [31:0] gold[0:80+31*67-1];
    int samples, mode, phase, ticks, begin_tick, last_marker;
    int completed, printed, stores, starts, dones, accesses;
    int last_starts, last_dones, last_accesses, fc1_cycles, fc2_cycles;
    initial begin
        string path;
        wait(loaded);
        samples=image['hf84/4];
        mode=image['hf8c/4];
        if(image['hf80/4]!=1 || samples<1 || samples>31 || !(mode inside {0,4,5,6}) ||
           !$value$plusargs("GOLD=%s",path)) $fatal(1,"invalid reuse experiment inputs");
        $readmemh(path,gold,0,80+samples*67-1);
    end

    wire wr = dut.rst_n && dut.fabric.cpu_access && dut.fabric.wr;
    wire marker = wr && dut.fabric.mask==15 && dut.c_addr=='hf90;
    // printed advances only after marker 6, on a different clock edge.
    for(genvar bank=0;bank<8;bank++) begin
        always @(posedge clk) if(marker && dut.c_wd>=2 && dut.c_wd<=6) begin
            int base_word, words, offset, addr;
            case(dut.c_wd)
                2: begin base_word='h1000/4; words=16; offset=0; end
                3: begin base_word='h2000/4; words=32; offset=16; end
                4: begin base_word='h1000/4; words=8;  offset=48; end
                5: begin base_word='h2000/4; words=10; offset=56; end
                6: begin base_word='h3200/4; words=1;  offset=66; end
            endcase
            for(int i=0;i<words;i++) begin
                addr=base_word+i;
                if((addr>>9)==bank && dut.fabric.u_sysram.banks[bank].ram.mem[addr%512]
                    !== gold[80+67*printed+offset+i])
                    $fatal(1,"tensor mismatch sample=%0d marker=%0d word=%0d",printed+1,dut.c_wd,i);
            end
        end
    end

    always @(posedge clk) if(dut.rst_n) begin
        ticks++;
        if(dut.launch) starts++;
        if(dut.complete) dones++;
        if(dut.fabric.dma_access) accesses++;
        if(wr && dut.c_addr>='h3a80 && dut.c_addr<'h3bc0) begin
            int word_index;
            word_index=(dut.c_addr-'h3a80)/4;
            if(!(mode inside {5,6}) || dut.fabric.mask!=15 || dut.c_addr[1:0]!=0 ||
               word_index!=stores%80 || dut.c_wd!==gold[word_index])
                $fatal(1,"bad W2T store sample=%0d word=%0d",printed+1,word_index);
            stores++;
        end
        if(marker) begin
            bit expect_ip;
            expect_ip=phase==2 || (phase==4 && mode==0);
            if(starts-last_starts!=int'(expect_ip) || dones-last_dones!=int'(expect_ip) ||
               (accesses>last_accesses)!=expect_ip) $fatal(1,"layer path sample=%0d phase=%0d",printed+1,phase);
            last_starts=starts;
            last_dones=dones;
            last_accesses=accesses;
            case(dut.c_wd)
                7: begin
                    if(phase!=0) $fatal(1,"duplicate stream start");
                    begin_tick=ticks;
                end
                8: begin
                    if(phase!=7 || stores!=(mode==5 ? 80 : 0)) $fatal(1,"pack lifetime at start");
                    $display("STREAM_SETUP cycles=%0d stores=%0d",ticks-begin_tick,stores);
                end
                1: begin
                    if(!(phase inside {8,6}) || completed!=printed || printed>=samples ||
                       stores!=(mode==5 ? 80 : mode==6 ? 80*(printed+1) : 0))
                        $fatal(1,"unexpected state or W2T lifetime before inference");
                end
                2,3,4,5,6: begin
                    if(phase!=dut.c_wd-1) $fatal(1,"marker order");
                    if(dut.c_wd==3) fc1_cycles=ticks-last_marker;
                    if(dut.c_wd==4) begin
                        for(int i=0;i<80;i++) begin
                            if(dut.fabric.u_sysram.banks[7].ram.mem[160+i] !== (mode==0 ? ~gold[i] : gold[i]))
                                $fatal(1,"W2T RAM sample=%0d word=%0d",printed+1,i);
                        end
                    end
                    if(dut.c_wd==5) fc2_cycles=ticks-last_marker;
                    if(dut.c_wd==6) begin
                        completed++;
                        $display("STREAM_IMAGE i=%0d prefix=%0d tick=%0d fc1=%0d fc2=%0d jobs=%0d dma=%0d stores=%0d",
                                 completed,ticks-begin_tick,ticks,fc1_cycles,fc2_cycles,dones,accesses,stores);
                    end
                end
                default: $fatal(1,"unexpected marker %0d",dut.c_wd);
            endcase
            phase=dut.c_wd;
            last_marker=ticks;
        end
        if(wr && dut.c_addr=='hffc) begin
            if(dut.fabric.mask!=15 || completed!=printed+1 || dut.c_wd!==gold[80+67*printed+66])
                $fatal(1,"printed label sample=%0d",printed+1);
            printed++;
        end
        if(wr && dut.c_addr=='hff8) begin
            if(dut.fabric.mask!=15 || dut.c_wd!=0 || printed!=samples || completed!=samples ||
               starts!=dones || dones!=(mode==0 ? 2*samples : samples) ||
               stores!=(mode==5 ? 80 : mode==6 ? 80*samples : 0) || last_accesses!=accesses)
                $fatal(1,"invalid stream exit");
            $display("STREAM_EXIT images=%0d mode=%0d ticks=%0d span=%0d stores=%0d",samples,mode,ticks,ticks-begin_tick,stores);
            $finish;
        end
        if(ticks>1000000) $fatal(1,"stream timeout");
    end
endmodule
