`timescale 1ns/1ps
// No DUT or FPGA hierarchy access. Illustrative pin delays, not pad or board models.
module tb_kiwi;
    bit ref_clk, demo;
    logic reset_n;
    always #18.519 ref_clk = ~ref_clk;
    integer test, tx, rx, elapsed, run_at, reply_at, ready_edges;
    localparam integer LENGTH = 131104;
    wire ch_clk, rst, valid, data;
    wire [2:0] status;
    wire clk, sys_rst_n, load_valid, load_data;
    wire load_ready, boot_run, boot_error, boot_timeout, result_valid, result_data, irq_gemm;
    r4_standalone chip (.*);

    assign #7 clk = ch_clk;
    assign #13 sys_rst_n = rst;
    assign #13 load_valid = valid;
    assign #13 load_data = data ^ (test==2 && tx==LENGTH-1);

    wire ready_i, run_i, error_i, timeout_i, valid_i, data_i;
    assign #19 ready_i = load_ready && test!=1 && !(test==11 && tx==256);
    assign #19 run_i = (boot_run || (test==12 && tx==LENGTH)) && test!=13;
    assign #19 error_i = boot_error;
    assign #19 timeout_i = boot_timeout || (load_ready && test==10);
    assign #19 valid_i = (result_valid && test!=8 && !(test==6 && rx==51))
                         || (test==7 && rx==65);
    assign #19 data_i = result_data ^ ((test==3 && rx==0) ||
                                     (test==4 && rx==63) || (test==5 && rx==64));

    // Select one of two constant builds before simulation reset, never in hardware.
    wire [1:0] clock_pair, rst_pair, valid_pair, data_pair;
    wire [2:0] status_pair [0:1];
    for (genvar d=0; d<2; d=d+1) begin : builds
        kiwi_host #(.DEMO(d==1)) host (
            .ref_clk, .reset_n(reset_n && (demo==(d==1))),
            .chip_clk(clock_pair[d]), .sys_rst_n(rst_pair[d]),
            .load_valid(valid_pair[d]), .load_data(data_pair[d]),
            .load_ready(ready_i), .boot_run(run_i), .boot_error(error_i),
            .boot_timeout(timeout_i), .result_valid(valid_i), .result_data(data_i),
            .status(status_pair[d])
        );
    end
    assign ch_clk = clock_pair[demo];
    assign {rst, valid, data, status} = {rst_pair[demo], valid_pair[demo], data_pair[demo], status_pair[demo]};

    reg [31:0] expected [0:4096];
    reg [64:0] response;
    bit previous_clk;
    reg [2:0] previous_pins;
    integer edges = 0;
    always @(negedge ref_clk) begin
        edges = edges + 1;
        if (ch_clk !== edges[3]) $fatal(1,"forwarded clock at %0d",edges);
        if (edges>1 && previous_pins !== {rst, valid, data} &&
                !(previous_clk && !ch_clk)) $fatal(1,"off-phase host change");
        previous_clk = ch_clk;
        previous_pins = {rst, valid, data};
    end

    // Check actual accepted bits at ASIC pins, independently monitor the raw
    // result packet at the documented rising edge, before any return fault.
    always @(posedge clk) begin
        if (!sys_rst_n) begin
            tx=0; rx=0; elapsed=0; run_at=0; reply_at=0; ready_edges=0; response=0;
        end else begin
            if (^{load_ready,boot_run,boot_error,boot_timeout,result_valid,result_data,
                            load_valid,load_data,irq_gemm} === 1'bx) $fatal(1,"unknown pin");
            if (load_ready && tx==0) ready_edges=ready_edges+1;
            if (load_valid) begin
                if (!load_ready || tx>=LENGTH) $fatal(1,"invalid beat %0d",tx);
                if (load_data !== (expected[tx/32][tx%32] ^ (test==2 && tx==LENGTH-1)))
                    $fatal(1,"bit order/payload/CRC %0d",tx);
                // Move corruption select only after this ASIC edge.
                tx=tx+1;
            end else if (tx>0 && tx<LENGTH) $fatal(1,"host gap");
            if (tx>0) elapsed=elapsed+1;
            if (boot_run && !run_at) run_at=elapsed-1;
            if (result_valid) begin
                if (!boot_run || rx>=65) $fatal(1,"bad raw result");
                if (rx==0) reply_at=elapsed-1;
                if (elapsed-1-reply_at!=rx) $fatal(1,"raw result gap");
                response[rx]=result_data;
                rx=rx+1;
            end
        end
    end

    initial begin
        integer d;
        reg [2:0] wanted;
        if (!$value$plusargs("DEMO=%d",d) || d<0 || d>1) $fatal(1,"DEMO");
        demo = d==1;
        if (!$value$plusargs("CASE=%d",test)) $fatal(1,"CASE");
        if (demo) $readmemh("demo1.mem",expected);
        else $readmemh("demo0.mem",expected);
        case (test)
            0,9: wanted=1;
            1,8,10,13: wanted=2;
            2: wanted=3;
            11,12: wanted=4;
            3,4,5: wanted=5;
            6: wanted=6;
            7: wanted=7;
            default: $fatal(1,"CASE");
        endcase
        reset_n=1;
        repeat (10) begin
            @(negedge ch_clk);
            if ({rst,valid,data,status}!==0) $fatal(1,"armed before reset");
        end
        #47 reset_n=0;
        repeat (6) @(negedge ch_clk);
        #57 reset_n=1;
        if (test==9) begin
            wait (tx==12345);
            #47 reset_n=0;
            repeat (5) @(negedge ch_clk);
            if (rst!==0 || status!==0 || tx!=0 || boot_run!==0) $fatal(1,"reset recovery");
            #67 reset_n=1;
        end
        wait (status!==0);
        #31;
        if (status!==wanted || rst!==(wanted==1) || valid!==0)
            $fatal(1,"unexpected status %d (wanted %d), rst=%b tx=%d rx=%d",status,wanted,rst,tx,rx);
        if (wanted==1 && (tx!=LENGTH || run_at!=270369 || rx!=65 || ready_edges!=2))
            $fatal(1,"protocol tx=%d run=%d rx=%d ready_edges=%d",tx,run_at,rx,ready_edges);
        $display("HOST demo=%0d case=%0d status=%0d tx=%0d ready=%0d run=%0d first=%0d rx=%0d packet=%017h elapsed=%0d",
                 d,test,status,tx,ready_edges,run_at,reply_at,rx,response,elapsed);
        repeat (12) begin
            @(negedge ch_clk);
            if (status!==wanted || rst!==(wanted==1) || valid!==0 ||
                boot_run!==(wanted==1) || result_valid!==0) $fatal(1,"terminal not held");
        end
        $finish;
    end
    initial begin
        repeat (400000) @(posedge ch_clk);
        $fatal(1,"simulation limit");
    end
endmodule
