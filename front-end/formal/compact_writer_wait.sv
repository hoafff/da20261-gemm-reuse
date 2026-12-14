// The writer grants the next native C beat or generates a write demand.
// The scheduler owes a response for every pending writer slot.
module writer_wait_checks(input logic clk,rst_n,live,monitor_live,halt,fatal_edge,start,
    input logic [15:0] m,n,input logic slot_full,pending,ordy,want,chosen,write_ok,
    input logic had_output,bad_meta,held_panel_end,
    input logic [4:0] p_accept,committed,panels,
    input logic [7:0] write_panel,input logic [5:0] write_q,input logic [6:0] ack_words);
    logic past_valid=0;
    always @(posedge clk) begin
        past_valid<=1;
        if(!past_valid) assume(!rst_n);
        if (rst_n) begin
            // Match the command / live phases. Ignore new jobs before stream start.
            assume(monitor_live==(live || start));
            assume(!halt && !fatal_edge);
            assume(!start || !live);
            assume(!chosen || want);
            assume(!write_ok || pending);
            assume(!had_output || !bad_meta);
            if (live) begin
                assume(past_valid && $past(rst_n));
                assume($past(start || live));
                assume(m==$past(m) && n==$past(n));
            end
            if (live) begin
                assume(m>0 && m<=32 && n>0 && n<=32);
                assert(pending==0 || slot_full);
                assert(!slot_full || want || pending);
                assert(p_accept==committed || (slot_full && held_panel_end && p_accept==committed+1));
                if(slot_full) assert(write_panel==committed && write_q==ack_words);
                if(committed<panels && !slot_full) assert(ordy);
                if(past_valid && $past(rst_n && live && pending && write_ok)) assert(!slot_full);
                cover(slot_full && pending && write_ok && held_panel_end);
                cover(slot_full && !pending && want && !chosen);
            end
        end
    end
endmodule
bind r4_writer writer_wait_checks checks(.*);
