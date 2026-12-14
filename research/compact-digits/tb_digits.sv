`timescale 1ns/1ps
module tb_digits;
    `include "compact_boot.svh"
    int rows, mode, tick, launch_at, done_at, marker1, marker2, irqs, labels, writes, a, b, idx, gap, peak;
    bit seen[0:319];
    logic [31:0] gold[0:351];
    initial begin
        string path;
        wait(loaded);
        rows=image['hf80/4];
        mode=image['hf8c/4];
        if(rows<1 || rows>32 || mode>1 || !$value$plusargs("GOLD=%s",path)) $fatal(1,"bad fixture");
        $readmemh(path,gold,0,11*rows-1);
    end
    always @(posedge clk) if (dut.rst_n) begin
        tick++;
        if (tick>1000000 || dut.fatal_edge || dut.native_err || dut.derr) $fatal(1,"timeout or fault");
        if (dut.cpu.w_hz_trap_taken) begin
            if (!dut.cpu.w_csr_int_req) $fatal(1,"unexpected trap");
            irqs++;
        end
        if (dut.launch) begin
            if (launch_at || !marker1) $fatal(1,"launch order");
            launch_at=tick;
        end else if (launch_at && !done_at) begin
            if (dut.control.watch_count!=gap || dut.m!=rows || dut.n!=10 || dut.k!=76 ||
                dut.a!='h1000 || dut.b!='h2000 || dut.c!='h3000) $fatal(1,"descriptor or WD");
            if (dut.control.progress || dut.complete) gap=0;
            else gap++;
            if(gap>peak) peak=gap;
        end
        if (dut.fabric.dma_access) begin
            if (!launch_at || done_at) $fatal(1,"DMA lifetime");
            if (dut.dwr) begin
                idx=(dut.daddr-'h3000)>>2;
                if (idx<0 || idx>=10*rows || seen[idx] || dut.daddr[1:0]!=0) $fatal(1,"scatter C");
                if (dut.ddata!==gold[idx]) $fatal(1,"DIGIT_DOT index=%0d",idx);
                seen[idx]=1;
                writes++;
            end else if (dut.daddr>=dut.a && dut.daddr<dut.end_a) a++;
            else if (dut.daddr>=dut.b && dut.daddr<dut.end_b) b++;
            else $fatal(1,"input ownership");
        end
        if (dut.complete) begin
            if (!launch_at || done_at || writes!=10*rows) $fatal(1,"completion order");
            done_at=tick;
        end
        if (dut.fabric.cpu_access && dut.c_write && dut.c_strb==15) begin
            if (dut.c_addr=='hf90) begin
                if (dut.c_wd==1 && !marker1) marker1=tick;
                else if(dut.c_wd==2 && labels==rows && !marker2) marker2=tick;
                else $fatal(1,"marker");
            end
            if (dut.c_addr=='hffc) begin
                if (!done_at || labels>=rows || dut.c_wd!==gold[10*rows+labels])
                    $fatal(1,"DIGIT_LABEL index=%0d",labels);
                labels++;
            end
            if (dut.c_addr=='hff8) begin
                if(dut.c_wd || labels!=rows || !marker2 || irqs!=mode || !a || !b) $fatal(1,"exit");
                $display("DIGITS rows=%0d irq=%0d A=%0d B=%0d C=%0d job=%0d app=%0d boot=%0d gap=%0d",
                       rows,irqs,a,b,writes,done_at-launch_at,marker2-marker1,tick,peak);
                $finish;
            end
        end
    end
endmodule
