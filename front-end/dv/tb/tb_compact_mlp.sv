`timescale 1ns/1ps
module tb_compact_mlp;
    `include "compact_boot.svh"
    int rows, phase, cycles, stamp1, previous_marker_cycle, window, starts, dones, printed;
    int activation_stores, activation_bytes;
    int mode, dma_accesses, prior_starts, prior_dones, prior_dma;
    logic [31:0] expected[0:32*67-1];
    initial begin
        string path;
        wait(loaded);
        rows=image['hf80/4];
        mode=image['hf8c/4];
        if (rows<1 || rows>32 || !(mode inside {0,1,4}) || !$value$plusargs("GOLD=%s",path))
            $fatal(1,"expected 1..32 images, IP, warm Dot4 or singleton-FC2 mode, and a tensor oracle");
        $readmemh(path,expected,0,rows*67-1);
    end
    wire store = dut.rst_n && dut.fabric.cpu_access && dut.fabric.wr && dut.fabric.mask==15;
    wire marker = store && dut.c_addr=='hf90;

    // Snapshot each tensor before firmware reuses its buffer. Read the actual
    // physical bank array, using a constant instance path for each bank.
    for (genvar bank=0;bank<8;bank++) begin
        always @(posedge clk) if (marker && dut.c_wd>=2 && dut.c_wd<=6) begin
            int base_word, stride, oracle_start, word_index;
            case(dut.c_wd)
                2: begin base_word='h1000/4; stride=16; oracle_start=0; end
                3: begin base_word='h2000/4; stride=32; oracle_start=16; end
                4: begin base_word='h1000/4; stride=8;  oracle_start=48; end
                5: begin base_word='h2000/4; stride=10; oracle_start=56; end
                default: begin base_word='h3200/4; stride=1; oracle_start=66; end
            endcase
            for(int offset=0;offset<rows*stride;offset++) begin
                word_index=base_word+offset;
                if ((word_index>>9)==bank &&
                    dut.fabric.u_sysram.banks[bank].ram.mem[word_index%512] !== expected[oracle_start*rows+offset])
                    $fatal(1,"tensor mismatch marker=%0d word=%0d",dut.c_wd,offset);
            end
        end
    end
    always @(posedge clk) if (dut.rst_n) begin
        cycles++;
        if (dut.fabric.dma_access) dma_accesses++;
        if (dut.launch) starts++;
        if (dut.complete) dones++;
        if (phase==3 && dut.fabric.cpu_access && dut.fabric.wr &&
            dut.c_addr>='h1000 && dut.c_addr<'h1000+32*rows) begin
            activation_stores++;
            activation_bytes += $countones(dut.fabric.mask);
        end
        if (marker) begin
            bit expect_ip;
            expect_ip = (phase==2 || phase==4) && mode!=1 && !(phase==4 && mode==4 && rows==1);
            if (starts-prior_starts != int'(expect_ip) || dones-prior_dones != int'(expect_ip) ||
                (dma_accesses>prior_dma) != expect_ip)
                $fatal(1,"invalid execution path mode=%0d rows=%0d phase=%0d",mode,rows,phase);
            if (phase==2 || phase==4)
                $display("COMPACT_FC layer=%0d starts=%0d dones=%0d dma=%0d",
                         phase/2,starts-prior_starts,dones-prior_dones,dma_accesses-prior_dma);
            prior_starts=starts;
            prior_dones=dones;
            prior_dma=dma_accesses;
            if (dut.c_wd!=phase+1 || phase>=6) $fatal(1,"marker order");
            phase++;
            if (phase==1) stamp1=cycles;
            if (phase==4) begin
                if (activation_bytes!=32*rows) $fatal(1,"unexpected activation byte count");
                $display("COMPACT_ACTIVATION stores=%0d bytes=%0d",activation_stores,activation_bytes);
            end
            if (phase>1) $display("COMPACT_OCR_STAGE marker=%0d tick=%0d cycles=%0d",
                                  phase, cycles, cycles-previous_marker_cycle);
            previous_marker_cycle=cycles;
            if (phase==6) window=cycles-stamp1;
        end
        if (store && dut.c_addr=='hffc) begin
            if (phase!=6 || printed>=rows || dut.c_wd!==expected[66*rows+printed]) $fatal(1,"output label");
            printed++;
        end
        if (store && dut.c_addr=='hff8) begin
            if (dut.c_wd!=0 || phase!=6 || printed!=rows) $fatal(1,"OCR exit");
            if (starts!=prior_starts || dones!=prior_dones || dma_accesses!=prior_dma)
                $fatal(1,"accelerator traffic after final marker");
            $display("COMPACT_PATH mode=%0d starts=%0d dones=%0d dma=%0d",mode,starts,dones,dma_accesses);
            $display("COMPACT_BOOT marker1=%0d exit=%0d",stamp1,cycles);
            $display("COMPACT_OCR_BATCH rows=%0d cycles=%0d",rows,window);
            $finish;
        end
        if (cycles>4_000_000) $fatal(1,"OCR firmware timeout");
    end
endmodule
