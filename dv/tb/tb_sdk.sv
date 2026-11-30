`timescale 1ns/1ps
module tb_sdk;
    localparam int RAM_WORDS = 4096;
    localparam int EXIT_ADDR = 'h0ff8, VALUE_ADDR = 'h0ffc;
    localparam int RESULT_ADDR = 'h0f94, CAUSE_ADDR = 'h0fa0, PC_ADDR = 'h0fa4;

    bit clk;
    logic reset_n = 0;
    always #6 clk = !clk;
    r4_soc dut(.clk, .sys_rst_n(reset_n), .irq_gemm());

    int max_cycles = 1_000_000;
    int unsigned cycles = 0, starts = 0, completes = 0, irqs = 0, dma_writes = 0;

    task automatic fail(input string message);
        $display("%s", message);
        $fatal(1, "tb_sdk stopped");
    endtask

    // Parse before narrowing so an oversized decimal cannot wrap to a valid limit.
    function automatic int cycle_limit(input string arg);
        int value = 0;
        int first = arg.getc(0) == "+" ? 1 : 0;
        for (int i = first; i < arg.len(); i++) begin
            int digit = int'(arg.getc(i)) - 48;
            if (digit < 0 || digit > 9) return 0;
            if (value > (32'sh7fff_ffff - digit) / 10) return 0;
            value = 10 * value + digit;
        end
        return value;
    endfunction

    function automatic bit whitespace(input int ch);
        return ch == 32 || (ch >= 9 && ch <= 13);
    endfunction

    function automatic int hex_digit(input int ch);
        if (ch >= "0" && ch <= "9") return ch - "0";
        if (ch >= "a" && ch <= "f") return ch - "a" + 10;
        if (ch >= "A" && ch <= "F") return ch - "A" + 10;
        return -1;
    endfunction

    // Eight hex digits per RAM word. Validate the characters before a two-state
    // simulator can coerce X/Z or truncate an overlong word.
    task automatic load_image(input string path);
        int fd, ch, digit;
        logic [31:0] word_value;
        fd = $fopen(path, "rb");
        if (fd == 0) fail("SDK_ERROR cannot open image supplied by +IMAGE");
        ch = $fgetc(fd);
        for (int i = 0; i < RAM_WORDS; i++) begin
            while (whitespace(ch)) ch = $fgetc(fd);
            if (ch == -1) fail($sformatf("SDK_ERROR image ended before word %0d", i));
            word_value = '0;
            for (int j = 0; j < 8; j++) begin
                digit = hex_digit(ch);
                if (digit < 0) fail($sformatf("SDK_ERROR image word %0d requires eight hex digits", i));
                word_value = {word_value[27:0], digit[3:0]};
                ch = $fgetc(fd);
            end
            if (ch != -1 && !whitespace(ch))
                fail($sformatf("SDK_ERROR image word %0d exceeds eight characters", i));
            dut.fabric.u_sysram.mem[i] = word_value;
        end
        while (whitespace(ch)) ch = $fgetc(fd);
        if (ch != -1) fail("SDK_ERROR extra data after image word 4095");
        if (!$feof(fd)) fail("SDK_ERROR read error at end of image");
        $fclose(fd);
    endtask

    initial begin : preload
        string image_path, arg;
        if (!$value$plusargs("IMAGE=%s", image_path) || image_path == "")
            fail("SDK_ERROR missing +IMAGE=<path>");
        if ($value$plusargs("MAX_CYCLES=%s", arg)) max_cycles = cycle_limit(arg);
        else if ($value$plusargs("MAX_CYCLES%s", arg) && arg == "") max_cycles = 0;
        if (max_cycles == 0) fail("SDK_ERROR +MAX_CYCLES must be a decimal integer in 1..2147483647");
        load_image(image_path);
        repeat (4) @(negedge clk);
        reset_n = 1;
    end

    wire full_write = dut.fabric.wr && dut.fabric.mask == 4'hf;
    wire cpu_store = dut.fabric.cpu_access && full_write;

    // Sample the same edge that writes P0. Include events on the exit cycle.
    always @(posedge clk) if (dut.rst_n) begin
        cycles++;
        if (dut.launch) starts++;
        if (dut.complete) completes++;
        if (dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req) irqs++;
        if (dut.fabric.dma_access && full_write) dma_writes++;

        if (cpu_store && dut.c_addr == VALUE_ADDR)
            $display("SDK_VALUE value=%0d", $signed(dut.fabric.wd));

        if (cpu_store && dut.c_addr == EXIT_ADDR) begin
            $display("SDK_EXIT code=%0d cycles=%0d starts=%0d completes=%0d irqs=%0d dma_writes=%0d",
                     $signed(dut.fabric.wd), cycles, starts, completes, irqs, dma_writes);
            $finish;
        end else if (cpu_store && dut.c_addr == RESULT_ADDR && dut.fabric.wd == 32'hbad) begin
            fail($sformatf("SDK_TRAP cause=0x%08x pc=0x%08x cycles=%0d",
                           dut.fabric.u_sysram.mem[CAUSE_ADDR/4], dut.fabric.u_sysram.mem[PC_ADDR/4], cycles));
        end else if (cycles == max_cycles) begin
            fail($sformatf("SDK_TIMEOUT cycles=%0d pc=0x%08x", cycles, dut.cpu.w_ex_mem_pc));
        end
    end
endmodule
