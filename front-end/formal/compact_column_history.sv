// Check actual registered column state across commands, stalls, faults and reset.
module column_history_checks(
    input logic clk, rst_n, cmd_valid, cmd_ready, fatal_now,
    input logic [15:0] m, n, k, nd,
    input logic [5:0] n0
);
    logic sampled = 0;
    wire accepted = cmd_valid && cmd_ready && !fatal_now &&
                    m >= 1 && m <= 32 && n >= 1 && n <= 32 && k >= 1 && k <= 128;
    always @(posedge clk) begin
        sampled <= 1;
        if (!sampled) assume(!rst_n);
        if (sampled) begin
            assert(nd <= 32 && n0[2:0] == 0);
            assert(nd == 0 ? n0 == 0 : {10'b0,n0} < nd);
            if (!rst_n || !$past(rst_n)) begin
                assert(nd == 0 && n0 == 0);
            end else if ($past(accepted)) begin
                assert(nd == $past(n) && n0 == 0);
            end else begin
                assert(nd == $past(nd));
                if (n0 != $past(n0))
                    assert(n0 == 0 || n0 == $past(n0) + 6'd8);
            end
        end
    end
endmodule

bind r4_core column_history_checks checks(.*);
