// Four signed 8x8 products summed without truncation. Pipeline enable lives in r4_core.
module r4_dot4 (
    input  logic [31:0] a, b,
    output logic signed [17:0] sum
);
    always_comb begin
        logic signed [15:0] product;
        sum = '0;
        for (int i=0; i<4; i++) begin
            product = $signed(a[8*i+:8]) * $signed(b[8*i+:8]);
            sum = sum + {{2{product[15]}}, product};
        end
    end
endmodule
