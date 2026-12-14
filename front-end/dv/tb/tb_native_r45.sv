`timescale 1ns/1ps
// Direct r4.5 native port. Default runs golden jobs, fault injection and reset
// recovery. +CASE=0 selects golden jobs, 1..17 selects one fault, and +SWEEP
// exercises every baseline rm/rn/rk with a separate job per shape.
module tb_native_r45 #(parameter bit A_ONLY=0, RETAIN_A=0, COMPACT=0);
    localparam int TK=A_ONLY ? 64 : 32;
    bit clk;
    always #6 clk=!clk;
    logic rst_n=0,cmd_valid=0,iv=0;
    logic [15:0] m,n,k;
    logic [31:0] idata;
    logic [3:0] ikeep;
    logic ilast;
    wire cmd_ready,ir,ov,olast,done,busy,error,ram_re,ram_we,native_tag_valid;
    wire [31:0] od;
    wire [3:0] okeep,error_code;
    wire [7:0] native_panel,native_chunk;
    int sink_mode=1, sink_clock=0;
    always @(negedge clk) sink_clock<=sink_clock+1;
    wire ordy = rst_n && (sink_mode==1 || (sink_mode==2 && sink_clock%29<11));
    r4_core #(.A_ONLY(A_ONLY),.RETAIN_A(RETAIN_A)) dut(.*);

    int dm,dn,dk,pattern,cycle=0,cmd_count=0,done_count=0;
    int job_count=0,output_count=0,negative_count=0,group_count=0,max_reads=0,max_latency=0;
    int input_replace=0,output_replace=0,output_stall=0,pipe_stall=0,reset_cases=0;
    int fault_count=0,expected_ready_edge=-1,t2_commands=0,job_begin;
    bit checking, sweep;
    bit track_columns, column_sampled, previous_column_accept, previous_column_reject;
    logic [15:0] previous_n, previous_nd;
    logic [5:0] previous_n0;
    int column_accepts, column_rejects, advance_eight, switches_one_to_32, final_offset_visits;
    always @(posedge clk) if (COMPACT && track_columns) begin
        if (column_sampled) begin
            if (previous_column_accept) begin
                if (dut.nd!==previous_n || dut.n0!==0) $fatal(1,"column command capture");
                column_accepts++;
                if (previous_nd==1 && dut.nd==32) switches_one_to_32++;
            end else begin
                if (dut.nd!==previous_nd) $fatal(1,"column change without a legal command");
                if (previous_column_reject) begin
                    if (dut.n0!==previous_n0) $fatal(1,"invalid command changed panel");
                    column_rejects++;
                end
                if (dut.n0!=previous_n0 && dut.n0!=0) begin
                    if (dut.n0!=previous_n0+8 || dut.n0>=dut.nd) $fatal(1,"column advance");
                    advance_eight++;
                    if (dut.n0==24) final_offset_visits++;
                end
            end
        end
        column_sampled=1;
        previous_column_accept=cmd_valid && cmd_ready && !dut.fatal_now &&
                               m>=1 && m<=32 && n>=1 && n<=32 && k>=1 && k<=128;
        previous_column_reject=cmd_valid && cmd_ready && !previous_column_accept;
        previous_n=n; previous_nd=dut.nd; previous_n0=dut.n0;
    end
    function automatic int imin(input int a,b);
        return a<b ? a : b;
    endfunction
    function automatic bit retain_strip(input int rows);
        return A_ONLY && RETAIN_A && (COMPACT ? rows*dk <= 512 : dk <= TK);
    endfunction
    function automatic int a_offset(input int rows, chunk);
        return COMPACT && retain_strip(rows) && chunk!=0 ? (rows*TK)/4 : 0;
    endfunction
    // Global matrix coordinates are independent of the SRAM layout and Dot4.
    function automatic int aval(input int row,t);
        if(pattern==1 || pattern==2) return -128;
        return ((row*67+t*29+(row+t)/3+19)&255)-128;
    endfunction
    function automatic int bval(input int t,col);
        if(pattern==1) return -128;
        if(pattern==2) return 127;
        return ((t*43+col*17+(t+col)/5+73)&255)-128;
    endfunction
    function automatic int golden(input int row,col);
        int sum=0;
        for(int t=0;t<dk;t++) sum+=aval(row,t)*bval(t,col);
        return sum;
    endfunction

    task automatic reset_core;
        rst_n=0; cmd_valid=0; iv=0; sink_mode=1; checking=0;
        #1;
        if({cmd_ready,ir,ov,busy,done,error,ram_re,ram_we}!==0 ||
           dut.pending!==0 || dut.response_valid!==0 || dut.slab_valid!==0 ||
           dut.chunk_reserved!==0 || dut.c_owned!==0 || dut.icount!==0 || dut.ocount!==0)
            $fatal(1,"reset did not fence native state");
        repeat(2) @(negedge clk);
        rst_n=1; #1;
        if(!cmd_ready || error_code!==0 || native_tag_valid) $fatal(1,"reset release");
    endtask

    task automatic reject_dimensions;
        int before_count;
        for(int i=0;i<9;i++) begin
            m=1; n=1; k=1;
            case(i)
                0: m=0; 1: n=0; 2: k=0;
                3: m=33; 4: n=33; 5: k=129;
                6: m=16'h8001; 7: n=16'h8001; 8: k=16'h8001;
            endcase
            before_count=cmd_count; cmd_valid=1;
            @(negedge clk);
            if(cmd_count!=before_count+1 || !cmd_ready || !error || error_code!==1 ||
               {busy,done,ov,ir,ram_re,ram_we,native_tag_valid}!==0)
                $fatal(1,"invalid command %d did not handshake in recoverable IDLE",i);
            if(i==2) begin
                cmd_valid=0;
                repeat(4) begin
                    @(negedge clk);
                    if(!cmd_ready || !error || error_code!==1 || busy || ir || ov || done)
                        $fatal(1,"dimension diagnostic lost while idle");
                end
            end
        end
        // Leave valid asserted. The caller supplies a legal command next edge.
    endtask
    task automatic start_cmd;
        int before_count=cmd_count;
        m=dm; n=dn; k=dk; cmd_valid=1; job_begin=cycle;
        #1;
        if(!cmd_ready) $fatal(1,"command unavailable");
        @(negedge clk); cmd_valid=0;
        if(cmd_count!=before_count+1 || !busy || done || error || error_code!==0 || cmd_ready)
            $fatal(1,"valid command acceptance/recovery");
    endtask

    bit source_to_ram;
    logic [6:0] source_addr;
    task automatic send_word(input logic [31:0] data,input logic [3:0] keep,
                             input bit last,to_ram,input int addr);
        idata=data; ikeep=keep; ilast=last; iv=1;
        source_to_ram=to_ram; source_addr=7'(addr);
        do @(posedge clk); while(!ir);
        @(negedge clk); iv=0;
    endtask
    task automatic send_frame(input bit is_b,input int row,col,kstart,rows,cols,
                              input bit job_last, corrupt);
        logic [31:0] data;
        logic [3:0] keep;
        int scalar,idx;
        for(int base=0;base<rows*cols;base+=4) begin
            keep=0; data=32'habadbabe; // poison for every masked-off byte
            for(int b=0;b<4;b++) begin
                idx=base+b;
                if(idx<rows*cols) begin
                    scalar=is_b ? bval(kstart+idx/cols,col+idx%cols) :
                                  aval(row+idx/cols,kstart+idx%cols);
                    keep[b]=1; data[8*b+:8]=scalar[7:0];
                end
            end
            if(corrupt && job_last && base+4>=rows*cols) keep='0;
            send_word(data,keep,job_last && base+4>=rows*cols,
                      !is_b || !A_ONLY,(is_b ? 64 : a_offset(rows,kstart/TK))+base/4);
        end
    endtask
    task automatic feed_job(input bit corrupt);
        int rm,rn,rk,step;
        bit final_chunk;
        for(int row=0;row<dm;row+=8) for(int col=0;col<dn;col+=8) begin
            rm=imin(8,dm-row); rn=imin(8,dn-col);
            for(int t=0;t<dk;t+=TK) begin
                rk=imin(TK,dk-t);
                if(!(retain_strip(rm) && col!=0))
                    send_frame(0,row,col,t,rm,rk,0,0);
                final_chunk=(row+rm==dm && col+rn==dn && t+rk==dk);
                step=A_ONLY ? 4 : rk;
                for(int s=0;s<rk;s+=step)
                    send_frame(1,row,col,t+s,imin(step,rk-s),rn,final_chunk && s+step>=rk,corrupt);
            end
        end
    endtask

    // Counters below advance only at observed events. The scoreboard derives
    // descriptors from the job, reads from logical byte coordinates, and C
    // from a scalar dot product in global matrix coordinates.
    int sp,sc,sk,srow,scol,srm,srn,srk,slen,nctx,issues,commits,descriptor_edge,nreads;
    int op,orow,ocol,oindex,final_edge,job_done,pack_panels,clears;
    bit group_open,group_stalled,prev_read,prev_pack_end;
    int prev_word;
    logic [127:0] words;
    logic [15:0] sb_pending;
    int issued_at[16];
    logic [44:0] beats[$];
    bit was_output_stalled,was_input_stalled;
    logic [36:0] held_output,held_input;

    task automatic init_scoreboard;
        checking=1; sp=0; sc=0; sk=0; op=0; orow=0; ocol=0; oindex=0; final_edge=-1;
        group_open=0; group_stalled=0; prev_read=0; prev_pack_end=0; sb_pending=0;
        job_done=0; pack_panels=0; clears=0; beats.delete();
    endtask

    always @(posedge clk) begin : observe
        int row,col,gold,id,ref_sum,wanted,pcols,issue_col_count,latency;
        logic [44:0] head;
        cycle++;
        if(cycle>3500000) $fatal(1,"native test timeout");
        if(!rst_n) begin
            was_output_stalled=0; was_input_stalled=0; expected_ready_edge=-1;
        end else begin
            if(was_output_stalled && !(error && error_code>=2) &&
               (!ov || {olast,okeep,od}!==held_output)) $fatal(1,"stalled output changed");
            if(was_input_stalled && !(error && error_code>=2) &&
               (!iv || {ilast,ikeep,idata}!==held_input)) $fatal(1,"source changed a held beat");
            was_output_stalled=ov && !ordy;
            was_input_stalled=iv && !ir;
            held_output={olast,okeep,od}; held_input={ilast,ikeep,idata};
            if(cycle==expected_ready_edge && (!cmd_ready || done || busy))
                $fatal(1,"t+2 not ready");
            if(cmd_valid && cmd_ready) begin
                cmd_count++;
                if(cycle==expected_ready_edge) t2_commands++;
            end
            if(done) done_count++;
        end
        if(checking && rst_n) begin
            if(error && !cmd_ready) $fatal(1,"unexpected native fault %0d state=%0d p/c/k=%0d/%0d/%0d",
                                           error_code,dut.state,sp,sc,sk);
            if(cycle-job_begin>180000) $fatal(1,"job timeout m/n/k=%0d/%0d/%0d state=%0d",dm,dn,dk,dut.state);
            pcols=(dn+7)/8;
            if(ram_re && ram_we || dut.icount!==2'(beats.size()) || dut.pending!==sb_pending)
                $fatal(1,"port collision or credit ledger mismatch");
            if(dut.load_head) begin
                if(beats.size()==0) $fatal(1,"input empty bypass");
                head=beats.pop_front();
                if(head[36:0]!==dut.fd || head[44]!==ram_we || (ram_we && head[43:37]!==dut.operand_addr))
                    $fatal(1,"loader data/keep/word mismatch");
            end else if(ram_we) $fatal(1,"write without an admitted beat");
            if(iv && ir) beats.push_back({source_to_ram,source_addr,ilast,ikeep,idata});
            if(dut.icount==2 && dut.load_head && iv && ir) input_replace++;
            if(dut.ocount==8 && dut.state==dut.PACK && ov && ordy && dut.pack_ready) output_replace++;
            if(ov && !ordy) output_stall++;
            if(prev_pack_end && dut.c_owned) $fatal(1,"C still owned after final push");
            prev_pack_end=dut.state==dut.PACK && dut.pack_ready && dut.pack_last;
            if(prev_pack_end) pack_panels++;
            if(dut.state==dut.CLEAR_C) clears++;

            if(dut.state==dut.PLAN) begin
                if(group_open || dut.slab_valid || sb_pending || prev_read || beats.size())
                    $fatal(1,"slab reserved before previous retirement");
                group_open=1; group_stalled=0; descriptor_edge=cycle; issues=0; commits=0; nreads=0;
                srow=(sp/pcols)*8; scol=(sp%pcols)*8;
                srm=imin(8,dm-srow); srn=imin(8,dn-scol); srk=imin(TK,dk-sc*TK);
                slen=imin(4,srk-sk); nctx=((srm+1)/2)*((srn+1)/2);
                if(dut.chunk_desc.owner.panel!==4'(sp) || dut.chunk_desc.owner.chunk!==2'(sc) ||
                   dut.chunk_desc.rm!=srm || dut.chunk_desc.rn!=srn || dut.chunk_desc.rk!=srk ||
                   dut.kb!=sk || !dut.a_written || !dut.b_written) $fatal(1,"gather descriptor");
                words='0;
                for(int t=sk;t<sk+slen;t++) begin
                    for(int i=0;i<srm;i++) words[(i*srk+t)/4]=1;
                    if(!A_ONLY) for(int j=0;j<srn;j++) words[64+(t*srn+j)/4]=1;
                end
            end
            if(dut.response_valid!==prev_read || (prev_read && (dut.response_index!=prev_word ||
               dut.response_tag.owner.panel!=sp || dut.response_tag.owner.chunk!=sc || dut.response_tag.kbase!=sk)))
                $fatal(1,"SRAM return latency/tag");
            prev_read=ram_re;
            if(ram_re) begin
                wanted=-1;
                for(int w=127;w>=0;w--) if(words[w]) wanted=w;
                if(!group_open || wanted<0 || dut.operand_addr!=wanted+a_offset(srm,sc) ||
                   cycle!=descriptor_edge+nreads+1)
                    $fatal(1,"SRAM read missing/duplicate/order/latency");
                words[wanted]=0; nreads++; prev_word=wanted;
            end
            if(dut.p1_live && !dut.commit_ready) begin group_stalled=1; pipe_stall++; end
            issue_col_count=(srn+1)/2;
            if(dut.issue_fire) begin
                id=(issues/issue_col_count)*4+issues%issue_col_count;
                if(!group_open || |words || id!=dut.issue_ctx || sb_pending[id] ||
                   dut.slab_tag.owner.panel!=sp || dut.slab_tag.owner.chunk!=sc || dut.slab_tag.kbase!=sk)
                    $fatal(1,"wrong issue or duplicate context");
                issued_at[id]=cycle; sb_pending[id]=1; issues++;
            end
            if(dut.p0_live) begin
                id=dut.p0_tag.ctx;
                for(int lane=0;lane<2;lane++) for(int t=0;t<4;t++) begin
                    row=2*(id/4)+lane; col=2*(id%4)+lane;
                    gold=row<srm && t<slen ? aval(srow+row,sc*TK+sk+t) : 0;
                    if(dut.pipe_a[8*(4*lane+t)+:8]!==gold[7:0]) $fatal(1,"A bundle/tail");
                    gold=col<srn && t<slen ? bval(sc*TK+sk+t,scol+col) : 0;
                    if(dut.pipe_b[8*(2*t+lane)+:8]!==gold[7:0]) $fatal(1,"B bundle/tail");
                end
            end
            if(dut.commit_fire) begin
                id=(commits/issue_col_count)*4+commits%issue_col_count;
                if(!sb_pending[id] || dut.p1_tag.ctx!=id || dut.p1_tag.slab.owner.panel!=sp ||
                   dut.p1_tag.slab.owner.chunk!=sc || dut.p1_tag.slab.kbase!=sk ||
                   (!group_stalled && cycle-issued_at[id]!=2)) $fatal(1,"commit order/tag/latency");
                for(int u=0;u<4;u++) begin
                    row=2*(id/4)+u/2; col=2*(id%4)+u%2; ref_sum=0;
                    if(row<srm && col<srn) for(int t=0;t<slen;t++)
                        ref_sum+=aval(srow+row,sc*TK+sk+t)*bval(sc*TK+sk+t,scol+col);
                    if(int'($signed(dut.sums[u]))!==ref_sum) $fatal(1,"signed Dot4 sum");
                end
                sb_pending[id]=0; commits++;
                if(commits==nctx) begin
                    latency=cycle-descriptor_edge;
                    if(sb_pending || issues!=nctx || !dut.slab_valid ||
                       (!group_stalled && (latency!=nreads+nctx+3 || latency>48))) $fatal(1,"K4 retire deadline");
                    if(!group_stalled && latency>max_latency) max_latency=latency;
                    if(nreads>max_reads) max_reads=nreads;
                    group_open=0; group_count++; sk+=4;
                    if(sk>=srk) begin
                        sk=0; sc++;
                        if(sc*TK>=dk) begin sc=0; sp++; end
                    end
                end
            end
            if(ov && ordy) begin
                row=(op/pcols)*8+orow; col=(op%pcols)*8+ocol;
                gold=golden(row,col);
                if(oindex>=dm*dn || $signed(od)!==gold || okeep!==4'hf || olast!==(oindex==dm*dn-1))
                    $fatal(1,"C[%0d,%0d]=%0d expected=%0d keep=%h last=%b",row,col,$signed(od),gold,okeep,olast);
                oindex++; output_count++;
                if(gold<0) negative_count++;
                if(!sweep && dm==1 && dn==1 && job_count<9)
                    $display("NATIVE_SIGNED K=%0d C=%0d bits=%08x",dk,$signed(od),od);
                if(olast) begin final_edge=cycle; expected_ready_edge=cycle+2; end
                ocol++;
                if(ocol==imin(8,dn-(op%pcols)*8)) begin
                    ocol=0; orow++;
                    if(orow==imin(8,dm-(op/pcols)*8)) begin orow=0; op++; end
                end
            end
            if(done !== (final_edge>=0 && cycle==final_edge+1)) $fatal(1,"done at wrong edge");
            if(done) begin
                if(busy || cmd_ready || ov || ir) $fatal(1,"t+1 native status");
                job_done++;
            end
        end
    end

    task automatic exercise_stalls;
        logic [63:0] held_a,held_b;
        logic [71:0] held_sums;
        logic [$bits(dut.p0_tag)-1:0] tag0,tag1;
        logic [3:0] next_issue;
        while(dut.state!=dut.LOAD_A) @(negedge clk);
        force dut.loader_ready=1'b0;
        while(dut.icount!=2) @(negedge clk);
        repeat(3) begin @(negedge clk); if(ir || dut.icount!=2) $fatal(1,"full input credit"); end
        release dut.loader_ready;
        while(!(dut.state==dut.ISSUE && dut.p0_live && dut.p1_live)) @(negedge clk);
        force dut.commit_ready=1'b0;
        held_a=dut.pipe_a; held_b=dut.pipe_b; tag0=dut.p0_tag; tag1=dut.p1_tag;
        held_sums={dut.sums[3],dut.sums[2],dut.sums[1],dut.sums[0]}; next_issue=dut.issue_ctx;
        repeat(5) begin
            @(negedge clk);
            if(!dut.p0_live || !dut.p1_live || dut.p0_ready || dut.p1_ready ||
               {dut.pipe_a,dut.pipe_b,dut.p0_tag,dut.p1_tag}!=={held_a,held_b,tag0,tag1} ||
               {dut.sums[3],dut.sums[2],dut.sums[1],dut.sums[0]}!==held_sums ||
               dut.issue_ctx!=next_issue) $fatal(1,"stalled pipeline dropped or replaced payload/tag");
        end
        release dut.commit_ready;
    endtask
    task automatic good_job(input bit stall);
        int panels=((dm+7)/8)*((dn+7)/8);
        init_scoreboard(); start_cmd();
        fork
            begin feed_job(0); end
            begin if(stall) exercise_stalls(); end
        join
        while(!done) @(negedge clk);
        @(negedge clk);
        if(!cmd_ready || done || busy || error || job_done!=1 || dut.pending || group_open ||
           beats.size() || oindex!=dm*dn || clears!=panels || pack_panels!=panels || sp!=panels)
            $fatal(1,"incomplete native job");
        checking=0; job_count++;
    endtask

    task automatic check_fatal(input int which,code,input bit tag,input int ep,ec);
        #1;
        if(!dut.fatal_now || ram_we || ram_re || dut.issue_fire || dut.commit_fire)
            $fatal(1,"fault %0d did not gate side effects",which);
        @(negedge clk);
        if(!error || error_code!=code || {cmd_ready,ir,ov,busy,done}!==0 ||
           native_tag_valid!==tag || native_panel!==8'(ep) || native_chunk!==8'(ec) ||
           dut.icount || dut.ocount || dut.slab_valid || dut.pending || dut.p0_live ||
           dut.p1_live || (which!=11 && dut.response_valid) || dut.c_owned || dut.chunk_reserved)
            $fatal(1,"fault %0d latch code=%0d tag=%b %0d/%0d",which,error_code,native_tag_valid,native_panel,native_chunk);
        // Try to start another job, then present a later unowned response.
        cmd_valid=1; m=1; n=1; k=1; iv=1; sink_mode=1; ikeep=0; ilast=1;
        force dut.response_valid=1'b1;
        repeat(3) begin
            @(negedge clk);
            if(!error || error_code!=code || {cmd_ready,ir,ov,busy,done,ram_re,ram_we}!==0 ||
               native_tag_valid!==tag || native_panel!=ep || native_chunk!=ec)
                $fatal(1,"sticky fatal case=%0d code=%0d tag=%b %h/%h ready=%b/%b ov=%b SRAM re/we=%b/%b",
                       which,error_code,native_tag_valid,native_panel,native_chunk,cmd_ready,ir,ov,ram_re,ram_we);
        end
        release dut.response_valid;
        $display("NATIVE_FAULT_PASS case=%0d code=%0d tag=%0d panel=%02x chunk=%02x",which,code,tag,native_panel,native_chunk);
        fault_count++;
    endtask

    task automatic inject_fault(input int which);
        int code=3, ep=0, ec=0;
        bit tag=1;
        reset_core();
        dm=4; dn=4; dk=4; pattern=0;
        if(which==1 || which==4) begin dm=1; dn=9; dk=TK+1; ep=1; ec=1; end
        if(which==1) sink_mode=0;
        if(which==2 || which==3 || which==7 || which==8 || which==17) begin dm=1; dn=1; dk=1; end
        if(which==7 || which==8) pattern=which==7 ? 1 : 2;
        if(which!=11) start_cmd();
        case(which)
            1: begin // final B keep is wrong with panel 0 still parked in the FIFO
                feed_job(1); #1;
                if(!dut.frame_error || dut.internal_error || !ov || dut.ocount!=8 || ordy)
                    $fatal(1,"stalled old panel/frame detector missed activation");
                code=2;
            end
            2: begin
                send_word(32'h80,1,1,1,0); #1;
                if(!dut.frame_error || dut.internal_error) $fatal(1,"early last detector");
                code=2;
            end
            3: begin // two independent defects on the first fatal edge
                send_word(32'h80,0,0,1,0);
                force dut.accepted=9'd2; #1;
                if(!dut.frame_error || !dut.loader_fault || !dut.internal_error) $fatal(1,"priority activation");
            end
            4,13: begin
                feed_job(0);
                while(!dut.response_valid) @(negedge clk);
                if(which==4) force dut.response_tag.kbase='1;
                else force dut.response_index=7'd127;
                #1; if(!dut.response_fault) $fatal(1,"return tag/fanout detector");
            end
            5,7,8,14: begin
                feed_job(0);
                while(!dut.p1_live) @(negedge clk);
                case(which)
                    5: begin // swap two live tags; both pending credits still agree
                        force dut.p1_tag.ctx=4'd1;
                        force dut.p0_tag.ctx=4'd0;
                    end
                    7: force dut.add_lane[0].old_c=32'sh7fffffff;
                    8: force dut.add_lane[0].old_c=32'sh80000000;
                    14: force dut.pending=16'd0;
                endcase
                #1;
                if(!dut.pipeline_fault || !dut.commit_intent ||
                   (which==5 && (dut.pending!=(dut.p0_bit|dut.p1_bit) || dut.p1_tag.ctx==dut.retire_ctx)) ||
                   ((which==7 || which==8) && !dut.overflow_lane[0]))
                    $fatal(1,"commit tag, credit or signed overflow detector");
            end
            6: begin
                feed_job(0);
                while(!(dut.state==dut.ISSUE && dut.p0_live)) @(negedge clk);
                force dut.issue_ctx=4'd0; #1;
                if(!dut.pipeline_fault || !dut.issue_intent || !dut.pending[dut.issue_ctx])
                    $fatal(1,"duplicate issue detector");
            end
            9,12,15: begin
                send_word(32'h76543210,4'hf,0,1,0);
                case(which)
                    9: force dut.remain=128'b1; // stale read credit collides with a real loader write
                    12: force dut.written=9'd128;
                    15: force dut.chunk_desc.owner.panel=4'd7;
                endcase
                #1;
                if(!dut.write_request || (which==9 && !dut.port_fault) ||
                   (which==12 && (!dut.loader_fault || dut.write_word<128)) ||
                   (which==15 && !dut.ownership_fault)) $fatal(1,"port/address/owner detector");
                if(which!=12) begin tag=0; ep=255; ec=255; end
            end
            10: begin
                feed_job(0);
                while(dut.state!=dut.PACK) @(negedge clk);
                force dut.oi=4'd8; #1;
                if(!dut.pack_fault || !dut.c_owned) $fatal(1,"pack index detector");
                ec=255;
            end
            11: begin
                force dut.response_valid=1'b1; #1;
                if(!dut.orphan) $fatal(1,"orphan read detector");
                tag=0; ep=255; ec=255;
                // The forced source stays asserted through the sampling edge.
            end
            16: begin
                feed_job(0);
                while(!(dut.response_valid && dut.remain==0)) @(negedge clk);
                force dut.have_a=32'd0; #1;
                if(!dut.missing_lanes || dut.response_fault) $fatal(1,"incomplete slab detector");
            end
            17: begin
                send_word(32'h80,1,0,1,0);
                send_word(32'h7f,1,0,!A_ONLY,64); #1;
                if(!dut.frame_error || dut.internal_error) $fatal(1,"missing final last detector");
                code=2;
            end
            default: $fatal(1,"unknown injection");
        endcase
        check_fatal(which,code,tag,ep,ec);
        case(which)
            3: release dut.accepted;
            4: release dut.response_tag.kbase;
            5: begin release dut.p0_tag.ctx; release dut.p1_tag.ctx; end
            6: release dut.issue_ctx;
            7,8: release dut.add_lane[0].old_c;
            9: release dut.remain;
            10: release dut.oi;
            12: release dut.written;
            13: release dut.response_index;
            14: release dut.pending;
            15: release dut.chunk_desc.owner.panel;
            16: release dut.have_a;
            default: ;
        endcase
    endtask

    int selected=-1;
    initial begin
        void'($value$plusargs("CASE=%d",selected));
        sweep=$test$plusargs("SWEEP");
        if(selected < -1 || selected>17 || (sweep && A_ONLY)) $fatal(1,"invalid native test configuration");
        reset_core();
        if(sweep) begin
            for(int shape=0;shape<2048;shape++) begin
                dm=1+shape/256; dn=1+(shape/32)%8; dk=1+shape%32;
                pattern=0; sink_mode=1; good_job(0);
            end
            if(group_count!=9216 || max_reads!=22 || max_latency!=41) $fatal(1,"baseline sweep bounds");
        end else begin
            if(selected<=0) begin
                track_columns=COMPACT;
                reject_dimensions();
                for(int job=0;job<(COMPACT ? 16 : 12);job++) begin
                    pattern=0; sink_mode=2;
                    case(job)
                        0: begin dm=1; dn=1; dk=1; pattern=2; end
                        1: begin dm=2; dn=3; dk=5; end
                        2: begin dm=8; dn=8; dk=7; end
                        3: begin dm=8; dn=9; dk=32; end
                        4: begin dm=16; dn=16; dk=64; end
                        5: begin dm=9; dn=17; dk=65; end
                        6: begin dm=1; dn=1; dk=128; pattern=2; end
                        7: begin dm=1; dn=1; dk=128; pattern=1; end
                        8: begin dm=32; dn=32; dk=128; end
                        9: begin dm=9; dn=17; dk=63; end
                        10: begin dm=32; dn=1; dk=128; end
                        11: begin dm=1; dn=32; dk=128; end
                        12: begin dm=7; dn=32; dk=73; end
                        13: begin dm=7; dn=32; dk=74; end
                        14: begin dm=6; dn=32; dk=80; end
                        15: begin dm=29; dn=16; dk=85; end
                    endcase
                    good_job(job==3);
                end
                track_columns=0;
                if(COMPACT) begin
                    if(column_accepts!=16 || column_rejects!=9 || advance_eight==0 ||
                       switches_one_to_32==0 || final_offset_visits==0) $fatal(1,"missing column transitions");
                    $display("COMPACT_COLUMN_HISTORY accepted=%0d rejected=%0d advance8=%0d one_to_32=%0d enter24=%0d",
                             column_accepts,column_rejects,advance_eight,switches_one_to_32,final_offset_visits);
                end
                if(input_replace==0 || output_replace==0 || output_stall==0 || pipe_stall!=5 ||
                   t2_commands<8 || negative_count==0 || (!A_ONLY && max_reads!=22))
                    $fatal(1,"missing stall/timing/arithmetic/bound activation");
            end
            for(int test=1;test<=17;test++) if(selected==-1 || selected==test) begin
                inject_fault(test);
                reset_core(); dm=2; dn=3; dk=5; pattern=2; good_job(0);
            end
            // Reset without a preceding native fatal, in three distinct epochs.
            if(selected<=0) for(int phase=0;phase<3;phase++) begin
                reset_core(); dm=4; dn=4; dk=4; pattern=0; sink_mode=0;
                start_cmd(); feed_job(0);
                case(phase)
                    0: while(!dut.response_valid) @(negedge clk);
                    1: while(!(dut.p0_live && dut.p1_live)) @(negedge clk);
                    2: while(dut.ocount!=8) @(negedge clk);
                endcase
                reset_core(); dm=1; dn=1; dk=1; pattern=2; good_job(0); reset_cases++;
            end
        end
        if(done_count!=job_count) $fatal(1,"duplicate or missing done");
        $display("NATIVE_R45_PASS TK=%0d retain=%0d sweep=%0d jobs=%0d C=%0d negative=%0d K4=%0d max_R=%0d max_cycles=%0d input_replace=%0d output_replace=%0d output_stall=%0d pipe_stall=%0d faults=%0d reset_epochs=%0d",
                 TK,RETAIN_A,sweep,job_count,output_count,negative_count,group_count,max_reads,max_latency,
                 input_replace,output_replace,output_stall,pipe_stall,fault_count,reset_cases);
        $finish;
    end
endmodule
