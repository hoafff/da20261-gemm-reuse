// Four-state BOUNDARY test, not a CPU or GEMM substitution for sign-off.
// The real r4_standalone, r4_serial_boot, generated r4_boot_fabric and
// eight actual OpenRAM behavioral models are used. No force, SRAM preload,
// or hierarchical testbench writes. This shell supplies deterministic
// mailbox writes after release and can perturb P0 read data *to loader only*.
`timescale 1ns/1ps
module r4_boot_soc #(parameter A_ONLY=1, RETAIN_A=1, DMA_E1=1)(
    input wire clk, rst_n, boot_ce, boot_we,
    input wire [11:0] boot_addr, input wire [31:0] boot_wdata,
    output wire [31:0] boot_rdata, report_word,
    output wire irq_gemm, value_fire, exit_fire
);
    integer mode, pos;
    initial if (!$value$plusargs("MODE=%d",mode)) $fatal(1,"missing MODE");
    always @(posedge clk or negedge rst_n) if (!rst_n) pos <= 0; else pos <= pos+1;
    assign irq_gemm=0;
    // Mode 1 deliberately makes no VALUE write. A partial write must not count.
    wire c_valid = rst_n && (pos==2 || pos==9 || pos==11 || pos==14 ||
                             (mode!=1 && (pos==4 || pos==7)));
    wire [31:0] c_addr = (pos==11 || pos==14) ? 32'hff8 : 32'hffc;
    wire [31:0] c_wdata = pos==2 ? 32'h0000007d :
                         pos==4 ? 32'h88776655 :
                         pos==7 ? 32'h912345de :
                         pos==9 ? 32'h00000001 :
                         pos==11 ? 32'h082301f0 : 32'hffff1234;
    wire [3:0] c_strb = (pos==2 || pos==9) ? 4'h1 : 4'hf;
    wire [31:0] raw;
    wire c_ready;
    // 2: wrong MSB of last read; 3: unknown bit of first read; 4: Z in bank 3.
    assign boot_rdata = (mode==2 && boot_addr==4095) ? {~raw[31],raw[30:0]} :
                        (mode==3 && boot_addr==0) ? {raw[31:1],1'bx} :
                        (mode==4 && boot_addr==2047) ? {raw[31:1],1'bz} : raw;
    r4_boot_fabric #(.DMA_E1(DMA_E1)) fabric (
        .clk, .rst_n, .boot_ce, .boot_we, .boot_addr, .boot_wdata,
        .boot_rdata(raw), .report_word, .value_fire, .exit_fire,
        .lock(1'b0), .base_a(32'b0), .end_a(32'b0), .base_b(32'b0),
        .end_b(32'b0), .base_c(32'b0), .end_c(32'b0),
        .fetch_req_valid(1'b0), .fetch_req_addr(32'd0),
        .c_valid, .c_write(1'b1), .c_addr, .c_wdata, .c_strb, .c_ready,
        .c_rsp_ready(1'b1), .d_valid(1'b0), .d_write(1'b0),
        .d_addr(32'd0), .d_wdata(32'd0), .d_strb(4'h0), .d_rsp_ready(1'b1)
    );
    always @(posedge clk) if (c_valid && c_ready!==1'b1) $fatal(1,"unexpected mailbox wait");
endmodule

module boundary;
    bit clk, load_valid, load_data;
    logic sys_rst_n;
    wire load_ready, boot_run, boot_error, boot_timeout;
    wire result_valid, result_data, irq_gemm;
    always #6 clk = ~clk;
    r4_standalone dut(.*);
    integer mode, writes, reads, i, j;
    reg [31:0] crc;
    reg [64:0] bits;
    function automatic [31:0] sample(input integer num);
        sample = (32'h9e3779b9 * num) ^ 32'h59af0861;
    endfunction

    // Observe only. Check all rising-edge write/verify requests independently.
    always @(posedge clk or negedge sys_rst_n) begin
        if(!sys_rst_n) begin writes=0; reads=0; end
        else begin
            if(dut.boot_ce === 1) begin
                if(boot_run!==0 || boot_error!==0) $fatal(1,"ownership");
                if(dut.boot_we === 1) begin
                    if (writes>=4096 || reads!=0 || dut.boot_addr!==writes[11:0] ||
                        dut.boot_wdata!==sample(writes)) $fatal(1,"write %d",writes);
                    writes = writes + 1;
                end else begin
                    if(dut.boot_we!==0 || reads>=4096 || writes!=4096 ||
                       dut.boot_addr!==reads[11:0]) $fatal(1,"read %d",reads);
                    reads = reads + 1;
                end
            end else if(dut.boot_ce!==0) $fatal(1,"unknown enable");
        end
    end

    task automatic init;
        begin
            #2 sys_rst_n=0; load_valid=0; load_data=0;
            #1;
            if({boot_run,boot_error,boot_timeout,result_valid,result_data,irq_gemm,load_ready,dut.boot_ce} !== 8'b0)
                $fatal(1,"asynchronous clear");
            repeat (3) @(negedge clk);
            #2 sys_rst_n=1; @(negedge clk); if(load_ready!==0) $fatal(1,"early ready");
            @(negedge clk);
            if ({boot_run,boot_error,boot_timeout,load_ready}!==4'b0001) $fatal(1,"ready");
        end
    endtask

    task automatic frame(input integer n);
        integer k;
        begin
            for(k=0; k<n; k=k+1) begin
                if({load_ready,boot_error,boot_run,result_valid}!==4'b1000)
                    $fatal(1,"ready at %d",k);
                load_valid=1;
                if(k<131072) load_data=sample(k>>5)>>(k%32);
                else load_data=crc[k%32];
                @(negedge clk);
            end
        end
    endtask
    initial begin
        if(!$value$plusargs("MODE=%d",mode)) $fatal(1,"missing MODE");
        if(!$value$plusargs("CRC=%h",crc)) $fatal(1,"missing CRC");
        init();
        if(mode==0) begin
            // Acquire last legal IDLE cycle. Then abort a partial image.
            repeat (1048575) @(negedge clk);
            frame(77); if(writes!=2) $fatal(1,"short write");
            init();
            frame(131104);
            load_valid=0; repeat(811) @(negedge clk);
            if(reads<1 || boot_run!==0) $fatal(1,"abort verification");
            init();
        end
        if(mode==5) begin
            repeat(1048575) @(negedge clk);
            if({load_ready,boot_error,boot_timeout}!==3'b100) $fatal(1,"early timeout");
            @(negedge clk);
            repeat(10) begin
                load_valid=1;
                if({load_ready,boot_error,boot_timeout,boot_run}!==4'b0110)
                    $fatal(1,"timeout/hold");
                @(negedge clk);
            end
            $display("BOUNDARY_PASS mode=5 timeout=1048576"); $finish;
        end
        frame(131104);
        load_valid=0;
        if({load_ready,boot_error,boot_run}!==3'b000) $fatal(1,"stop");
        @(negedge clk);
        for(i=0; i<139264; i=i+1) begin
            if({load_ready,boot_error,boot_run,result_valid}!==4'b0000) $fatal(1,"verify %d",i);
            @(negedge clk);
        end
        if(reads!=4096 || writes!=4096) $fatal(1,"counts");
        load_valid=1;
        if(mode>=2) begin
            repeat(5) begin
                if({boot_error,boot_timeout,boot_run,result_valid,load_ready}!==5'b10000)
                    $fatal(1,"bad verification accepted / wrong timeout");
                @(negedge clk);
            end
            $display("BOUNDARY_PASS mode=%0d rejected-readback reads=%0d writes=%0d",mode,reads,writes);
            $finish;
        end
        // Normal verification passed, pin activity no longer controls P0.
        if({boot_run,boot_timeout,boot_error,load_ready}!==4'b1000) $fatal(1,"run");
        for(i=0; i<12; i=i+1) begin
            if(result_valid!==0) $fatal(1,"early frame");
            @(negedge clk);
        end
        for(j=0; j<65; j=j+1) begin
            if(result_valid!==1 || boot_run!==1 || load_ready!==0) $fatal(1,"invalid frame");
            bits[j] = result_data;
            @(negedge clk);
        end
        if(bits!=={mode!=1,(mode==1?32'h0:32'h912345de),32'h082301f0}) $fatal(1,"wrong pin bits %h",bits);
        repeat(75) begin
            if({result_valid,load_ready,boot_run,boot_error,dut.boot_ce}!==5'b00100)
                $fatal(1,"duplicate frame");
            @(negedge clk);
        end
        $display("BOUNDARY_PASS mode=%0d verified=4096 words packet=%h",mode,bits);
        if(mode==1) begin
            init(); frame(131104); load_valid=0;
            repeat(139264+1+12+14) @(negedge clk);
            if(result_valid!==1) $fatal(1,"expected partial TX");
            init(); if(result_valid!==0) $fatal(1,"TX not cleared");
            $display("ABORT_TX_PASS");
        end
        $finish;
    end
    initial begin #75000000; $fatal(1,"host watchdog"); end
endmodule
