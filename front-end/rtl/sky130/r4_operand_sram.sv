// The native port performs exactly one read or byte-enabled write per edge.
module r4_operand_sram (
    input  logic clk, re, we,
    input  logic [6:0] addr,
    input  logic [3:0] wmask,
    input  logic [31:0] wdata,
    output logic [31:0] rdata
);
    sram22_128x32m4w8 ram (
        .clk, .rstb(1'b1), .ce(re || we), .we, .wmask, .addr,
        .din(wdata), .dout(rdata)
    );
endmodule
