`timescale 1ns/1ps
// Directed tests at the DMA boundaries. Drive each interface independently so
// the error injection does not depend on a faulty SRAM or a faulty core.
module tb_r45_dma #(parameter bit E1=0, parameter int TK=32, parameter bit FAST=0);
    bit clk;
    logic rst_n=1;
    int checks=0;
    task automatic tick;
        #2; clk=1; #2; clk=0; #1;
    endtask
    task automatic check(input logic ok, input string msg);
        if (ok!==1'b1) $fatal(1,"DMA check %0d: %s",checks+1,msg);
        checks++;
    endtask

    logic halt,want_r,want_w,ready,rv,err,reader_b,ra_overflow,wa_overflow,ambiguous;
    logic [31:0] ra,wa,wd,a,end_a,b,end_b,c,end_c;
    logic [7:0] rp,rc,wp;
    wire take_r,take_w,read_ok,write_ok,fault,fault_write,quiet,req,wr;
    wire [31:0] addr,data,fault_addr;
    wire held,debt,quiet_next,orphan,agu,dvalid,dwrite,daccepted;
    wire [31:0] daddr;
    wire [7:0] dp,dc;
    r4_issuer #(.E1(E1),.TK(TK)) issuer (
        .clk,.rst_n,.halt,.want_r,.want_w,.ra,.wa,.wd,.ready,.rv,.err,
        .a,.end_a,.b,.end_b,.c,.end_c,.m(16'd9),.n(16'd9),.k(16'd65),
        .reader_b,.in_panel(rp),.in_chunk(rc),.write_panel(wp),
        .ra_overflow,.wa_overflow,.rv_ambiguous(ambiguous),.take_r,.take_w,
        .read_ok,.write_ok,.fault,.fault_write,.fault_addr,.quiet,.req,.write(wr),.addr,.data,
        .dma_held(held),.dma_debt(debt),.dma_quiet_next(quiet_next),
        .dma_orphan(orphan),.dma_agu_bad(agu),.dma_diag_valid(dvalid),
        .dma_diag_write(dwrite),.dma_diag_accepted(daccepted),.dma_diag_addr(daddr),
        .dma_diag_panel(dp),.dma_diag_chunk(dc)
    );

    logic rstart,rhalt,rfatal,cancel,rchosen,response,ir;
    logic [15:0] rm,rn,rk;
    logic [31:0] abase,bbase,rdata;
    wire rwant,iv,ilast,finished,is_b,rover;
    wire [31:0] raddr,idata;
    wire [3:0] ikeep;
    wire [6:0] rquota;
    wire [7:0] panel,chunk;
    r4_reader #(.A_ONLY(TK==64)) reader (
        .clk,.rst_n,.start(rstart),.halt(rhalt),.fatal_edge(rfatal),.native_cancel(cancel),
        .m(rm),.n(rn),.k(rk),.a(abase),.b(bbase),.want(rwant),.read_addr(raddr),
        .ra_overflow(rover),.chosen(rchosen),.response,.rdata,.iv,.ir,.idata,.ikeep,.ilast,
        .finished,.is_b,.quota_increment(rquota),.panel,.chunk
    );

    logic wstart,live,monitor,whalt,wfatal,ov,olast,wchosen,wok;
    logic [15:0] wm,wn;
    logic [31:0] cbase,od;
    logic [3:0] ok;
    logic [6:0] quota;
    wire ordy,want,last_ack,panel_ack,bad_meta,outfire,slot,wover;
    wire [31:0] waddr,wdata;
    wire [4:0] committed;
    wire [7:0] stream_panel,write_panel;
    r4_writer writer (
        .clk,.rst_n,.start(wstart),.live,.monitor_live(monitor),.halt(whalt),
        .fatal_edge(wfatal || bad_meta),.m(wm),.n(wn),.c(cbase),.quota_increment(quota),
        .ov,.ordy,.od,.ok,.olast,.want,.chosen(wchosen),.write_ok(wok),.wa(waddr),.wd(wdata),
        .committed,.last_ack,.panel_ack,.bad_meta,.had_output(outfire),.slot_full(slot),
        .stream_panel,.write_panel,.wa_overflow(wover)
    );

    task automatic fresh;
        rst_n=0;
        halt=0; want_r=0; want_w=0; ready=0; rv=0; err=0; ambiguous=0;
        ra_overflow=0; wa_overflow=0;
        a='h1000; end_a='h124c; b='h2000; end_b='h224c; c='h3000; end_c='h3144;
        reader_b=0; rp=2; rc=1; wp=1; ra=a; wa=c; wd=32'hd17ea805;
        rstart=0; rhalt=0; rfatal=0; cancel=0; rchosen=0; response=0; ir=0;
        abase=a; bbase=b; rdata=32'h9988772a; rm=1; rn=1; rk=1;
        wstart=0; live=0; monitor=0; whalt=0; wfatal=0; ov=0; olast=0; wchosen=0; wok=0;
        wm=2; wn=9; cbase=c; od=0; ok=4'hf; quota=0;
        tick();
        check(!req && !debt && !iv && !ordy && quiet_next,"reset cancels all obligations");
        rst_n=1; #1;
    endtask

    task automatic diag(input logic [2:0] flags, input logic [31:0] address,
                        input logic [7:0] p,ch, input string label);
        #1;
        if ({daccepted,dwrite,dvalid,daddr,dp,dc} !== {flags,address,p,ch})
            $fatal(1,"%s: access=%b addr=%h p=%h c=%h, expected %b %h %h %h",
                   label,{daccepted,dwrite,dvalid},daddr,dp,dc,flags,address,p,ch);
        checks++;
    endtask
    task automatic guard_cases;
        fresh();
        want_r=1; ra=b;
        diag(3'b001,b,2,1,"A descriptor into B");
        check(agu && !req && !take_r && quiet_next,"reject cross-object read before offer");
        reader_b=1; ra=a; diag(3'b001,a,2,1,"B descriptor into A");
        ra=b; want_w=1; wa=a; diag(3'b011,a,1,'hff,"C priority even when selected address is bad");
        check(agu && !take_w && !take_r && !req,"do not substitute a lower priority valid read");
        want_r=0; wa=c+2; diag(3'b011,c+2,1,'hff,"misaligned 32-bit write address");
        wa=c+4; end_c=c+7; diag(3'b011,c+4,1,'hff,"last byte of word outside C");
        c='h3ff8; end_c='h4004; wa='h4000; diag(3'b011,'h4000,1,'hff,"RAM ceiling");
        wa='h3ffc; #1; check(req && !agu && addr=='h3ffc,"last complete RAM word");
        wa=32'hffff_fffc; diag(3'b011,32'hffff_fffc,1,'hff,"word-end add uses 33 bits");
        wa='h3ffc; wa_overflow=1; diag(0,0,1,'hff,"unrepresentable address keeps only descriptor");
        check(agu && !req,"do not truncate a wide C candidate into RAM");
        wp=8'h81; wa_overflow=0; diag(0,0,'hff,'hff,"bad C descriptor alone");
        check(agu && !req,"malformed C panel cannot issue with an otherwise legal address");
        want_w=0; want_r=1; rc=8'((65+TK-1)/TK);
        diag(0,0,'hff,'hff,"read chunk exactly one beyond the job");
        check(agu && !take_r && !req,"reject exhausted read chunk");
        rc=1; rp=4; ra=b+2; diag(3'b001,b+2,'hff,'hff,"invalid tag plus known invalid address");
        rv=1;
        for (int e=0;e<2;e++) begin
            err=1'(e); diag(0,0,'hff,'hff,"orphan wins over AGU with either err bit");
            check(orphan && agu && !fault && !read_ok && !write_ok,"orphan is internal and clears no record");
        end
        rv=0; err=0; rp=2; rc=1; ra=b; ra_overflow=1;
        diag(0,0,2,1,"overflow crossing the B cursor");
        check(agu && !req,"wide read with legal low bits is rejected");
        ra_overflow=0; ra=end_b-4; #1;
        check(req && !wr && data==0 && !agu && take_r,"last padded B word allowed");
        rc=2; #1;
        check((TK==32 && req && !agu) || (TK==64 && !req && agu),"chunk 2 is specific to TK32 at K=65");
    endtask

    task automatic record_cases;
        fresh();
        want_w=1; want_r=1;
        diag(3'b011,c,1,'hff,"fresh C offer, no acceptance yet");
        check(take_w && !take_r && req && wr && !quiet && !quiet_next,"write wins simultaneous arbitration");
        tick(); want_w=0; wa=a; wd=0; wp=3; halt=1;
        repeat (7) begin
            diag(3'b011,c,1,'hff,"frozen C offer");
            check(held && !debt && !take_w && !take_r && wr && addr==c && data==32'hd17ea805,
                  "hold full write payload and tag in drain");
            tick();
        end
        ready=1; #1; check(req && !quiet_next,"late acceptance leaves a debt");
        tick(); ready=0;
        diag(3'b111,c,1,'hff,"C debt after late acceptance");
        check(!req && debt && !held && !quiet,"drain has one accepted write");
        repeat(7) tick();
        rv=1; err=1;
        diag(3'b111,c,1,'hff,"matched failing C response");
        check(fault && fault_write && fault_addr==c && !write_ok && quiet_next,"last matched error drains on this edge");
        tick(); rv=0; err=0; #1; check(quiet && !debt && !req,"C debt retired, no new work");

        fresh(); reader_b=1; ra=b+8; want_r=1; ready=1;
        tick(); want_r=0; rp=3; rc=0; reader_b=0; ra=a;
        ready=0; want_w=1;
        diag(3'b101,b+8,2,1,"accepted B read with live cursor changed");
        check(debt && !req,"one outstanding blocks another choice");
        rv=1;
        diag(3'b101,b+8,2,1,"response still belongs to B during E1 replacement");
        check(read_ok && !write_ok && !fault && (req==E1) && (take_w==E1),
              "E2 has no second request in response cycle, E1 can replace");
        tick(); rv=0; #1;
        check(req && wr && (held==E1) && !debt,"next C offer follows selected schedule");
        ready=1; tick(); want_w=0; rv=1; err=1; ambiguous=1;
        diag(0,0,'hff,'hff,"ambiguous response to accepted C");
        check(orphan && !fault && !read_ok && !write_ok && !quiet_next,"ambiguous owner cannot clear debt");
        tick(); ambiguous=0; err=0; #1;
        check(debt && write_ok && quiet_next,"single matching response retires ambiguous debt");
        tick(); rv=0; #1; check(quiet,"C debt released");

        fresh(); want_r=1; ra=a+4; ready=0; tick(); want_r=0; ready=1; rv=1;
        diag(0,0,'hff,'hff,"orphan simultaneous with an old offer becoming accepted");
        check(orphan && req && !read_ok && !quiet_next,"the orphan cannot pay the new debt");
        tick(); rv=0; #1; check(debt && !quiet,"just accepted A is outstanding");
        rv=1; err=1; diag(3'b101,a+4,2,1,"matched A error");
        check(fault && !fault_write && fault_addr==a+4 && quiet_next,"A error from the accepted read");
        tick(); rv=0; err=0;
        fresh(); want_r=1; tick();
        check(held,"reach stalled offer before reset"); fresh();
        want_w=1; ready=1; tick();
        check(debt,"reach accepted write before reset"); fresh();
        rv=1; diag(0,0,'hff,'hff,"old response after common reset");
        check(orphan && !fault && quiet_next,"old epoch cannot be matched");
    endtask

    task automatic start_reader;
        rstart=1; tick(); rstart=0; #1;
        check(!rwant && !iv,"no memory work before frame credit");
        repeat(2) tick();
        ir=1; tick(); #1;
        check(rwant && !iv && !is_b && raddr==abase && panel==0 && chunk==0,"first A miss");
    endtask
    task automatic return_word(input bit aligned_word=0);
        rchosen=1; tick(); rchosen=0;
        check(!rwant && !iv,"miss reserves the cache before response");
        response=1; tick(); response=0; #1;
        if (FAST && aligned_word)
            check(iv && ikeep==4'hf && idata==rdata && !ilast && !rwant,"aligned return reaches output");
        else check(reader.hit && !iv && !rwant,"response fills cache before pack");
    endtask
    task automatic reader_cases;
        fresh(); start_reader(); return_word();
        rfatal=1; tick(); rfatal=0; rhalt=1; #1;
        check(!iv && !rwant && ikeep==0 && !ilast && !rquota,"fatal on final cache hit suppresses new beat");
        repeat(7) tick(); check(!iv,"no delayed post-fatal input");

        fresh(); start_reader(); rchosen=1; tick(); rchosen=0;
        response=1; rfatal=1; tick(); response=0; rfatal=0; rhalt=1; #1;
        check(!iv && !rwant && !reader.cache_valid,"first fatal with response discards data");

        fresh(); start_reader(); return_word(); ir=0; tick();
        check(iv && idata==32'h2a && ikeep==1 && !ilast,"control case publishes valid tail and zero padding");
        rfatal=1; tick(); rfatal=0; rhalt=1; rdata='1;
        repeat (7) begin
            check(iv && idata==32'h2a && ikeep==1 && !ilast && !rwant,"visible native data/keep/last held in drain");
            tick();
        end
        ir=1; tick(); #1; check(!iv && !rwant && rquota==0,"one late fire, no new work or quota");

        fresh(); start_reader(); return_word(); ir=0; tick();
        cancel=1; rfatal=1; tick(); cancel=0; rfatal=0; #1;
        check(!iv && !rwant,"core fatal cancels its executing input stream");

        fresh(); start_reader(); return_word(); tick(); tick(); tick();
        check(is_b && rwant && raddr==bbase,"B frame starts with credit and invalid cache");
        rdata=32'habcdef63; return_word(); tick(); #1;
        check(iv && ir && idata=='h63 && ikeep==1 && ilast && rquota==1,"visible final B before fatal");
        rfatal=1; #1;
        check(iv && ir && rquota==1,"first-fatal feedback cannot retract a visible B fire");
        tick(); rfatal=0; rhalt=1; #1;
        check(!iv && !rwant && !rquota,"no B reoffer after fatal-edge handshake");

        // A word at FFFFFFFC is representable. The next read is a byte
        // beyond 32 bits. Force only the old base at this unit boundary.
        fresh(); rm=1; rn=1; rk=5; abase=32'hffff_fffc;
        start_reader(); ir=0; return_word(1); repeat(4) tick();
        check(iv && ikeep==4'hf && idata==rdata,"gather first entire word");
        ir=1; tick(); #1;
        check(rwant && rover && raddr==0,"reader exports carry of actual wide addition");
    endtask

    task automatic start_writer;
        monitor=1; live=0; #1;
        check(!ordy && stream_panel==0,"CMD_PENDING presents a fresh acceptance cursor");
        wstart=1; tick(); wstart=0; live=1; #1;
        check(ordy && !slot && committed==0,"new writer has one free slot");
    endtask
    task automatic writer_walk(input bit excess_at_final_ack);
        logic [31:0] expected_addr,expected_data;
        int elements;
        fresh(); start_writer();
        quota=16; tick(); quota=0;
        for (int p=0;p<2;p++) begin
            elements=p==0 ? 16 : 2;
            for (int q=0;q<elements;q++) begin
                // Dense C has row stride 9. Panel 0 is 2x8, panel 1 is 2x1.
                expected_addr=cbase+4*(p==0 ? (q/8)*9+q%8 : q*9+8);
                expected_data=32'hfa00+p*16+q;
                ov=1; od=expected_data; olast=p==1 && q==1; #1;
                check(outfire && !bad_meta && stream_panel==8'(p),"correct output handshake");
                tick(); ov=0; #1;
                check(slot && !ordy && want && write_panel==8'(p) && writer.write_q==6'(q),
                      "result slot captures pre-edge p/q and closes ready");
                check(waddr==expected_addr && !wover && wdata==expected_data,"C scatter address and payload");
                if (p==0 && q==15) begin
                    check(stream_panel==1 && committed==0,"p_accept advanced before RAM panel 0 commit");
                    ov=1; quota=2; #1;
                    check(!ordy && bad_meta,"pre-edge quota still blocks next panel on same B fire");
                    ov=0; tick(); quota=0;
                    ov=1; od=32'hfa10; olast=0; #1;
                    check(!ordy && !bad_meta,"legitimate next panel can stall under open quota");
                end
                if (p==1 && q==1)
                    check(stream_panel==8'hff && committed==1,"all native C consumed before final RAM response");
                repeat (q==0 ? 7 : 1) begin
                    check(want && waddr==expected_addr && wdata==expected_data &&
                          write_panel==8'(p) && writer.write_q==6'(q),"slot invariant before delayed selection");
                    tick();
                end
                wchosen=1; tick(); wchosen=0; #1;
                check(slot && !want && !ordy && !panel_ack,"selection reserves only one write");
                wok=1;
                if (p==1 && q==1 && excess_at_final_ack) begin
                    ov=1; #1;
                    check(bad_meta && !outfire && !panel_ack && !last_ack && stream_panel==8'hff,
                          "excess plus final matching response blocks both commits with exhausted tag");
                end else begin
                    #1;
                    check(panel_ack==(q==elements-1) && last_ack==(p==1 && q==1) && !bad_meta,
                          "only final successful write of a panel can commit");
                end
                tick(); wok=0; ov=0; #1;
                check(!slot,"retire old C slot, including response on first fatal");
            end
        end
        check(committed==(excess_at_final_ack ? 1 : 2) &&
              writer.count==18 && writer.budget==18 && !ordy && !want,"final count, quota and commits");
        if (!excess_at_final_ack) begin
            live=0; monitor=0; ov=1; #1;
            check(!bad_meta,"closed job stops monitoring");
            monitor=1; #1;
            check(bad_meta && stream_panel==0,"second CMD_PENDING cannot inherit first job's exhausted tag");
            tick(); #1;
            check(committed==0 && writer.count==0 && writer.budget==0,"CMD_PENDING clears previous job accounting");
        end
    endtask

    task automatic writer_cases;
        writer_walk(0); writer_walk(1);
        fresh(); start_writer(); ov=1; quota=16; #1;
        check(outfire && bad_meta && stream_panel==0,"first output present on same edge as initial quota");
        tick(); ov=0; quota=0; whalt=1; live=0; #1;
        check(!slot && !want && writer.count==1,"invalid handshake counted and creates no write");

        fresh(); start_writer(); quota=16; tick(); quota=0;
        ok=3; ov=1; #1; check(bad_meta && outfire,"bad keep at actual out_fire");
        tick(); ov=0; #1; check(!slot && !want && writer.count==1,"discard malformed output");

        fresh(); start_writer(); quota=16; tick(); quota=0;
        ov=1; olast=1; #1; check(bad_meta && outfire,"early last checked at out_fire");
        tick(); ov=0; #1; check(!slot && !want,"bad last does not create a write");

        fresh(); start_writer(); quota=16; tick(); quota=0;
        ov=1; tick(); ov=0; wfatal=1; #1;
        check(slot && want && !wchosen,"reach occupied slot never selected by busy issuer");
        tick(); wfatal=0; whalt=1; live=0; #1;
        check(!slot && !want && !ordy && committed==0,"unoffered slot cannot issue in drain");

        fresh(); wm=1; wn=2; cbase=32'hffff_fffc;
        start_writer(); quota=2; tick(); quota=0;
        ov=1; tick(); ov=0; #1; check(waddr==32'hffff_fffc && !wover,"first C address still representable");
        wchosen=1; tick(); wchosen=0; wok=1; tick(); wok=0;
        ov=1; olast=1; tick(); ov=0; #1;
        check(want && waddr==0 && wover,"writer exports carry from real C address arithmetic");
    endtask

    initial begin
        guard_cases(); record_cases(); reader_cases(); writer_cases();
        $display("R45_DMA_PASS TK=%0d E1=%0d checks=%0d",TK,E1,checks);
        $finish;
    end
endmodule
