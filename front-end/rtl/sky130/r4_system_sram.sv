// P0 and P1 independently select a bank. Fabric arbitrates same-word writes.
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
    wire [31:0] q0 [0:7], q1 [0:7];
    for (genvar i = 0; i < 8; i++) begin : banks
        sky130_sram_2kbyte_1rw1r_32x512_8
`ifdef R4_MACRO_SIM
            #(.VERBOSE(0))
`endif
            ram (.clk0(clk), .csb0(!(ce0 && addr0[11:9] == 3'(i))),
                 .web0(!we0), .wmask0, .addr0(addr0[8:0]), .din0(wdata0), .dout0(q0[i]),
                 .clk1(clk), .csb1(!(ce1 && addr1[11:9] == 3'(i))),
                 .addr1(addr1[8:0]), .dout1(q1[i]));
    end

    // Q becomes valid after the falling edge. Capture the return on the
    // next rising edge, before the macro invalidates Q during the new access.
    logic read0, read1;
    logic [2:0] bank0, bank1;
    logic [31:0] held0, held1;
    always_ff @(posedge clk) begin
        read0 <= ce0 && !we0;
        read1 <= ce1;
        if (ce0 && !we0) bank0 <= addr0[11:9];
        if (ce1) bank1 <= addr1[11:9];
        if (read0) held0 <= q0[bank0];
        if (read1) held1 <= q1[bank1];
    end
    assign rdata0 = read0 ? q0[bank0] : held0;
    assign rdata1 = read1 ? q1[bank1] : held1;
endmodule
