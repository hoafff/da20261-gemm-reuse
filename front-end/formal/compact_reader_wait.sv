// A contiguous run with loader credit, no beat, no response and no outstanding
// request is bounded by one CREDIT + four byte steps before a beat or demand.
// The issuer and the command-to-frame correspondence are separate obligations.
module reader_wait_checks(input logic clk,rst_n,ir,iv,want,waiting,response,
                                halt,fatal_edge,native_cancel,start,
                           input logic [2:0] state, input logic [1:0] lane);
    logic [2:0] idle=0;
    logic past_valid=0;
    wire feeding=state==1 || state==2 || state==3; // CREDIT, GATHER, EMIT
    wire silent=rst_n && !start && !halt && !fatal_edge && !native_cancel &&
                feeding && ir && !iv && !waiting && !response && !want;
    always @(posedge clk) begin
        past_valid<=1;
        if(!past_valid) assume(!rst_n);
        if(silent) begin
            assert(idle<5);
            idle<=idle+1;
        end else idle<=0;
        if(past_valid && rst_n && $past(silent)) begin
            if($past(state)==1) assert(state==2 && lane==0);
            else assert(state==3 || (state==2 && lane>$past(lane)));
        end
        cover(silent && state==1);
        cover(idle>=3 && iv && ir && rst_n && !halt && !start);
    end
endmodule
bind r4_reader reader_wait_checks checks(.state(state),.*);
