// Existential smoke test through reset using a real core, without cutpoints.
// Program one descriptor through the APB master outputs, then leave CPU quiet.
module reach(input wire clk);
    logic [5:0] cycle=0;
    always @(posedge clk) if (cycle!=63) cycle<=cycle+1;
    wire sys_rst_n=cycle>=2;
    wire irq_gemm;
    logic [304:0] env;
    r4_soc #(.A_ONLY(1),.RETAIN_A(1),.DMA_E1(1)) dut(.*);
    wire [5:0] index=(cycle-6'd4)>>1;
    always_comb begin
        env=0;
        if (cycle>=4 && cycle<20) begin
            env[104+:32]=32'h40001000+(index==7 ? 32'h18 : 32'h20+4*index);
            env[136]=1;
            env[137+:4]=15;
            env[141]=1;
            env[142]=cycle[0];
            case(index)
                3: env[143+:32]=32'h1000;
                4: env[143+:32]=32'h2000;
                5: env[143+:32]=32'h3000;
                6: env[143+:32]=0;
                default: env[143+:32]=1;
            endcase
        end
    end
    logic started=0, wrote=0;
    always @(posedge clk) begin
        if(dut.launch) started<=1;
        if(dut.fabric.dma_access && dut.dwr && dut.daddr==32'h3000) wrote<=1;
        cover(started && wrote && dut.control.state==3 && dut.control.watch_limit==0 &&
            !dut.lock && dut.control.pending[0] && dut.committed==1);
    end
endmodule
