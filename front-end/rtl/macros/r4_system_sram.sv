// Logical 1RW+1R macro. The fabric suppresses P1 on a same-word P0 write.
module r4_system_sram (
    input  logic clk, ce0, we0,
    input  logic [11:0] addr0,
    input  logic [3:0] wmask0,
    input  logic [31:0] wdata0,
    output logic [31:0] rdata0,
    input  logic ce1,
    input  logic [11:0] addr1,
    output logic [31:0] rdata1
);
    logic [31:0] mem [0:4095];
    always_ff @(posedge clk) begin
        if (ce1) rdata1 <= mem[addr1];
        if (ce0) begin
            if (we0) begin
                for (int b=0; b<4; b++)
                    if (wmask0[b]) mem[addr0][8*b+:8] <= wdata0[8*b+:8];
            end else rdata0 <= mem[addr0];
        end
    end
endmodule
