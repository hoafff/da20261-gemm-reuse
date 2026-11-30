`timescale 1ns/1ps
module tb_fabric;
    bit clk; always #5 clk=!clk;
    wire e1_checked, e2_checked;
    fabric_credit_test #(.E1(1)) research_credit(.clk, .done(e1_checked));
    fabric_credit_test #(.E1(0)) baseline_credit(.clk, .done(e2_checked));
    bit rst_n, lock, fetch_req_valid, c_valid, c_write, d_valid, d_write, c_rsp_ready, d_rsp_ready;
    logic [31:0] fetch_req_addr, c_addr, c_wdata, d_addr, d_wdata;
    logic [3:0] c_strb, d_strb;
    wire fetch_req_ready, fetch_rsp_valid, fetch_rsp_error;
    wire [31:0] fetch_rsp_data, c_rdata, d_rdata;
    wire c_ready, c_rvalid, c_error, d_ready, d_rvalid, d_error, d_rsp_ambiguous;
    localparam int W='h100, A='h1000, B='h2000, C='h3000;
    r4_fabric f(.base_a(32'(A)), .end_a(32'(A+8)), .base_b(32'(B)), .end_b(32'(B+8)),
                .base_c(32'(C)), .end_c(32'(C+8)), .*);

    logic [31:0] model[0:4095];
    bit cp, dp, fp, cerr, derr, ferr, turn;
    logic [31:0] cr, dr, fr;
    int edges, cpu_grants, dma_grants, collisions, lookups, ambiguous_injected;
    function automatic bit object_word(input int unsigned addr, base);
        return addr == base || addr == base+4;
    endfunction
    function automatic bit aligned_ram(input int unsigned addr);
        return addr <= 'h3ffc && addr % 4 == 0;
    endfunction
    function automatic bit cpu_allowed(input int unsigned addr);
        return aligned_ram(addr) && !(lock && (object_word(addr,A) || object_word(addr,B) || object_word(addr,C)));
    endfunction
    function automatic bit dma_allowed(input int unsigned addr);
        return lock && aligned_ram(addr) && (d_write ? object_word(addr,C) && d_strb==15 :
                                            (object_word(addr,A) || object_word(addr,B)) && d_strb==0);
    endfunction
    task automatic put(input int unsigned addr, data);
        model[addr/4]=data;
        f.u_sysram.mem[addr/4]=data;
    endtask
    task automatic responses;
        if ({c_rvalid,c_error,c_rdata,d_rvalid,d_error,d_rdata} !== {cp,cerr,cr,dp,derr,dr})
            $fatal(1,"P0 edge %0d exp C=%b/%b/%h D=%b/%b/%h got C=%b/%b/%h D=%b/%b/%h",
                   edges,cp,cerr,cr,dp,derr,dr,c_rvalid,c_error,c_rdata,d_rvalid,d_error,d_rdata);
        if ({fetch_rsp_valid,fetch_rsp_error,fetch_rsp_data} !== {fp,ferr,fr})
            $fatal(1,"P1 edge %0d expected %b/%b/%h got %b/%b/%h",
                   edges,fp,ferr,fr,fetch_rsp_valid,fetch_rsp_error,fetch_rsp_data);
        if (f.turn_dma !== turn || d_rsp_ambiguous !== 0) $fatal(1,"turn or dual response at %0d",edges);
    endtask
    // Check BEFORE the sampling edge, then update three independent response
    // records. The caller specifies the expected handshakes for each stimulus.
    task automatic step(input bit accept_c, accept_d, accept_f);
        bit physical_c, physical_d;
        #1; edges++;
        responses();
        if ({c_valid && c_ready,d_valid && d_ready,fetch_req_valid && fetch_req_ready} !==
            {accept_c,accept_d,accept_f})
            $fatal(1,"edge %0d grants expected %b%b%b got %b%b%b",edges,accept_c,accept_d,accept_f,
                   c_valid&&c_ready,d_valid&&d_ready,fetch_req_valid&&fetch_req_ready);
        if (cp && c_rsp_ready) begin cp=0; cerr=0; cr=0; end
        if (dp && d_rsp_ready) begin dp=0; derr=0; dr=0; end
        fp=accept_f; ferr=fp && !cpu_allowed(fetch_req_addr);
        fr=fp && !ferr ? model[fetch_req_addr/4] : 0;
        if (accept_f) lookups++;
        physical_c=0; physical_d=0;
        if (accept_c) begin
            cp=1; cerr=!cpu_allowed(c_addr) || (c_write ? c_strb==0 : c_strb!=0);
            cr=cerr || c_write ? 0 : model[c_addr/4]; physical_c=!cerr;
        end
        if (accept_d) begin
            dp=1; derr=!dma_allowed(d_addr);
            dr=derr || d_write ? 0 : model[d_addr/4]; physical_d=!derr;
        end
        if (physical_c && physical_d) $fatal(1,"two physical accesses at %0d",edges);
        if ({f.cpu_access,f.dma_access,f.ce0,f.ce1} !==
            {physical_c,physical_d,physical_c || physical_d,fp && !ferr})
            $fatal(1,"array enable/owner at %0d",edges);
        if (physical_c) begin
            cpu_grants++; turn=1;
            if (c_write) begin
                if (fetch_req_valid && fetch_req_addr==c_addr) begin
                    if (accept_f || f.ce1) $fatal(1,"physical write/read collision");
                    collisions++;
                end
                for (int lane=0;lane<4;lane++)
                    if (c_strb[lane]) model[c_addr/4][8*lane+:8]=c_wdata[8*lane+:8];
            end
        end
        if (physical_d) begin
            dma_grants++; turn=0;
            if (d_write) model[d_addr/4]=d_wdata;
        end
        @(posedge clk); #1;
        responses();
        if (c_valid && c_write && f.u_sysram.mem[c_addr[13:2]] !== model[c_addr[13:2]]) $fatal(1,"CPU write/mask/alias");
        if (d_valid && d_write && f.u_sysram.mem[d_addr[13:2]] !== model[d_addr[13:2]]) $fatal(1,"DMA write/alias");
    endtask
    task automatic reset_epoch;
        rst_n=0; #1;
        cp=0; dp=0; fp=0; cerr=0; derr=0; ferr=0; cr=0; dr=0; fr=0; turn=0;
        responses();
        if (c_ready || d_ready || fetch_req_ready || f.ce0 || f.ce1) $fatal(1,"active port in reset");
        @(posedge clk); #1;
        rst_n=1; lock=1; c_rsp_ready=1; d_rsp_ready=1;
        c_valid=0; d_valid=0; fetch_req_valid=0;
    endtask

    initial begin
        for (int i=0;i<4096;i++) put(4*i,32'h65430000+i);
        @(posedge clk); #1;
        reset_epoch();
        c_addr=W; c_wdata=32'ha1b2c3d4; c_write=1; fetch_req_addr=W;
        for (int mask=0;mask<16;mask++) begin
            put(W,32'h11223344); c_valid=1; c_strb=mask[3:0]; fetch_req_valid=1;
            step(1,0,mask==0);
            c_valid=0; fetch_req_valid=(mask!=0); step(0,0,mask!=0);
            if (mask==5 && fr!==32'h11b233d4) $fatal(1,"independent mixed byte example");
            fetch_req_valid=0; step(0,0,0);
        end
        // A stalled DMA physical return leaves the CPU store pending. P1
        // reads OLD data until the exact edge on which that store is accepted.
        for (int k=0;k<3;k++) begin
            int n;
            n=k==0 ? 1 : k==1 ? 2 : 7;
            put(W,32'h87654321); d_valid=1; d_write=0; d_strb=0; d_addr=A;
            d_rsp_ready=0; step(0,1,0);
            d_valid=0; c_valid=1; c_strb=15; fetch_req_valid=1;
            repeat(n) step(0,0,1);
            d_rsp_ready=1; step(1,0,0); step(0,0,1);
            c_valid=0; fetch_req_valid=0; step(0,0,0);

            // Hold a CPU read and a DMA guard error together, then let the
            // successful return change owner while the other guard stays full.
            c_write=0; c_strb=0; c_rsp_ready=0; c_valid=1; fetch_req_valid=1;
            d_rsp_ready=0; d_valid=1; d_addr=C;
            step(1,1,1);
            repeat(n) step(0,0,1);
            c_valid=0; c_rsp_ready=1; fetch_req_valid=0; step(0,0,0);
            c_valid=1; c_write=1; c_strb=15; fetch_req_valid=1; fetch_req_addr=W+4;
            step(1,0,1); // independent P0 write and P1 read
            c_valid=0; fetch_req_valid=0; d_valid=0; d_rsp_ready=1; step(0,0,0);
            fetch_req_addr=W;

            // Reverse the guard/physical owners, including a held OK DMA write.
            c_rsp_ready=0; d_rsp_ready=0;
            c_valid=1; c_addr=A; d_valid=1; d_write=1; d_strb=15; d_addr=C; d_wdata=32'hcccc0000+k;
            fetch_req_valid=1; fetch_req_addr=C; step(1,1,1);
            repeat(n) step(0,0,1);
            c_valid=0; d_valid=0; c_rsp_ready=1; step(0,0,1);
            d_rsp_ready=1; fetch_req_valid=0; step(0,0,0);
            c_addr=W; fetch_req_addr=W;
        end

        // Two simultaneous guard slots, range aliases, all three locks, wrong
        // DMA direction/mask and the inclusive/exclusive physical boundaries.
        c_valid=1; d_valid=1; fetch_req_valid=1; c_strb=15; d_write=1; d_strb=15;
        for (int i=0;i<9;i++) begin
            case (i)
                0: c_addr=A;
                1: c_addr=B+4;
                2: c_addr=C;
                3: c_addr='h4100;
                4: c_addr='hffffc100;
                5: c_addr=W+1;
                6: c_addr='h3ffc;
                7: c_addr=A+8;
                8: c_addr='h4000;
            endcase
            d_addr=(i==0) ? A : B; fetch_req_addr=c_addr;
            step(1,1,!(i==6 || i==7));
            c_valid=0; d_valid=0; step(0,0,1); // retry a store collision, or a fresh guard lookup
            c_valid=1; d_valid=1;
        end
        c_write=0; c_strb=0; c_addr=W; d_addr=C; d_strb=7; fetch_req_addr=W;
        step(1,1,1); // read/read can use both macro ports at W
        c_valid=0; d_valid=0; fetch_req_valid=0; step(0,0,0);

        reset_epoch();
        c_valid=1; d_valid=1; d_write=0; d_strb=0; d_addr=A;
        repeat (5) begin step(1,0,0); step(0,1,0); end
        c_valid=0; d_valid=0; d_rsp_ready=0; step(0,0,0);
        // Registered P0 still belongs to DMA. Fault injection activates the
        // second real source, as distinct from injecting the final output.
        force f.d_guard=1'b1; #1;
        if (!d_rvalid || !d_rsp_ambiguous) $fatal(1,"failed double-source injection");
        ambiguous_injected++;
        release f.d_guard;
        c_addr=A; c_valid=1; c_write=1; c_strb=15; c_rsp_ready=0;
        // Reset both a returned lookup and held data/guard slots.
        fetch_req_valid=1; fetch_req_addr=A;
        @(posedge clk); #1;
        if (!d_rvalid || !c_error || !fetch_rsp_error) $fatal(1,"missing reset antecedents");
        reset_epoch(); step(0,0,0);
        for (int i=0;i<4096;i++) if (f.u_sysram.mem[i] !== model[i]) $fatal(1,"RAM changed at %h",i*4);
        if (!e1_checked || !e2_checked) $fatal(1,"DMA credit checks incomplete");
        $display("FABRIC_PASS dma_e1/e2=checked edges=%0d real_cpu=%0d real_dma=%0d collisions=%0d lookups=%0d masks=16 holds=1,2,7 ambiguous_injected=%0d",
                 edges,cpu_grants,dma_grants,collisions,lookups,ambiguous_injected);
        $finish;
    end
endmodule

module fabric_credit_test #(parameter bit E1=0)(input logic clk, output bit done);
    localparam int A='h1000, B='h2000, C='h3000;
    bit rst_n, dv, drdy, cv;
    logic [31:0] da;
    wire c_ready, c_rvalid, d_ready, d_rvalid, d_error, ambiguous;
    wire [31:0] d_rdata;
    r4_fabric #(.DMA_E1(E1)) dut(.clk,.rst_n,.lock(1'b1),.base_a(A),.end_a(A+4),
        .base_b(B),.end_b(B+4),.base_c(C),.end_c(C+4),.fetch_req_valid(1'b0),.fetch_req_addr(32'b0),
        .fetch_req_ready(),.fetch_rsp_valid(),.fetch_rsp_data(),.fetch_rsp_error(),
        .c_valid(cv),.c_write(1'b0),.c_addr(32'h180),.c_wdata(32'b0),.c_strb(4'b0),
        .c_ready,.c_rvalid,.c_error(),.c_rdata(),.c_rsp_ready(rst_n),
        .d_valid(dv),.d_write(1'b0),.d_addr(da),.d_wdata(32'b0),.d_strb(4'b0),
        .d_ready,.d_rvalid,.d_error,.d_rdata,.d_rsp_ready(drdy),.d_rsp_ambiguous(ambiguous));
    task automatic tick; @(posedge clk); #1; endtask
    task automatic response(input bit error, input logic [31:0] data);
        if ({d_rvalid,d_error,d_rdata} !== {1'b1,error,data}) $fatal(1,"DMA_E1=%b return",E1);
    endtask
    task automatic replace_ok(input logic [31:0] next_addr);
        da=next_addr; #1;
        if (d_ready !== E1) $fatal(1,"DMA_E1=%b own OK response replacement",E1);
        tick();
        if (!E1) begin
            if (d_rvalid || !d_ready) $fatal(1,"E2 empty edge");
            tick();
        end
    endtask
    initial begin
        dut.u_sysram.mem[A/4]='hdead1234; dut.u_sysram.mem[B/4]='hbeef9876;
        repeat (2) tick(); rst_n=1; dv=1; da=A; drdy=1; tick();
        da=B; drdy=0;
        repeat (7) begin
            #1; response(0,32'hdead1234);
            if (d_ready) $fatal(1,"DMA replaced held OK response");
            tick();
        end
        drdy=1; replace_ok(B); response(0,32'hbeef9876);

        // Last grant was DMA. CPU wins even if DMA has E1 credit. CPU
        // always obeys E2 on the next edge, while DMA can take its turn.
        cv=1; da=A; #1;
        if (!c_ready || d_ready) $fatal(1,"E1 bypassed CPU turn");
        tick();
        if (!c_rvalid || c_ready || !d_ready) $fatal(1,"CPU E2/other-owner rule");
        cv=0; tick(); response(0,32'hdead1234);
        replace_ok(C); response(1,0); // a C read has only a guard slot
        da=B; drdy=0; #1;
        if (d_ready) $fatal(1,"DMA replaced stalled guard error");
        tick(); drdy=1; #1;
        if (d_ready) $fatal(1,"DMA replaced consumed guard error");
        tick();
        if (!d_ready || d_rvalid) $fatal(1,"missing post-error credit");
        tick(); response(0,32'hbeef9876);

        force dut.d_guard=1'b1; #1;
        if (!ambiguous || d_ready) $fatal(1,"DMA replaced ambiguous response");
        release dut.d_guard;
        rst_n=0; #1; done=1;
    end
endmodule
