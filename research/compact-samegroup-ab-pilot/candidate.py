#!/usr/bin/env python3
"""Build one scratch Compact V4 candidate; the off parameter is the serial control."""
from pathlib import Path
import hashlib,sys
SRC,OUT=(Path(x) for x in sys.argv[1:])
h=lambda b:hashlib.sha256(b).hexdigest()
b=SRC.read_bytes()
if h(b)!='81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500':raise ValueError('unknown base')
S=b.decode()
def one(a,z):
    global S
    if S.count(a)!=1:raise ValueError(a)
    S=S.replace(a,z)
one('module r4_core #(parameter bit A_ONLY=0, RETAIN_A=0)(',
    'module r4_core #(parameter bit A_ONLY=0, RETAIN_A=0, SAMEGROUP_AB=0)(')
one("""    wire load = state==LOAD_A || state==LOAD_B;
    wire gather = state==READ_WORDS;
    wire compute = state==ISSUE || state==RETIRE;
    wire chunk_phase = load || state==PLAN || gather || compute;""","""    localparam bit AB_OVERLAP = A_ONLY && TK==64 && SAMEGROUP_AB;
    logic a_started; // one explicit scheduler bit; no new operand payload
    wire ab_group = AB_OVERLAP && state==LOAD_B;
    wire ab_prep = ab_group && !a_started;
    // B queues stop at the originally checked last word even if A is still gathering.
    wire load = state==LOAD_A || (state==LOAD_B && !(ab_group && b_written));
    wire gather = state==READ_WORDS || (ab_group && a_started);
    wire compute = state==ISSUE || state==RETIRE;
    wire chunk_phase = state==LOAD_A || state==LOAD_B || state==PLAN || gather || compute;""")
one('if(state==PLAN) slab_a[i]<=0;','if(state==PLAN || ab_prep) slab_a[i]<=0;')
one("""    wire reader_fault = (state==PLAN || gather || compute) &&
        (!a_written || !b_written || |(need_a & ~a_in_range) ||
         (!A_ONLY && |(need_b & ~b_in_range)) || (slab_valid && slab_tag!=group_tag) ||
         (state==PLAN && A_ONLY && have_b!=need_b));""","""    // Only read A early once the current chunk owns both reservation and loaded A.
    wire reader_fault = (state==PLAN || gather || compute || ab_prep) &&
        (!a_written || (!ab_group && !b_written) || |(need_a & ~a_in_range) ||
         (!A_ONLY && |(need_b & ~b_in_range)) || (slab_valid && slab_tag!=group_tag) ||
         (state==PLAN && A_ONLY && have_b!=need_b));
    wire ab_b_pop = ab_group && load_intent;
    wire ab_b_last = ab_b_pop && final_word;
    wire [31:0] ab_a_after = have_a | (response_valid ? return_a : 32'b0);
    wire [31:0] ab_b_after = have_b | (ab_b_pop ? stream_b : 32'b0);
    wire ab_a_done = gather && remain==0 && ab_a_after==need_a &&
        (response_valid || (reserved_a|reserved_b)==0);
    wire ab_b_done = ab_b_after==need_b &&
        (b_written ? (icount==0 && accepted==0 && written==0) :
                     (ab_b_last && icount==1 && accepted==frame_words && !(iv && ir)));
    wire ab_join = ab_group && a_started && ab_a_done && ab_b_done;
    // Both mask/debt boundaries are independently checked. A-last while B stalls
    // is legal, as is a committed B-last awaiting A with native admission closed.
    wire ab_fault = ab_group &&
        ((ab_prep && (remain!=0 || response_valid || have_a!=0 || have_b!=0 ||
                     reserved_a!=0 || reserved_b!=0 || b_written)) ||
         (ab_b_last && ab_b_after!=need_b) ||
         (b_written && (!a_started || !ab_b_done)));
""")
one("""    wire missing_lanes = gather && remain==0 && (!response_valid ||
        (have_a|return_a)!=need_a || (have_b|return_b)!=need_b);""","""    wire missing_lanes = gather && remain==0 &&
        (ab_group ? !ab_a_done :
         (!response_valid || (have_a|return_a)!=need_a || (have_b|return_b)!=need_b));""")
one('issue_read_fault || response_fault || missing_lanes || pipeline_fault || pack_fault;',
    'issue_read_fault || response_fault || missing_lanes || pipeline_fault || pack_fault || ab_fault;')
one("            slab_valid<=0; slab_tag<='0; remain<=0;",
     "            slab_valid<=0; a_started<=0; slab_tag<='0; remain<=0;")
one("            chunk_reserved<=0; c_owned<=0; slab_valid<=0; response_valid<=0;",
     "            chunk_reserved<=0; c_owned<=0; slab_valid<=0; a_started<=0; response_valid<=0;")
one("""            response_valid<=ram_re;
            if(ram_re) begin
                remain[read_index]<=0; response_index<=read_index; response_tag<=slab_tag;
                reserved_a<=read_a; reserved_b<=read_b;
            end
            if(response_valid) begin
                have_a<=have_a | return_a; have_b<=have_b | return_b;
            end""","""            response_valid<=ram_re;
            if(ram_re) begin
                remain[read_index]<=0; response_index<=read_index; response_tag<=slab_tag;
                reserved_a<=read_a; reserved_b<=read_b;
            end else if(ab_group && response_valid) begin
                reserved_a<=0; reserved_b<=0;
            end
            if(response_valid) begin
                have_a<=have_a | return_a;
                if(!ab_group) have_b<=have_b | return_b;
            end
            if(ab_b_pop) have_b<=ab_b_after;
            if(!ab_group || ab_join) a_started<=0;
            if(ab_prep) begin
                a_started<=1;
                slab_valid<=1; slab_tag<=group_tag; remain<=required;
                have_a<=0; issue_ctx<=0; retire_ctx<=0;
            end""")
one("""                LOAD_A,LOAD_B: if(load_intent) begin
                    if(A_ONLY && state==LOAD_B) have_b<=have_b | stream_b;
                    if(final_word) begin
                        accepted<=0; written<=0;
                        if(state==LOAD_A) begin a_written<=1; state<=LOAD_B; end
                        else begin b_written<=1; state<=PLAN; end
                    end
                end""","""                LOAD_A,LOAD_B: begin
                    if(load_intent) begin
                        if(A_ONLY && state==LOAD_B && !ab_group) have_b<=have_b | stream_b;
                        if(final_word) begin
                            accepted<=0; written<=0;
                            if(state==LOAD_A) begin a_written<=1; state<=LOAD_B; end
                            else begin
                                b_written<=1;
                                if(!ab_group) state<=PLAN;
                            end
                        end
                    end
                    if(ab_join) state<=ISSUE;
                end""")
OUT.write_text(S)
print('candidate SHA256',h(OUT.read_bytes()))

