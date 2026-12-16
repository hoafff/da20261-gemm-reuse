`timescale 1ns/1ps
module tb;
 localparam [31:0] A0='h1c00,B0='h2800,C0='h2000,P0='h3400,Q0='h3800,G='h31b00f5a;
 localparam [2:0] C=2,P=3,Q=4;
 logic clk=0;always #6 clk=~clk;
 logic sys_rst_n=1,rst_sync,rst_n;
 always_ff @(posedge clk or negedge sys_rst_n)
   if(!sys_rst_n)begin rst_sync<=0;rst_n<=0;end
   else begin rst_sync<=1;rst_n<=rst_sync;end

 logic sel=0,enable=0,wr=0;
 logic[31:0] addr=0,wd=0;
 logic[3:0] strb=0;
 wire dev=addr[31:12]==20'h40001;
 wire reg_ready,reg_err,ready=dev?reg_ready:rst_n,err=dev?reg_err:rst_n&&sel&&enable,irq;
 wire[31:0] reg_data,rd=dev?reg_data:32'd0;
 logic rq_requested=0;
 logic[31:0] rq_p_i=P0,rq_q_i=Q0;
 logic[7:0] rq_epoch_i=8'h3b;
 wire rq_active,rq_q_ack;
 wire[31:0] rq_p,rq_p_end,rq_q,rq_q_end;
 wire[7:0] rq_epoch;
 wire[6:0] rq_q_committed;
 wire[15:0] m,n,k;
 wire[31:0] a,b,c,end_a,end_b,end_c;
 wire cmd,live,lock,halt,launch,complete,fatal_edge;
 logic native_done=0,reader_end=0;
 wire native_err;
 wire[3:0] native_code=native_err?4'd2:4'd0;
 wire quiet,slot_full,outfire,meta_bad,last_ack,panel_ack;
 wire[4:0] committed;
 wire[7:0] stream_panel,write_panel;
 wire dreq,dready,dwr,drv,data_fault,fault_write;
 wire[31:0] fault_addr,daddr,ddata,drdata;
 wire derr,amb;
 wire dma_held,dma_debt,dma_quiet_next,dma_orphan,dma_agu_bad;
 wire dma_diag_valid,dma_diag_write,dma_diag_accepted;
 wire[31:0] dma_diag_addr;
 wire[7:0] dma_diag_panel,dma_diag_chunk;
 wire[2:0] req_kind,rq_ret_kind;
 wire[7:0] req_epoch,req_panel,req_seq,rq_ret_epoch,rq_ret_panel,rq_ret_seq;
 wire[31:0] rq_ret_addr;
 logic raw_v=0,olast=0;
 logic[31:0] raw_data=0;
 wire[3:0] okeep=15;
 logic[6:0] quota=0;
 wire raw_ready,wr_want,wr_take,wr_ok,wr_of;
 wire[31:0] wr_addr,wr_data;
 logic cv=0,cw=0,fv=0;
 logic[31:0] ca=0,cd=0,fa=0;
 logic[3:0] cm=0;
 wire cr,crv,ce,fr,frv,fe;
 wire[31:0] cdata,fdata;
 wire cpu_debt=cv||crv;
 wire start_streams=cmd&&!halt&&!fatal_edge;
 wire core_busy=live&&!reader_end;
 wire cmd_ready=1'b1,reader_b=1'b0,infire=1'b0,in_stall=1'b0,out_stall=raw_v&&!raw_ready;
 wire[7:0] in_panel=0,in_chunk=0,native_panel=3,native_chunk=0;
 wire[3:0] ikeep=0;
 wire native_tag_valid=native_err;
 wire rq_peer_ready;
 r4_control_a2b #(.EXPERIMENT(1)) ctl(
   .sel(sel&&dev),.addr(addr[11:0]),.ready(reg_ready),.err(reg_err),.rd(reg_data),.*);

 wire[15:0] lm,ln,lk;
 wire[31:0] la,lb,lc,lea,leb,lec,lrd;
 wire lready,lerr,lirq,lcmd,llive,llock,lhalt,llaunch,lcomplete,lfatal;
 r4_control #(.EXPERIMENT(1)) old(
   .sel(sel&&dev),.addr(addr[11:0]),.ready(lready),.err(lerr),.rd(lrd),.irq(lirq),
   .m(lm),.n(ln),.k(lk),.a(la),.b(lb),.c(lc),.end_a(lea),.end_b(leb),.end_c(lec),
   .cmd(lcmd),.live(llive),.lock(llock),.halt(lhalt),.launch(llaunch),.complete(lcomplete),.fatal_edge(lfatal),.*);
 r4_writer writer(.clk,.rst_n,.start(start_streams),.live,.monitor_live(lock),.halt,.fatal_edge,
   .m,.n,.c,.quota_increment(quota),.ov(raw_v),.ordy(raw_ready),.od(raw_data),.ok(okeep),.olast,
   .want(wr_want),.chosen(wr_take),.write_ok(wr_ok),.wa(wr_addr),.wd(wr_data),.committed,
   .last_ack,.panel_ack,.bad_meta(meta_bad),.had_output(outfire),.slot_full,.stream_panel,.write_panel,.wa_overflow(wr_of));
 logic[31:0] c_add[0:255],c_word[0:255],q_add[0:63],q_word[0:63];
 integer arm=-1,cy=0,cs=0,cr_ok=0,qs=0,qr_ok=0,ps=0,pr_ok=0,ca_count=0,qa_count=0;
 integer phy_c=0,phy_q=0,phy_p=0,guard_dm=0,old_checks=0,launch_count=0;
 integer held_ticks=0,qret_edge=-1,success_edge=-1,race_edge=-1,fresh_blocked=0;
 logic q_start=0,raw_final_sent=0,release_q=0,fresh=0,compare_old=0;
 wire q_last_phase=raw_final_sent&&((drv&&rq_ret_kind==C&&rq_ret_panel==3&&rq_ret_seq==63)||committed==4||halt);
 wire want_q=rq_active&&q_start&&qs<64&&(qs<63||q_last_phase)&&!(dma_debt&&rq_ret_kind==Q);
 wire want_p=rq_active&&(ps==0||fresh);
 wire typed_valid=wr_want||want_q||want_p;
 wire[2:0] kind=wr_want?C:want_q?Q:P;
 wire[31:0] typed_addr=wr_want?wr_addr:want_q?q_add[qs]:P0+(ps==0?0:4);
 wire[31:0] typed_data=wr_want?wr_data:want_q?q_word[qs]:32'd0;
 wire[7:0] typed_panel=wr_want?write_panel:want_q?8'(qs/16):8'd0;
 wire[7:0] typed_seq=wr_want?8'(cs%64):want_q?8'(qs%16):8'(ps);
 wire typed_take,raw_take,raw_wr_ok,matched,match_ok;
 assign wr_take=rq_active?(typed_take&&kind==C):raw_take;
 assign wr_ok=rq_active?(match_ok&&rq_ret_kind==C):raw_wr_ok;
 assign native_err=arm==3&&drv&&rq_ret_kind==C&&rq_ret_panel==3&&rq_ret_seq==63;
 assign rq_peer_ready=pr_ok==1&&qs==64;
 r4_issuer_a2 #(.E1(1),.TK(64)) issuer(
 .clk,.rst_n,.halt,.want_r(1'b0),.want_w(wr_want),.ra(32'd0),.wa(wr_addr),.wd(wr_data),
 .take_r(),.take_w(raw_take),.read_ok(),.write_ok(raw_wr_ok),.fault(data_fault),.fault_write,.fault_addr,.quiet,
 .req(dreq),.write(dwr),.addr(daddr),.data(ddata),.ready(dready),.rv(drv),.err(derr),
 .a,.end_a,.b,.end_b,.c,.end_c,.m,.n,.k,.reader_b,.in_panel,.in_chunk,.write_panel,
 .ra_overflow(1'b0),.wa_overflow(wr_of),.rv_ambiguous(amb),
 .dma_held,.dma_debt,.dma_quiet_next,.dma_orphan,.dma_agu_bad,
 .dma_diag_valid,.dma_diag_write,.dma_diag_accepted,.dma_diag_addr,.dma_diag_panel,.dma_diag_chunk,
 .rq_mode(rq_active),.base_p(rq_p),.end_p(rq_p_end),.base_q(rq_q),.end_q(rq_q_end),
 .ax_valid(typed_valid),.ax_overflow(wr_want&&wr_of),.ax_tag_ok(1'b1),.ax_kind(kind),
 .ax_addr(typed_addr),.ax_data(typed_data),.ax_epoch(rq_epoch),.ax_panel(typed_panel),.ax_seq(typed_seq),
 .ax_take(typed_take),.req_kind,.req_epoch,.req_panel,.req_seq,
 .ret_kind(rq_ret_kind),.ret_epoch(rq_ret_epoch),.ret_panel(rq_ret_panel),.ret_seq(rq_ret_seq),
 .ret_addr(rq_ret_addr),.ax_match(matched),.ax_ok(match_ok));
 wire last_q=dreq&&req_kind==Q&&req_panel==3&&req_seq==15;
 wire link=!last_q||release_q;
 wire f_dready;
 assign dready=link&&f_dready;
 wire[3:0] mask=dwr&&!(arm==2&&last_q)?4'hf:4'd0;
 r4_fabric_a2 #(.DMA_E1(1)) fab(
 .clk,.rst_n,.lock,.base_a(a),.end_a,.base_b(b),.end_b,.base_c(c),.end_c,
 .fetch_req_valid(fv),.fetch_req_addr(fa),.fetch_req_ready(fr),
 .fetch_rsp_valid(frv),.fetch_rsp_error(fe),.fetch_rsp_data(fdata),
 .c_valid(cv),.c_write(cw),.c_addr(ca),.c_wdata(cd),.c_strb(cm),.c_ready(cr),
 .c_rvalid(crv),.c_error(ce),.c_rdata(cdata),.c_rsp_ready(rst_n),
 .d_valid(dreq&&link),.d_write(dwr),.d_addr(daddr),.d_wdata(ddata),.d_strb(mask),
 .d_ready(f_dready),.d_rvalid(drv),.d_error(derr),.d_rsp_ambiguous(amb),.d_rdata(drdata),.d_rsp_ready(rst_n),
 .rq_mode(rq_active),.base_p(rq_p),.end_p(rq_p_end),.base_q(rq_q),.end_q(rq_q_end),.d_kind(req_kind));

 task diffcheck;
  if(compare_old&&rst_n)begin
   if({m,n,k,a,b,c,end_a,end_b,end_c,reg_data,reg_ready,reg_err,irq,cmd,live,lock,halt,launch,complete,fatal_edge}
   !=={lm,ln,lk,la,lb,lc,lea,leb,lec,lrd,lready,lerr,lirq,lcmd,llive,llock,lhalt,llaunch,lcomplete,lfatal} || rq_active)
       $fatal(1,"LEGACY_DIVERGES arm=%0d cy=%0d",arm,cy);
   old_checks++;
  end
 endtask

 bit model_debt=0,held_prev=0;
 logic[2:0] old_kind;
 logic[31:0] old_addr;
 logic[7:0] old_panel,old_seq,old_epoch;
 logic[91:0] held_bits;
 wire[91:0] payload={req_kind,req_epoch,req_panel,req_seq,daddr,ddata,dwr};
 wire sc=arm>=0;
 always @(posedge clk)begin
   if(!rst_n)begin model_debt=0;held_prev=0;end else begin
    cy++;
    diffcheck();
    if(sc)begin
     if((fab.cpu_access&&fab.dma_access)||fab.ce0!==(fab.cpu_access||fab.dma_access)||
         dma_held&&dma_debt||drv!==model_debt||dma_debt!==model_debt||amb||dma_orphan)
       $fatal(1,"P0/DEBT arm=%0d cy=%0d",arm,cy);
     if(held_prev&&(!dreq||payload!==held_bits))$fatal(1,"HELD_PAYLOAD");
     if(dreq&&!dready)begin held_ticks++;if(!last_q)$fatal(1,"unexpected hold");end
     if(launch)launch_count++;
     if(complete)begin
      if(success_edge!=-1||fatal_edge||!lock||halt)$fatal(1,"BAD_COMPLETE");
      if(arm==0&&(!last_ack||committed!=3||!ctl.done_seen))$fatal(1,"RAW_FAST_COMPLETION");
      if(arm==1&&(rq_q_committed!=64||committed!=4||dma_held||dma_debt||dreq||
         !ctl.done_seen||qret_edge<0||cy<=qret_edge))$fatal(1,"Q_EARLY_COMPLETION");
      if(arm>=2)$fatal(1,"FAULT_SUCCESS");
      success_edge=cy;
      $display("COMPLETE %0d %0d c_before=%0d q_before=%0d ack=%b%b dma=%b%b%b",arm,cy,committed,rq_q_committed,panel_ack,rq_q_ack,dma_held,dma_debt,dreq);
     end
     if(panel_ack)ca_count++;
     if(rq_q_ack)qa_count++;
     if(drv)begin
      if(!dma_diag_valid||!dma_diag_accepted||dma_diag_addr!==old_addr||dma_diag_write!==(old_kind!=P) ||
         (rq_active&&{rq_ret_kind,rq_ret_addr,rq_ret_panel,rq_ret_seq,rq_ret_epoch}!=={old_kind,old_addr,old_panel,old_seq,old_epoch}))
       $fatal(1,"WRONG_OLD_OWNER");
      if(old_kind==C&&!derr)cr_ok++;
      if(old_kind==P)begin if(derr||drdata!==G||dwr&&daddr==old_addr)$fatal(1,"P_DATA"); pr_ok++; end
      if(old_kind==Q&&!derr)qr_ok++;
      if(old_kind==Q&&old_seq==15&&old_panel==3)begin
       qret_edge=cy;
       $display("Q_LAST_RET %0d %0d err=%b ack=%b c=%0d q_before=%0d fresh=%b offer=%b",arm,cy,derr,rq_q_ack,committed,rq_q_committed,typed_valid,dreq);
       if(arm==1&&(!rq_q_ack||derr||complete))$fatal(1,"Q_OK_OR_DEFER");
       if(arm==2&&(!derr||!fatal_edge||rq_q_ack||!fresh||!typed_valid||kind!=P||
          dreq||typed_take||!sel||!enable||strb!=1||addr!=32'h40001040))
        $fatal(1,"ERROR_RACE_WITNESS");
       if(arm==3&&(derr||!halt||rq_q_ack||typed_take||!fresh))$fatal(1,"HALTED_DRAIN");
      end
      $display("RET %0d %0d %0d %0d %0d %08h %b",arm,cy,old_kind,old_panel,old_seq,old_addr,derr);
     end
     if(native_err)begin
      if(arm!=3||!fatal_edge||complete||!wr_ok||!writer.retire||panel_ack||last_ack||
         !typed_take||!last_q||dready||!dma_debt||!drv)
       $fatal(1,"ACTUAL_WRITER_FATAl_RACE");
      race_edge=cy;
      $display("OLD_C_NATIVE_Q_HELD %0d %0d old=%08h new=%08h",arm,cy,old_addr,daddr);
     end
     if(halt&&fresh&&!dma_held&&!dma_debt&&want_p&&kind==P&&
         typed_addr==P0+4&&typed_panel==0&&typed_valid)begin
      if(dreq||typed_take||fab.dma_access)$fatal(1,"FRESH_WHILE_HALTED");
      fresh_blocked++;
     end
     held_prev=dreq&&!dready;held_bits=payload;
     model_debt=dreq&&dready;
     if(model_debt)begin
      old_kind=req_kind;old_addr=daddr;old_panel=rq_active?req_panel:8'(cs/64);old_seq=rq_active?req_seq:8'(cs%64);old_epoch=req_epoch;
      if(rq_active&&req_epoch!==8'h3b)$fatal(1,"STALE_SNAPSHOT");
      case(req_kind)
       C:begin
        if(!dwr||!fab.dma_access||daddr!==c_add[cs]||ddata!==c_word[cs]||mask!=15||
           32'(old_panel)!=cs/64||32'(old_seq)!=cs%64)$fatal(1,"C_REQ %0d %h",cs,daddr);
        cs<=cs+1;phy_c++;
       end
       Q:begin
        if(!dwr||daddr!==q_add[qr_ok]||ddata!==q_word[qr_ok]||
           32'(req_panel)!=qr_ok/16||32'(req_seq)!=qr_ok%16)$fatal(1,"Q_REQ %0d",qr_ok);
        if(arm==2&&last_q)begin if(fab.dma_access||mask!=0)$fatal(1,"D_BAD_PHYSICAL");guard_dm++;end
        else begin if(!fab.dma_access||mask!=15)$fatal(1,"D_OK_PHYSICAL");phy_q++;end
       end
       P:begin if(dwr||!fab.dma_access||daddr!==P0||mask!=0||ps!=0)$fatal(1,"P_REQ");phy_p++;end
       default:$fatal(1,"REQ_KIND");
      endcase
      if(fab.dma_access&&(fab.word_index!==daddr[13:2]||fab.wr!==dwr||fab.mask!==mask||fab.wd!==ddata))
       $fatal(1,"PHYSICAL_REQUEST_NOT_MATCHED");
      $display("REQ %0d %0d %0d %0d %0d %08h %08h %b",arm,cy,old_kind,old_panel,old_seq,daddr,ddata,fab.dma_access);
     end
     if(typed_take&&kind==Q)qs<=qs+1;
     if(typed_take&&kind==P)ps<=ps+1;
    end
    #1;diffcheck();
   end
 end

 task low;@(negedge clk);#1;endtask
 task tick;@(posedge clk);#1;endtask
 task setup(input logic w,input [31:0] atx,dd,input [3:0] ss);
   sel=1;enable=0;wr=w;addr=atx;wd=dd;strb=ss;
 endtask
 task idle;sel=0;enable=0;wr=0;strb=0;endtask
 task apb(input logic w,input[31:0] atx,dd,input[3:0] ss,input logic ee,output logic[31:0] ret);
   low();setup(w,atx,dd,ss);#1;diffcheck();if(err||launch)$fatal(1,"APB_SETUP");tick();
   low();enable=1;#1;diffcheck();
   @(posedge clk);if(!ready||err!==ee)$fatal(1,"APB_ACCESS %h actual=%b expected=%b",atx,err,ee);
   ret=rd;$display("APB %0d %0d %b %08h %08h %x %b",arm,cy,w,atx,w?dd:ret,ss,err);#1;
   low();idle();
 endtask
 task aw(input[11:0] atx,input[31:0] datax,input bit e);
   logic[31:0] dummy;apb(1,{20'h40001,atx},datax,4'hf,e,dummy);
 endtask
 task ar(input[11:0] atx,output logic[31:0] result);
   apb(0,{20'h40001,atx},0,0,0,result);
 endtask
 task cpu(input logic w,input[31:0] ax,dd,input bit deny,input logic[31:0] expect_d);
   low();cv=1;cw=w;ca=ax;cd=dd;cm=w?4'hf:0;
   @(posedge clk);if(!cr||fab.cpu_access!==!deny)$fatal(1,"CPU_ADDR %h %b",ax,deny);
   low();cv=0;cw=0;cm=0;
   @(posedge clk);if(!crv||ce!==deny||(!w&&cdata!==expect_d))$fatal(1,"CPU_DATA %h got %h expected %h deny %b",ax,cdata,expect_d,deny);
   #1;
 endtask
 task reset;
   low();sys_rst_n=0;idle();rq_requested=0;q_start=0;raw_final_sent=0;release_q=0;fresh=0;
   cv=0;fv=0;raw_v=0;native_done=0;reader_end=0;quota=0;olast=0;
   repeat(3)tick();low();sys_rst_n=1;repeat(3)tick();
   if(lock||irq||dreq||drv||dma_debt||dma_held||rq_active)$fatal(1,"RESET_LEAK");
 endtask
 task raw_word(input int nn);
   low();raw_v=1;raw_data=c_word[nn];olast=(nn==255);#1;
   while(!raw_ready)begin low();#1;end
   tick();low();raw_v=0;olast=0;
   if(nn==255)begin native_done=1;reader_end=1;raw_final_sent=1;tick();low();native_done=0;end
 endtask
 task initialize;
   cs=0;cr_ok=0;qs=0;qr_ok=0;ps=0;pr_ok=0;ca_count=0;qa_count=0;phy_c=0;phy_q=0;phy_p=0;guard_dm=0;
   old_checks=0;launch_count=0;held_ticks=0;qret_edge=-1;success_edge=-1;race_edge=-1;fresh_blocked=0;
   rq_p_i=P0;rq_q_i=Q0;rq_epoch_i=8'h3b;
   cpu(1,P0,G,0,0);cpu(1,P0+4,G,0,0);cpu(1,Q0-4,G,0,0);cpu(1,Q0+256,G,0,0);
   cpu(1,q_add[63],G,0,0);cpu(1,C0-4,G,0,0);cpu(1,C0+1024,G,0,0);
   aw('h020,16,0);aw('h024,16,0);aw('h028,28,0);aw('h02c,A0,0);aw('h030,B0,0);aw('h034,C0,0);
   aw('h038,0,0);aw('h044,3,0);
 endtask

 logic[31:0] x;
 initial begin
  $readmemh("inputs/src/c_addr.hex",c_add);$readmemh("inputs/src/c_word.hex",c_word);
  $readmemh("inputs/src/q_addr.hex",q_add);$readmemh("inputs/src/q_word.hex",q_word);
  #1;sys_rst_n=0;repeat(3)tick();
  for(int v=0;v<4;v++)begin
   compare_old=0;arm=-1;reset();
   arm=v;compare_old=(v==0);initialize();
   ar('h000,x);if(x!==32'h44413236)$fatal(1,"ID");
   ar('h004,x);if(x!==32'h80030001)$fatal(1,"ABI");
   ar('h008,x);if(x!==32'h0000707f)$fatal(1,"CAPS");
   ar('h00c,x);if(x!==32'h40080802)$fatal(1,"GEOM");
   ar('h010,x);if(x!==32'h00802020)$fatal(1,"LIMITS");
   ar('h014,x);if(x!==32'h10048001)$fatal(1,"MEM");
   if(v==1)begin
    low();rq_requested=1;rq_q_i=P0;
    aw('h018,1,1);ar('h048,x);if(x!==4||lock||dreq)$fatal(1,"ALIAS_REJ");
    aw('h040,2,0);low();rq_q_i=32'hfffffff8;
    aw('h018,1,1);ar('h048,x);if(x!==4||lock||dreq)$fatal(1,"FIRST_REJECT_STICKY");
    ar('h040,x);if(x!==2||!irq)$fatal(1,"WRAP_PENDING");
    aw('h040,2,0);reset();arm=v;initialize();
    low();rq_requested=1;rq_q_i=32'hfffffff8;
    aw('h018,1,1);ar('h048,x);if(x!==3||lock||dreq)$fatal(1,"WRAP_REJ");
    aw('h040,2,0);
   end
   low();rq_requested=(v!=0);rq_p_i=P0;rq_q_i=Q0;rq_epoch_i=8'h3b;
   aw('h018,1,0);tick();
   if(!live||!lock||rq_active!==(v!=0)||launch_count!=1)$fatal(1,"START");
   low();rq_requested=0;rq_p_i='h3f88;rq_q_i='h3fa8;rq_epoch_i=8'hff;
   if(v!=0)begin
    if({rq_p,rq_p_end,rq_q,rq_q_end,rq_epoch}!=={P0,P0+32'd192,Q0,Q0+32'd256,8'h3b})$fatal(1,"SNAPSHOT");
    while(pr_ok!=1)tick();
    cpu(0,P0,0,1,0);cpu(0,Q0,0,1,0);
   end
   low();quota=64;repeat(4)tick();low();quota=0;
   for(int i=0;i<255;i++)raw_word(i);
   if(v!=0)begin low();q_start=1;while(qr_ok!=63)tick();end
   raw_word(255);
   if(v==0)begin
    while(success_edge<0)tick();
    ar('h040,x);if(x!==1||!irq||lock)$fatal(1,"RAW_IRQ");
    aw('h040,1,0);if(irq)$fatal(1,"RAW_W1C");
   end else begin
    while(!dma_held)tick();
    ar('h03c,x);if(v<3 ? (x[4:0]!=4) : (x[4:0]!=3))$fatal(1,"WAIT_PANELS %h",x);
    ar('h01c,x);if((x&3)!==1||!lock||(v<3&&irq)||(v==3&&!irq))$fatal(1,"WAIT_LOCK %h",x);
    cpu(0,C0,0,1,0);cpu(0,Q0,0,1,0);
    low();fv=1;fa=P0;
    @(posedge clk);if(!fr||fab.ce1)$fatal(1,"P1_LOCKED_REQ");
    low();fv=0;
    @(posedge clk);if(!frv||!fe||fdata!=0)$fatal(1,"P1_LOCKED_RSP");
    #1;
    low();release_q=1;
    if(v==2)setup(1,32'h40001040,3,1);
    if(v==3)fresh=1;
    tick(); // Actual acceptance (guard-only in arm 2).
    low();
    if(v==2)begin enable=1;fresh=1;end
    if(v==1)setup(1,32'h40001040,3,1);
    tick(); // Matched old Q return; cannot complete on this edge.
    if(v==1)begin
      if(!lock||irq||rq_q_committed!=64||qret_edge!=cy)$fatal(1,"Q_NOT_DEFERRED");
      low();enable=1;cv=1;cw=0;ca=Q0;cm=0;fv=1;fa=Q0;
      @(posedge clk);if(!complete||!ready||err||!cr||!fr||fab.cpu_access||fab.ce1)$fatal(1,"PREEDGE_RIGHTS");
      #1;if(!irq||lock)$fatal(1,"SUCCESS_W1C_RACE");
      low();idle();cv=0;fv=0;
      @(posedge clk);if(!crv||!ce||!frv||!fe)$fatal(1,"OLD_GUARD_AFTER_UNLOCK");
      #1;ar('h040,x);if(x!==1||!irq)$fatal(1,"Q_SUCCESS_PENDING");
      aw('h040,1,0);if(irq)$fatal(1,"Q_SUCCESS_CLEAR");
      ar('h01c,x);if((x&3)!==2||lock)$fatal(1,"Q_SUCCESS_STATUS");
    end else begin
      low();idle();repeat(3)tick();ar('h040,x);
      if(x!==2||!irq||!lock||!halt||success_edge!=-1||fresh_blocked==0)$fatal(1,"HALT_ERROR_PENDING");
      ar('h048,x);if(x!==(v==2?32'h11:32'h12))$fatal(1,"ERROR_CODE %h",x);
      ar('h04c,x);if(x!==(v==2?q_add[63]:0))$fatal(1,"ERROR_ADDR %h",x);
      ar('h050,x);if(v==2&&(x[7:0]!=8'h02||x[10:8]!=3'b111||x[23:16]!=3||x[31:24]!=8'hff))
         $fatal(1,"ERROR_OLD_INFO %h",x);
      aw('h040,2,0);if(irq||!lock||!halt)$fatal(1,"ERROR_CLEAR_LOCK");
    end
   end
   if(cs!=256||cr_ok!=256||phy_c!=256||ca_count!=(v==3?3:4)||qs!=(v==0?0:64)||
      qr_ok!=(v==0?0:v==2?63:64)||ps!=(v==0?0:1)||pr_ok!=ps||phy_p!=ps||
      qa_count!=(v==0?0:v==1?4:3)||phy_q!=qr_ok||guard_dm!=(v==2?1:0)||
      (v>0&&held_ticks<8)||(v==3&&race_edge<0)||(v==1&&success_edge!=qret_edge+1))
      $fatal(1,"FINAL_COUNTS arm=%0d c=%0d q=%0d qack=%0d cack=%0d held=%0d",v,cr_ok,qr_ok,qa_count,ca_count,held_ticks);
   $display("TOTAL %0d C=%0d Q_OK_MEM=%0d P=%0d C_ACK=%0d Q_ACK=%0d guard=%0d held=%0d old=%0d fresh=%0d",v,cr_ok,qr_ok,pr_ok,ca_count,qa_count,guard_dm,held_ticks,old_checks,fresh_blocked);
   if(v>=2)begin compare_old=0;arm=-1;reset();end
   for(int i=0;i<256;i++)cpu(0,c_add[i],0,0,c_word[i]);
   if(v>0)for(int i=0;i<64;i++)cpu(0,q_add[i],0,0,(v==2&&i==63)?G:q_word[i]);
   cpu(0,C0-4,0,0,G);cpu(0,C0+1024,0,0,G);cpu(0,Q0-4,0,0,G);cpu(0,Q0+256,0,0,G);
   cpu(0,P0,0,0,G);cpu(0,P0+4,0,0,G);
   $display("READBACK %0d signed_C=256 Q=%0d guards=6",v,(v==0?0:64));
  end
  $display("A2B_NARROW_CONTROLLER_PASS");$finish;
 end
 initial begin #350000;$fatal(1,"harness timeout");end
endmodule
