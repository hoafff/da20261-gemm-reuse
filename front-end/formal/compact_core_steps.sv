// Local transition lemmas, with arbitrary initial state and arbitrary required bitmap.
// Real control checks gate legal steps, including empty FIFO at RESERVE. Cover witnesses are local antecedents, not boot traces.
module compact_core_steps(input logic clk,rst_n,fatal_now,iv,ir,ov,ordy,
    input logic [3:0] state,issue_ctx,last_ctx,
    input logic [1:0] icount,
    input logic [127:0] required,remain,input logic [6:0] read_index,
    input logic response_valid,p0_live,p1_live,c_owned,commit_fire,
    input logic pack_ready,load_intent,final_word,last_group,last_chunk,
    input logic strip_a_retained,admit,input logic [3:0] ocount,
    input logic [8:0] accepted,written);
    localparam CLEAR=1, A=2, B=3, PLAN=4, READS=5, ISSUE=6, RETIRE=7, PACK=8, RESERVE=12;
    logic past_valid=0;
    wire normal=rst_n && !fatal_now;
    wire load=state==A || state==B;
    wire [127:0] cleared=remain & ~(128'b1<<read_index);
    always @(posedge clk) begin
        past_valid<=1;
        if(normal) begin
            if(state==READS && remain!=0) assert(remain[read_index]);
            if(state==ISSUE && c_owned) assert(!p1_live || commit_fire);
            if(load && admit && icount<2) assert(ir);
            if(state==PACK && ocount<8) assert(pack_ready);
        end
        if(past_valid && rst_n && $past(normal)) begin
            case ($past(state))
                CLEAR,RESERVE: begin
                    assert(state==($past(strip_a_retained)?B:A));
                    assert(accepted==$past(accepted) && written==$past(written));
                end
                A,B: if ($past(load_intent && !(iv && ir))) begin
                    if ($past(final_word)) assert(state==($past(state)==A ? B : PLAN) && !accepted && !written);
                    else assert(state==$past(state) && written==$past(written)+9'd1);
                end
                PLAN: assert(state==READS && remain==$past(required) && issue_ctx==0);
                READS: if ($past(remain!=0))
                    assert(state==READS && response_valid && remain==$past(cleared));
                    else if($past(response_valid)) assert(state==ISSUE);
                ISSUE: if ($past(c_owned)) begin
                    assert(p0_live);
                    if($past(issue_ctx==last_ctx)) assert(state==RETIRE);
                    else if($past(issue_ctx[3:2]<=last_ctx[3:2] && issue_ctx[1:0]<=last_ctx[1:0]))
                        assert(state==ISSUE && issue_ctx>$past(issue_ctx));
                end
                RETIRE: if ($past(c_owned)) begin
                    assert(!p0_live && p1_live==$past(p0_live));
                    if(state!=RETIRE)
                        assert(state==(!$past(last_group)?B:(!$past(last_chunk)?RESERVE:PACK)));
                end
                PACK: if($past(pack_ready && !ordy && ocount==0)) assert(ocount==1 && ov);
                default: ;
            endcase
        end
        cover(normal && state==READS && remain!=0);
        cover(normal && state==ISSUE && c_owned && issue_ctx==last_ctx);
        cover(normal && state==RETIRE && c_owned && commit_fire);
        cover(normal && state==B && load_intent && final_word && !(iv && ir));
        cover(normal && state==PACK && pack_ready && !ordy && ocount==0);
    end
endmodule
bind r4_core compact_core_steps checks(.state(state),.*);
