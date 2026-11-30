// Logical operand-store macro. Byte write enables, synchronous read, held output.
module r4_operand_sram (
    input  logic clk, re, we,
    input  logic [6:0] addr,
    input  logic [3:0] wmask,
    input  logic [31:0] wdata,
    output logic [31:0] rdata
);
    logic [31:0] mem [0:127];
    always_ff @(posedge clk) begin
        if (we) begin
            for (int b=0; b<4; b++)
                if (wmask[b]) mem[addr][8*b+:8] <= wdata[8*b+:8];
        end else if (re) rdata <= mem[addr];
    end
endmodule
