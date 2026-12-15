`timescale 1ns / 1ps
// Pin-only stimulus and response. The companion observe.svh is read-only
// instrumentation; build with -DBOOT_BLACK_BOX for a pins-only test.
module tb_pins;
    bit clk;
    logic sys_rst_n, load_valid, load_data;
    wire load_ready, boot_error, boot_timeout, boot_run, irq_gemm, result_valid, result_data;
    r4_standalone dut(.*);
    always #6 clk = !clk;

    // Local *host* transfer words, NOT the DUT memory.
    logic [31:0] tx [0:4096];
    integer mode;
    integer limit;
    localparam integer LENGTH = 4097*32;
    localparam integer VERIFY = 4096*34;
    localparam integer DEADLINE = 1048576;

    task automatic cold;
        begin
            load_valid = 0;
            load_data = 0;
            sys_rst_n = 1;
            #2 sys_rst_n = 0;
            repeat (4) @(negedge clk);
            if ({load_ready,boot_run,boot_error,boot_timeout,result_valid,result_data,irq_gemm} !== 0)
                $fatal(1, "reset");
            sys_rst_n = 1;
            @(negedge clk);
            if (load_ready !== 0 || boot_run !== 0) $fatal(1,"early release");
            @(negedge clk);
            if (load_ready !== 1 || boot_run !== 0) $fatal(1,"late release");
        end
    endtask

    task automatic send_bits(input integer count);
        begin
            for (integer b = 0; b < count; b = b + 1) begin
                if (load_ready !== 1 || {boot_run,boot_error,boot_timeout,result_valid,irq_gemm} !== 0)
                    $fatal(1, "unexpected status at beat %0d", b);
                load_valid = 1;
                load_data = tx[b/32][b%32] ^ ((mode == 1 && b==97801) || (mode==2 && b==LENGTH-1));
                @(negedge clk);
            end
            load_valid = 0;
            load_data = 0;
        end
    endtask

    task automatic require_fail;
        begin
            // A new stream alone must not recover the closed interface.
            load_valid = 1;
            repeat(256) begin
                if (boot_error !== 1 || boot_timeout !== (mode==6) ||
                    {boot_run,load_ready,result_valid,result_data,irq_gemm} !== 0)
                    $fatal(1,"error not latched");
                @(negedge clk);
            end
            $display("BOOT_REJECT case=%0d timeout=%b", mode,boot_timeout);
        end
    endtask

    task automatic receive;
        integer cycles;
        begin
            repeat(VERIFY) begin
                if ({boot_run,load_ready,boot_timeout,boot_error,result_valid,irq_gemm} !== 0)
                    $fatal(1,"readback/handoff");
                @(negedge clk);
            end
            if (boot_run !== 1) $fatal(1,"boot failed at fixed handoff edge");
            // Deliberately leave host pins active in RUN for mode 9.
            cycles = 0;
            while (result_valid !== 1) begin
                if (boot_run !== 1 || {load_ready,boot_error,boot_timeout} !== 0)
                    $fatal(1,"bad run state");
                if (cycles >= limit) $fatal(1,"host result timeout");
                if (mode == 9) begin load_valid = 1; load_data = cycles[2]; end
                cycles = cycles + 1;
                @(negedge clk);
            end
            $display("RESULT_AT active_edges=%0d",cycles);
            $write("PIN_BITS ");
            for (integer b = 0; b < 65; b = b + 1) begin
                @(posedge clk);
                if (result_valid !== 1 || $isunknown(result_data)) $fatal(1,"result pin");
                $write("%b",result_data);
            end
            $display("");
            repeat(80) begin
                @(negedge clk);
                if ({result_valid,result_data,boot_error,boot_timeout,load_ready} !== 0 ||
                    boot_run !== 1) $fatal(1,"result length");
            end
            $display("BOOT_PASS case=%0d",mode);
        end
    endtask

    initial begin
        string path;
        if (!$value$plusargs("TX=%s",path)) $fatal(1,"missing +TX");
        $readmemh(path, tx);
        if (!$value$plusargs("CASE=%d",mode)) mode=0;
        if (!$value$plusargs("BOUND=%d",limit)) limit=100000;
        if (mode<0 || mode>9 || mode==8) $fatal(1,"bad test id");
        cold();
        if (mode==6) begin
            repeat(DEADLINE) begin
                if (load_ready !== 1 || boot_error !== 0) $fatal(1,"deadline");
                @(negedge clk);
            end
            require_fail();
        end else begin
            if (mode==5) begin
                send_bits(32771);
                cold();
            end
            if (mode==7) begin
                send_bits(LENGTH);
                repeat(3302) @(negedge clk);
                cold();
            end
            send_bits(mode == 3 ? 4545 : LENGTH);
            load_valid = (mode==4);
            @(negedge clk); // sample low-valid delimiter (or malformed tail)
            load_valid = 0;
            if (mode>=1 && mode<=4) require_fail();
            else receive();
        end
        $finish;
    end
`ifndef BOOT_BLACK_BOX
    `include "observe.svh"
`endif
endmodule
