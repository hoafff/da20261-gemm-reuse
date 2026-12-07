// Shared physical SoC and reset-time bank preload for Compact firmware tests.
    bit clk, reset_n;
    always #6 clk = !clk;
    r4_soc #(.A_ONLY(1), .RETAIN_A(1), .DMA_E1(1)) dut(.clk, .sys_rst_n(reset_n), .irq_gemm());

    // The only backdoor operation is loading the boot image while in reset.
    logic [31:0] image [0:4095];
    bit loaded;
    initial begin
        string path;
        if (!$value$plusargs("IMAGE=%s", path)) $fatal(1,"missing RAM image");
        $readmemh(path, image);
        loaded = 1;
        repeat (4) @(negedge clk);
        reset_n = 1;
    end
    for (genvar i=0; i<8; i++) begin
        initial begin
            wait(loaded);
            for (int row=0; row<512; row++)
                dut.fabric.u_sysram.banks[i].ram.mem[row] = image[512*i+row];
        end
    end
