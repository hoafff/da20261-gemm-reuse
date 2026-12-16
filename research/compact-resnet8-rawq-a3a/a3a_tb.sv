`timescale 1ns/1ps
module a3a_tb;
 localparam [2:0] A=0,B=1,C=2,P=3,Q=4;
 localparam [31:0] AA=32'h1c00,BB=32'h2800,CC=32'h2000,PP=32'h3400,QQ=32'h3800;
 logic clk=0;always #6 clk=~clk;
 logic sys_rst_n=1,sel=0,enable=0,wr=0;
 logic[31:0] addr=0,wd=0;
 logic[3:0] strb=0;
 wire[31:0] rd;
 wire ready,err,irq;
 logic rq_requested=0;
 logic[31:0] rq_p_i=PP,rq_q_i=QQ;
 logic[7:0] rq_epoch_i=8'h15;
 logic cv=0,cw=0,fv=0;
 logic[31:0] ca=0,cd=0,fa=0;
 logic[3:0] cm=0;
 wire cr,crv,ce,fr,frv,fe;
 wire[31:0] cdata,fdata;
 a3a_top dut(.*);

 logic[31:0] seed[0:4095],expected[0:4095];
 logic[31:0] ab_addr[0:335],c_addr[0:255],c_word[0:255],
             p_addr[0:95],p_word[0:95],q_addr[0:63],q_word[0:63];
 integer rise=0,active_edges=0,job_start_edge=0,success_edge=0,done_edge=0,last_raw_edge=0,last_q_edge=0;
 integer iv_count=0,raw_count=0,ab_req_n=0,c_req_n=0,p_req_n=0,q_req_n=0,req_n=0,ret_n=0;
 integer a_seen=0,b_seen=0,ab_ret_n=0,c_ret_n=0,p_ret_n=0,q_ret_n=0,quota_sum=0,quota_pan=0;
 integer c_acks=0,q_acks=0,e1=0,older_c=0,cached_switch_n=0,q_inflight_seen=0,done_count=0;
 integer phase=0; // 0 staging, 1 wait for launch, 2 active, 3 observed complete.
 logic prior_debt=0,prior_hold=0,prev_q_ack=0,raw_hold=0;
 logic[36:0] raw_payload=0;
 integer prior_p_panel=0;
 logic[91:0] prev_payload;
 logic [2:0] prev_kind;
 logic[31:0] prev_addr;
 logic[7:0] prev_ep,prev_pan,prev_seq;
 wire[91:0] payload={dut.req_kind,dut.req_epoch,dut.req_panel,dut.req_seq,dut.daddr,dut.ddata,dut.dwr};
 always @(posedge clk)begin
  if(!dut.rst_n)begin
   prior_debt=0;prior_hold=0;raw_hold=0;
  end else begin
   rise++;
   if(phase==1&&dut.launch)begin
    if(!sel||!enable||addr!=32'h40001018||dut.lock||!rq_requested||dut.rq_active)
       $fatal(1,"LIVE_START_NOT_ACTUAL_APB");
    phase=2;job_start_edge=rise;
    $display("A3_LAUNCH %0d %08h",rise,addr);
   end
   if(phase==2)begin
    active_edges++;
    if(dut.native_err||dut.fatal_edge||dut.halt||dut.meta_bad||dut.dma_agu_bad||dut.dma_orphan||dut.amb)
       $fatal(1,"A3_FAULT tick=%0d native=%b code=%h ctl=%h meta=%b P=%b/%b Q=%b fork=%b start=%b AGU=%b orphan=%b",
           rise,dut.native_err,dut.native_code,dut.ctl.fault_code,dut.meta_bad,dut.p_tag_fault,
           dut.p_sem_fault,dut.u_fault,dut.fork_excess,dut.side_start_fault,dut.dma_agu_bad,dut.dma_orphan);
    if(dut.fab.cpu_access&&dut.fab.dma_access ||
       dut.fab.ce0!==(dut.fab.cpu_access||dut.fab.dma_access) ||
       dut.dma_held&&dut.dma_debt || prior_debt!==dut.dma_debt || prior_debt!==dut.drv)
      $fatal(1,"A3_ONE_DEBT tick=%0d",rise);
    if(prior_hold&&(!dut.dreq||payload!==prev_payload)) $fatal(1,"A3_HELD_ADDRESS_DATA");
    if(raw_hold&&(!dut.raw_v||{dut.olast,dut.okeep,dut.raw_data}!==raw_payload))
      $fatal(1,"A3_NATIVE_STALL_UNSTABLE");
    raw_hold=dut.raw_v&&!dut.raw_ready;raw_payload={dut.olast,dut.okeep,dut.raw_data};
    if(dut.rq_active&&dut.live&&dut.raw_v&&dut.core.ocount>0&&
        (int'(dut.core.m0>>3)*2+int'(dut.core.n0>>3))>raw_count/64)
      older_c++;
    if(int'(dut.p_panel)!=prior_p_panel)begin
      if(!prev_q_ack||int'(dut.p_panel)!=prior_p_panel+1||dut.p_fill!==0)
        $fatal(1,"A3_CACHE_PREMATURE_EJECT");
      cached_switch_n++;
      $display("A3_CACHE %0d %0d %0d",rise,dut.p_panel,dut.rq_q_committed);
    end
    prior_p_panel=int'(dut.p_panel);prev_q_ack=dut.rq_q_ack;
    if(dut.infire)begin
      if(iv_count>=336||dut.ikeep!==15||dut.ilast!==(iv_count==335)||
         dut.idata!==seed[ab_addr[iv_count][13:2]] || dut.reader_b!==(ab_addr[iv_count]>=BB))
        $fatal(1,"A3_IV %0d %h",iv_count,dut.idata);
      $display("A3_IV %0d %0d %08h %b %x",rise,iv_count,dut.idata,dut.ilast,dut.ikeep);
      iv_count++;
    end
    if(dut.quota!=0)begin
      if(!dut.infire||!dut.reader_b||dut.quota!=64||quota_pan>=4)
        $fatal(1,"A3_QUOTA");
      quota_sum+=int'(dut.quota);quota_pan++;
      $display("A3_QUOTA %0d %0d %0d",rise,quota_pan,quota_sum);
    end
    if(dut.outfire!==(dut.raw_v&&dut.raw_ready)||
       (dut.outfire!==(dut.q_v&&dut.q_ready)&&dut.rq_active))
       $fatal(1,"A3_ATOMIC_C_Q_FORK");
    if(dut.outfire)begin
      if(raw_count>=256||raw_count>=quota_sum||dut.raw_data!==c_word[raw_count]||dut.okeep!==15||
         dut.olast!==(raw_count==255)||!dut.cache_ready||dut.p_panel!==3'(raw_count/64))
        $fatal(1,"A3_LIVE_C_OR_TAG %0d got=%h exp=%h",raw_count,dut.raw_data,c_word[raw_count]);
      $display("A3_RAW %0d %0d %08h %b %0d",rise,raw_count,dut.raw_data,dut.olast,dut.p_panel);
      raw_count++;
      if(dut.olast)last_raw_edge=rise;
    end
    if(dut.native_done)begin
     if(done_count!=0||last_raw_edge==0||rise!=last_raw_edge+1||!dut.reader_end||raw_count!=256)
       $fatal(1,"A3_NOT_ACTUAL_NATIVE_DONE");
     done_edge=rise;done_count++;
     $display("A3_NATIVE_DONE %0d",rise);
    end
    if(dut.panel_ack&&dut.rq_q_ack)$fatal(1,"A3_DUAL_ACK_ON_SINGLE_OLD_OWNER");
    if(dut.rq_q_committed==63&&(prior_debt&&prev_kind==Q||dut.dreq&&dut.req_kind==Q))begin
      q_inflight_seen++;
      if(!dut.lock||dut.complete||dut.ctl.state!=2||dut.ctl.pending!=0)
        $fatal(1,"A3_Q_LAST_PREMATURE_SUCCESS");
    end
    if(prior_debt)begin
      if(dut.derr||!dut.dma_diag_valid||!dut.dma_diag_accepted||dut.dma_diag_addr!==prev_addr||
         {dut.rq_ret_kind,dut.rq_ret_epoch,dut.rq_ret_panel,dut.rq_ret_seq,dut.rq_ret_addr}
         !=={prev_kind,prev_ep,prev_pan,prev_seq,prev_addr})
         $fatal(1,"A3_OLD_OWNER %0d",rise);
      if(dut.panel_ack!==(prev_kind==C&&prev_seq==63)||
         dut.rq_q_ack!==(prev_kind==Q&&prev_seq==15))
         $fatal(1,"A3_ACK_KIND_SEQ");
      case(prev_kind)
       A,B:begin
        if(ab_ret_n>=336||prev_addr!==ab_addr[ab_ret_n]||dut.drdata!==seed[prev_addr[13:2]]||!dut.rd_ok)
          $fatal(1,"A3_AB_RET %0d addr=%h",ab_ret_n,prev_addr);
        ab_ret_n++;
       end
       C:begin
        if(c_ret_n>=256||prev_addr!==c_addr[c_ret_n]||prev_pan!==8'(c_ret_n/64)||
           prev_seq!==8'(c_ret_n%64)||dut.drdata!==0||!dut.wr_ok)
          $fatal(1,"A3_C_RET");
        c_ret_n++;
       end
       P:begin
        if(p_ret_n>=96||prev_addr!==p_addr[p_ret_n]||prev_pan!==8'(p_ret_n/24)||
           prev_seq!==8'(p_ret_n%24)||dut.drdata!==p_word[p_ret_n])
          $fatal(1,"A3_P_RET %0d",p_ret_n);
        p_ret_n++;
       end
       Q:begin
        if(q_ret_n>=64||prev_addr!==q_addr[q_ret_n]||prev_pan!==8'(q_ret_n/16)||
           prev_seq!==8'(q_ret_n%16)||dut.drdata!==0)
          $fatal(1,"A3_Q_RET");
        q_ret_n++;
        if(q_ret_n==64)begin
          if(!dut.rq_q_ack||dut.complete||dut.rq_q_committed!==63||done_count!=1||!dut.lock||done_edge>=rise)
             $fatal(1,"A3_Q_LAST_NOT_DEFERRED");
          last_q_edge=rise;
        end
       end
       default:$fatal(1,"A3_RET_KIND");
      endcase
      if(dut.panel_ack)c_acks++;
      if(dut.rq_q_ack)q_acks++;
      ret_n++;
      $display("A3_RET %0d %0d %0d %0d %08h %08h %b%b",rise,prev_kind,prev_pan,prev_seq,prev_addr,dut.drdata,dut.panel_ack,dut.rq_q_ack);
    end
    if(dut.complete)begin
      if(last_q_edge==0||last_q_edge>=rise||dut.committed!=4||dut.rq_q_committed!=64||!dut.lock||
         !dut.rq_peer_ready||!dut.ctl.done_seen||dut.dreq||dut.dma_held||dut.dma_debt||dut.drv||
         dut.slot_full||dut.core_busy||!dut.reader_end||c_acks!=4||q_acks!=4||dut.irq)
        $fatal(1,"A3_COMPLETE_BARRIER");
      success_edge=rise;
      phase=3;
      $display("A3_COMPLETE %0d qlast=%0d done=%0d C=%0d Q=%0d",rise,last_q_edge,done_edge,dut.committed,dut.rq_q_committed);
    end
    if(prior_debt&&dut.dreq&&dut.dready)begin
      if(dut.derr||dut.amb) $fatal(1,"A3_E1_BAD_RESP");
      e1++;
      $display("A3_E1 %0d %0d %0d",rise,prev_kind,dut.req_kind);
    end
    prior_hold=dut.dreq&&!dut.dready;prev_payload=payload;
    prior_debt=dut.dreq&&dut.dready;
    if(prior_debt)begin
      if(!dut.fab.dma_access||dut.fab.word_index!==dut.daddr[13:2]||dut.fab.wr!==dut.dwr||
         dut.fab.wd!==dut.ddata||dut.fab.mask!==dut.mask||dut.req_epoch!==8'h15||
         dut.dwr!==(dut.req_kind==C||dut.req_kind==Q)||dut.mask!==(dut.dwr?4'hf:4'h0))
         $fatal(1,"A3_P0_PHYSICAL_MASK");
      prev_kind=dut.req_kind;prev_addr=dut.daddr;prev_ep=dut.req_epoch;prev_pan=dut.req_panel;prev_seq=dut.req_seq;
      case(prev_kind)
       A,B:begin
        if(ab_req_n>=336||prev_addr!==ab_addr[ab_req_n]||dut.ddata!==0||
           prev_kind!==(prev_addr>=BB?B:A))$fatal(1,"A3_AB_REQ %0d addr=%h expect=%h",ab_req_n,prev_addr,ab_addr[ab_req_n]);
        ab_req_n++; if(prev_kind==A)a_seen++;else b_seen++;
       end
       C:begin
        if(c_req_n>=256||prev_addr!==c_addr[c_req_n]||dut.ddata!==c_word[c_req_n]||
           prev_pan!==8'(c_req_n/64)||prev_seq!==8'(c_req_n%64))$fatal(1,"A3_C_REQ %0d",c_req_n);
        c_req_n++;
       end
       P:begin
        if(p_req_n>=96||prev_addr!==p_addr[p_req_n]||dut.ddata!==0||
           prev_pan!==8'(p_req_n/24)||prev_seq!==8'(p_req_n%24))$fatal(1,"A3_P_REQ %0d",p_req_n);
        p_req_n++;
       end
       Q:begin
        if(q_req_n>=64||prev_addr!==q_addr[q_req_n]||dut.ddata!==q_word[q_req_n]||
           prev_pan!==8'(q_req_n/16)||prev_seq!==8'(q_req_n%16))$fatal(1,"A3_Q_REQ %0d",q_req_n);
        q_req_n++;
       end
       default:$fatal(1,"A3_REQ_KIND");
      endcase
      req_n++;
      $display("A3_REQ %0d %0d %0d %0d %08h %08h %x",rise,prev_kind,prev_pan,prev_seq,prev_addr,dut.ddata,dut.mask);
    end
   end
  end
 end

 task low;@(negedge clk);#1;endtask
 task tick;@(posedge clk);#1;endtask
 task apb(input bit w,input logic[11:0] ax,input[31:0] data,output logic[31:0] readback);
   low();sel=1;enable=0;wr=w;addr={20'h40001,ax};wd=data;strb=w?15:0;
   @(posedge clk);if(err||dut.launch)$fatal(1,"A3_APB_SETUP");
   low();enable=1;
   @(posedge clk);if(!ready||err)$fatal(1,"A3_APB_ACCESS %x",ax);
   readback=rd;
   $display("A3_APB %0d %b %03x %08h",rise,w,ax,w?wd:rd);
   #1;low();sel=0;enable=0;wr=0;strb=0;
 endtask
 task aw(input logic[11:0] ax,input[31:0] data);
   logic [31:0] discard;apb(1,ax,data,discard);
 endtask
 task ar(input logic[11:0] ax,output logic[31:0] data);
   apb(0,ax,0,data);
 endtask
 logic [31:0] sample;
 task cpu(input bit w,input[31:0] ax,data,expect_d);
   low();cv=1;cw=w;ca=ax;cd=data;cm=w?15:0;
   @(posedge clk);if(!cr||!dut.fab.cpu_access||dut.fab.dma_access)$fatal(1,"A3_PEER_P0_REQ %h",ax);
   low();cv=0;cw=0;cm=0;
   @(posedge clk);if(!crv||ce||(!w&&cdata!==expect_d))$fatal(1,"A3_PEER_P0_RET %h got=%h exp=%h",ax,cdata,expect_d);
   sample=cdata;#1;
 endtask
 logic[31:0] x,digest=0;
 initial begin
   $readmemh("fixture/seed.hex",seed);$readmemh("fixture/expected.hex",expected);
   $readmemh("fixture/ab_addr.hex",ab_addr);
   $readmemh("fixture/c_addr.hex",c_addr);$readmemh("fixture/c_word.hex",c_word);
   $readmemh("fixture/p_addr.hex",p_addr);$readmemh("fixture/p_word.hex",p_word);
   $readmemh("fixture/q_addr.hex",q_addr);$readmemh("fixture/q_word.hex",q_word);
   #1;sys_rst_n=0;repeat(4)tick();low();sys_rst_n=1;repeat(3)tick();
   for(integer i=0;i<4096;i++)cpu(1,32'(4*i),seed[i],0);
   ar('h000,x);if(x!==32'h44413236)$fatal(1,"A3_ID");
   ar('h004,x);if(x!==32'h80030001)$fatal(1,"A3_ABI");
   ar('h008,x);if(x!==32'h707f)$fatal(1,"A3_CAPS");
   ar('h00c,x);if(x!==32'h40080802)$fatal(1,"A3_GEOM");
   ar('h010,x);if(x!==32'h00802020)$fatal(1,"A3_LIMITS");
   ar('h014,x);if(x!==32'h10048001)$fatal(1,"A3_MEM");
   aw('h020,16);aw('h024,16);aw('h028,28);aw('h02c,AA);aw('h030,BB);aw('h034,CC);aw('h038,8192);
   aw('h044,3);
   ar('h01c,x);if(x[6:0]!==7'h28||dut.rq_active||irq)$fatal(1,"A3_READY_FROM_ACTUAL_CTL");
   low();rq_requested=1;phase=1;
   aw('h018,1);
   if(phase!=2||!dut.lock||!dut.rq_active||dut.rq_p!==PP||dut.rq_q!==QQ||dut.rq_epoch!==8'h15)
      $fatal(1,"A3_SNAPSHOT");
   low();rq_requested=0;rq_p_i=32'h3100;rq_q_i=32'h3500;rq_epoch_i=8'h99;
   // One read-only P1 guard probe. No artificial ready/response, no extra P0 transactions in job.
   fv=1;fa=QQ;@(posedge clk);if(!fr||dut.fab.ce1)$fatal(1,"A3_Q_FETCH_LOCK");
   low();fv=0;@(posedge clk);if(!frv||!fe||fdata!==0)$fatal(1,"A3_Q_FETCH_GUARD");#1;
   while(phase!=3)begin
     ar('h01c,x);
     if(x[4:2]!=0)$fatal(1,"A3_STATUS_ERROR %08h",x);
     repeat(17)tick();
   end
   if(irq!==1||dut.lock||iv_count!=336||quota_sum!=256||quota_pan!=4||raw_count!=256||
      a_seen!=112||b_seen!=224||c_req_n!=256||p_req_n!=96||q_req_n!=64||
      ab_ret_n!=336||c_ret_n!=256||p_ret_n!=96||q_ret_n!=64||req_n!=752||ret_n!=752||
      done_count!=1||e1==0||older_c==0||cached_switch_n!=4||q_inflight_seen==0)
      $fatal(1,"A3_TOTALS IV=%0d RAW=%0d A=%0d B=%0d C=%0d P=%0d Q=%0d E1=%0d OLDER=%0d CACHE=%0d QLAST=%0d",
      iv_count,raw_count,a_seen,b_seen,c_ret_n,p_ret_n,q_ret_n,e1,older_c,cached_switch_n,q_inflight_seen);
   ar('h01c,x);if(x[6:0]!==7'h22)$fatal(1,"A3_SUCCESS_PENDING_NOT_READY %08h",x);
   ar('h03c,x);if(x[4:0]!==4||x[12:8]!==4)$fatal(1,"A3_PANELS");
   ar('h040,x);if(x!==1)$fatal(1,"A3_DONE_IRQ_PENDING");
   aw('h040,1);
   ar('h01c,x);if(x[6:0]!==7'h2a||irq||dut.lock)$fatal(1,"A3_SUCCESS_AFTER_W1C %08h",x);
   ar('h040,x);if(x!==0)$fatal(1,"A3_DONE_PENDING_AFTER_W1C");
   // Full readback via real P0. Hash uses only the actual sampled Q read words.
   for(integer i=0;i<4096;i++)begin
     cpu(0,32'(4*i),0,expected[i]);
     if(32'(4*i)>=QQ&&32'(4*i)<QQ+256)begin
       for(integer lane=0;lane<4;lane++)digest=(digest<<5)+digest+32'(sample[8*lane+:8]);
     end
     $display("A3_READ %08h %08h",32'(4*i),sample);
   end
   if(digest!==32'h163a4a2f) $fatal(1,"A3_Q_HASH %08h",digest);
   $display("A3_PASS IV=%0d RAW=%0d DMA=%0d/%0d A=%0d B=%0d C=%0d P=%0d Q=%0d ACK_C=%0d ACK_Q=%0d E1=%0d OLD_FIFO=%0d CACHE=%0d QHOLD=%0d READBACK=4096 DIGEST=%08h",
     iv_count,raw_count,req_n,ret_n,a_seen,b_seen,c_ret_n,p_ret_n,q_ret_n,c_acks,q_acks,e1,older_c,cached_switch_n,q_inflight_seen,digest);
   $finish;
 end
 initial begin #900000;$fatal(1,"A3_BOUNDED_TIMEOUT");end
endmodule
