`timescale 1ns/1ps
module rearm_tb;
 localparam [2:0] A=0,B=1,C=2,P=3,Q=4;
 localparam [31:0] AA='h1c00,BB='h2800,CC='h2000,PP='h3400,QQ='h3800,G='h31b00f5a;
 logic clk=0;always #6 clk=~clk;
 logic sys_rst_n=0;
 a3b1_soc #(.RQ_MMIO(1)) soc(.clk,.sys_rst_n);
 logic[31:0] seed[0:4095],final_ram[0:4095],boot_image[0:4095];
 logic[31:0] ab_addr[0:671],ab_word[0:671],c_addr[0:511],c_word[0:511],
              p_addr[0:191],p_word[0:191],q_addr[0:127],q_word[0:127];
 logic [31:0] qold[0:63];
 int rise=0,job=0,done_jobs=0,mark=0,stream_edge=0,last_native=0,native_done_edge=0,q_last=0,end_edge=0;
 int iv=0,rawd=0,quota_seen=0,cache_n=0,prev_cache=0,e1=0,held_n=0,last_inflight=0;
 int req_n[0:4],ret_n[0:4],abr=0,abt=0,ack_c=0,ack_q=0;
 int copy_ld=0,copy_sw=0,cpuc[0:2],cpuq[0:2],probes[0:2],polls[0:2],q_status[0:2],snap_p[0:2],snap_q[0:2];
 int n_setup=0,n_access=0,stage_p_nr=0,stage_q_nr=0,start_nr=0,w1c_nr=0,irq_ups=0,irq_downs=0;
 logic prior_debt=0,held=0,raw_hold=0,previous_q_ack=0;
 logic [36:0] raw_payload;
 logic [91:0] hold_payload;
 wire [91:0] payload={soc.livecore.req_kind,soc.livecore.req_epoch,soc.livecore.req_panel,soc.livecore.req_seq,
                    soc.livecore.daddr,soc.livecore.ddata,soc.livecore.dwr};
 logic [2:0] owner;
 logic [7:0] owner_epoch,owner_pan,owner_seq;
 logic [31:0] owner_addr;
 wire [31:0] pc=soc.cpu.w_ex_mem_pc;
 wire cpu_memop=soc.cpu.w_ex_mem_valid&&(soc.cpu.w_ex_mem_mem_read||soc.cpu.w_ex_mem_mem_write);
 wire [68:0] apb_bus={soc.paddr,soc.pwrite,soc.pstrb,soc.pwd};
 logic [68:0] setup_record;
 logic seen_setup=0,irq_prev=0,first_fetch=0,exit_seen=0,value_seen=0;
 logic cpu_req_model=0,cpu_old_w;
 logic[31:0] cpu_old_addr,cpu_old_pc,cpu_old_expected,c_word_hash=0,q_byte_hash=0,combined=0;
 logic[31:0] want_final;
 int jidx=0,ix=0,t=0,mj=0;
 bit watch_after_start=0;
 wire active=(job==done_jobs+1);
 function automatic logic [31:0] fold_q(input [31:0] prev,input [31:0] word0);
   logic[31:0] z;z=prev;
   for(int r=0;r<4;r++)z=z*32'd33+32'(word0[8*r+:8]);
   return z;
 endfunction
 initial begin
  $readmemh("fixture/seed.hex",seed);$readmemh("fixture/expected.hex",final_ram);
  $readmemh("fixture/ab_addr.hex",ab_addr);$readmemh("fixture/ab_word.hex",ab_word);
  $readmemh("fixture/c_addr.hex",c_addr);$readmemh("fixture/c_word.hex",c_word);
  $readmemh("fixture/p_addr.hex",p_addr);$readmemh("fixture/p_word.hex",p_word);
  $readmemh("fixture/q_addr.hex",q_addr);$readmemh("fixture/q_word.hex",q_word);
  $readmemh("fw/firmware.hex",boot_image);
  for(int i=0;i<4096;i++)soc.livecore.fab.u_sysram.mem[i]=boot_image[i];
  for(int j=1;j<=2;j++)begin cpuc[j]=0;cpuq[j]=0;probes[j]=0;polls[j]=0;q_status[j]=0;snap_p[j]=0;snap_q[j]=0;end
  repeat(5)@(negedge clk);sys_rst_n=1;
 end
 always @(posedge clk) begin
  if(!soc.rst_n)begin
   if(first_fetch||job!=0||done_jobs!=0)$fatal(1,"SECOND_RESET");
  end else begin
   rise++;
   if(!first_fetch&&soc.livecore.fab.ce1)begin
    if(soc.fa!==0)$fatal(1,"FIRST_FETCH_NOT_PC0");
    first_fetch=1;$display("E2_BOOT %08h",soc.fa);
   end
   if(soc.cpu.w_hz_trap_taken||soc.fe||soc.c_err||soc.cpu.u_csr.mstatus[3]||soc.cpu.u_csr.mie!==0||
      soc.livecore.native_err||soc.livecore.fatal_edge||soc.livecore.halt||soc.livecore.meta_bad||
      soc.livecore.dma_agu_bad||soc.livecore.dma_orphan||soc.livecore.amb||soc.livecore.derr)
      $fatal(1,"FAULT t=%0d PC=%h APB=%h trap=%b native=%b code=%h meta=%b P=%b/%b Q=%b start=%b",
       rise,pc,soc.paddr,soc.cpu.w_hz_trap_taken,soc.livecore.native_err,soc.livecore.ctl.fault_code,
       soc.livecore.meta_bad,soc.livecore.p_tag_fault,soc.livecore.p_sem_fault,soc.livecore.u_fault,soc.livecore.side_start_fault);
   if((soc.launch||soc.complete)&&soc.fv)$fatal(1,"IF_FLUSH");
   if(!soc.launch&&soc.admitted_epoch!==8'(job))$fatal(1,"EPOCH_CHANGED_OFF_LAUNCH");
   if(soc.admitted_epoch!==soc.cap_epoch)$fatal(1,"MISMATCH_CAPTURE_EPOCH");
   if(soc.irq!==irq_prev)begin
    if(soc.irq)begin
     if(soc.livecore.ctl.pending!==1||soc.lock||!soc.q_valid||soc.q_count!=64||done_jobs!=job||irq_ups+1!=job)
      $fatal(1,"PREMATURE_OR_REPEATED_IRQ");
     irq_ups++;
    end else begin
     if(soc.livecore.ctl.pending!==0||irq_downs+1!=w1c_nr)$fatal(1,"IRQ_DEASSERT_WITHOUT_W1C");
     irq_downs++;
    end
    $display("E2_IRQ %0d %0d %b %0d",rise,job,soc.irq,soc.livecore.ctl.pending);
    irq_prev=soc.irq;
   end
   if(soc.psel&&!soc.pen)begin
    if(seen_setup||!cpu_memop||soc.stage_write||soc.start_route||soc.launch)$fatal(1,"APB_SETUP_SIDE_EFFECT");
    seen_setup=1;setup_record=apb_bus;n_setup++;
    $display("E2_SETUP %0d %08h %08h %b %x %08h",rise,pc,soc.paddr,soc.pwrite,soc.pstrb,soc.pwd);
   end
   if(soc.psel&&soc.pen)begin
    if(!seen_setup||setup_record!==apb_bus||!soc.pready||soc.perr||!cpu_memop||soc.cpu_debt||
       soc.livecore.fab.cpu_access)$fatal(1,"BAD_APB_ACCESS");
    seen_setup=0;n_access++;
    if(soc.stage_write)begin
     if(soc.lock||soc.livecore.ctl.pending!=0||soc.pstrb!==15||job!=done_jobs)$fatal(1,"STAGING_AFTER_ADMISSION");
     case(soc.paddr)
      32'h4000200c:begin if(stage_p_nr!=done_jobs||soc.pwd!==PP+32'(done_jobs*256))$fatal(1,"WRONG_P_STAGE");stage_p_nr++;end
      32'h40002010:begin if(stage_q_nr!=done_jobs||soc.pwd!==QQ+32'(done_jobs*256))$fatal(1,"WRONG_Q_STAGE");stage_q_nr++;end
      default:$fatal(1,"UNEXPECTED_STAGE");
     endcase
    end
    if(soc.start_route)begin
     if(!soc.launch||soc.paddr!=32'h40002014||soc.pwd!=32'h00010001||soc.pstrb!=15)$fatal(1,"TYPED_START_NOT_LAUNCHED");
     start_nr++;
    end
    if(!soc.pwrite&&soc.paddr==32'h4000101c&&((job==1&&pc==32'h1f4)||(job==2&&pc==32'h480)))polls[job]++;
    if(!soc.pwrite&&job>0&&job==done_jobs)begin
     case(soc.paddr)
      32'h40002018:begin
       if(soc.prd!==(32'h1140|(32'(job)<<16)))$fatal(1,"BAD_Q_STATUS_READ");
       q_status[job]++;
      end
      32'h4000201c:begin if(soc.prd!==PP+32'((job-1)*256))$fatal(1,"P_SNAPSHOT_READ");snap_p[job]++;end
      32'h40002020:begin if(soc.prd!==QQ+32'((job-1)*256))$fatal(1,"Q_SNAPSHOT_READ");snap_q[job]++;end
      default:;
     endcase
    end
    if(soc.livecore.ctl.irq_ack!=0)begin
     if(soc.livecore.ctl.irq_ack!==1||soc.paddr!=32'h40001040||!soc.pwrite||soc.pwd!=1||
        soc.livecore.ctl.pending!==1||!soc.irq||!soc.q_valid||soc.lock||done_jobs!=job||
        q_status[job]==0||snap_p[job]==0||snap_q[job]==0||w1c_nr+1!=job)
        $fatal(1,"W1C_NOT_ACTUAL_OR_PREMATURE");
     w1c_nr++;
    end
    $display("E2_APB %0d %08h %08h %b %x %08h %b%b%b",rise,pc,soc.paddr,soc.pwrite,soc.pstrb,
            soc.pwrite?soc.pwd:soc.prd,soc.stage_write,soc.start_route,(soc.livecore.ctl.irq_ack!=0));
   end
   if(soc.launch)begin
    if(job!=done_jobs||job>=2||start_nr!=job+1||mark!=3*job+1||
      soc.staged_p!==PP+32'(job*256)||soc.staged_q!==QQ+32'(job*256)||!soc.vp||!soc.vq||soc.lock||
      soc.livecore.dreq||soc.livecore.drv||soc.livecore.dma_held||soc.livecore.dma_debt||
      prior_debt||held||soc.cpu_debt||soc.livecore.ctl.pending!=0||
      soc.livecore.issuer.rq_mode!==(job!=0)||soc.next_epoch!==8'(job+1))
      $fatal(1,"BAD_ADMISSION_OR_STALE_DEBT");
    if(job==1)begin
     if(copy_ld!=112||copy_sw!=112||cpuc[1]!=256||cpuq[1]!=64||w1c_nr!=1||
         !soc.q_valid||soc.cap_epoch!=1||soc.cap_q!==QQ)
       $fatal(1,"EPOCH2_MISSING_CPU_CONSUME_COPY");
     for(int i=0;i<64;i++)begin
       qold[i]=soc.livecore.fab.u_sysram.mem[(QQ>>2)+i];
       if(qold[i]!==final_ram[(QQ>>2)+i])$fatal(1,"RETAIN_Q0_AT_SECOND_START");
     end
    end
    job++;
    stream_edge=0;last_native=0;native_done_edge=0;q_last=0;end_edge=0;
    iv=0;rawd=0;quota_seen=0;cache_n=0;prev_cache=0;e1=0;held_n=0;last_inflight=0;abr=0;abt=0;ack_c=0;ack_q=0;
    raw_hold=0;previous_q_ack=0;c_word_hash=0;q_byte_hash=0;
    for(int i=0;i<5;i++)begin req_n[i]=0;ret_n[i]=0;end
    $display("E2_LAUNCH %0d %0d %08h %08h %0d",rise,job,soc.staged_p,soc.staged_q,soc.next_epoch);
   end
   if(soc.livecore.start_streams)begin
    if(!active||stream_edge!=0||!soc.livecore.rq_active||!soc.livecore.u_start_ready||
       soc.cap_epoch!==8'(job)||soc.cap_p!==PP+32'((job-1)*256)||soc.cap_q!==QQ+32'((job-1)*256)||
       soc.q_valid||soc.q_count!=0||!soc.lock)
      $fatal(1,"NATIVE_REARM_NOT_CLEAN");
    stream_edge=rise; watch_after_start=1;
    $display("E2_START %0d %0d %0d %b",rise,job,soc.cap_epoch,soc.livecore.u_start_ready);
   end
   if(soc.livecore.fab.cpu_access&&soc.livecore.fab.dma_access ||
      soc.livecore.fab.ce0!==(soc.livecore.fab.cpu_access||soc.livecore.fab.dma_access) ||
      soc.livecore.dma_held&&soc.livecore.dma_debt || prior_debt!==soc.livecore.dma_debt || prior_debt!==soc.livecore.drv)
      $fatal(1,"ONE_P0_OLD_DEBT");
   if(held&&(!soc.livecore.dreq||payload!==hold_payload))$fatal(1,"HELD_CHANGES");
   if(!(active&&stream_edge!=0&&rise>stream_edge) &&
      (soc.livecore.dreq||soc.livecore.drv||soc.livecore.fab.dma_access||
       soc.livecore.infire||soc.livecore.outfire||soc.livecore.panel_ack||soc.livecore.rq_q_ack))
     $fatal(1,"TRAFFIC_OUTSIDE_NATIVE_JOB");
   if(active&&stream_edge!=0&&rise>stream_edge)begin
    if(!soc.lock||soc.cap_epoch!==8'(job)||soc.admitted_epoch!==8'(job)||soc.q_valid)
      $fatal(1,"UNLOCK_BEFORE_JOIN");
    jidx=job-1;
    if(raw_hold&&(!soc.livecore.raw_v||{soc.livecore.olast,soc.livecore.okeep,soc.livecore.raw_data}!==raw_payload))
      $fatal(1,"C_FIFO_STALL_CHANGED");
    raw_hold=soc.livecore.raw_v&&!soc.livecore.raw_ready;
    raw_payload={soc.livecore.olast,soc.livecore.okeep,soc.livecore.raw_data};
    if(int'(soc.livecore.p_panel)!=prev_cache)begin
      if(!previous_q_ack||int'(soc.livecore.p_panel)!=prev_cache+1||soc.livecore.p_fill!=0)
        $fatal(1,"CACHE_ADVANCE_BEFORE_ACK");
      cache_n++;
      $display("E2_CACHE %0d %0d %0d %0d",rise,job,soc.livecore.p_panel,soc.q_count);
    end
    prev_cache=int'(soc.livecore.p_panel);
    previous_q_ack=soc.livecore.rq_q_ack;
    if(soc.livecore.infire)begin
      ix=jidx*336+iv;
      if(iv>=336||soc.livecore.ikeep!==15||soc.livecore.ilast!==(iv==335)||
         soc.livecore.idata!==ab_word[ix]||soc.livecore.reader_b!==(ab_addr[ix]>=BB))
       $fatal(1,"IV_WRONG job=%0d seq=%0d got=%h want=%h",job,iv,soc.livecore.idata,ab_word[ix]);
      $display("E2_IV %0d %0d %0d %08h %b %x",rise,job,iv,soc.livecore.idata,soc.livecore.ilast,soc.livecore.ikeep);
      iv++;
    end
    if(soc.livecore.quota!=0)begin
      if(!soc.livecore.infire||!soc.livecore.reader_b||soc.livecore.quota!=64||quota_seen>=256)$fatal(1,"QUOTA");
      quota_seen+=64;
      $display("E2_QUOTA %0d %0d %0d",rise,job,quota_seen);
    end
    if(soc.livecore.outfire!==(soc.livecore.raw_v&&soc.livecore.raw_ready)||
       soc.livecore.outfire!==(soc.livecore.q_v&&soc.livecore.q_ready))
      $fatal(1,"NONATOMIC_FORK");
    if(soc.livecore.outfire)begin
      if(rawd>=256||rawd>=quota_seen||soc.livecore.raw_data!==c_word[jidx*256+rawd]||soc.livecore.okeep!==15||
         soc.livecore.olast!==(rawd==255)||!soc.livecore.cache_ready||soc.livecore.p_panel!==3'(rawd/64))
        $fatal(1,"NATIVE_C %0d %0d",job,rawd);
      $display("E2_C %0d %0d %0d %08h %b",rise,job,rawd,soc.livecore.raw_data,soc.livecore.olast);
      rawd++;
      if(soc.livecore.olast)last_native=rise;
    end
    if(soc.livecore.native_done)begin
     if(native_done_edge!=0||last_native==0||rise!=last_native+1||rawd!=256||!soc.livecore.reader_end)$fatal(1,"NATIVE_DONE");
     native_done_edge=rise;
     $display("E2_NATIVE_DONE %0d %0d",rise,job);
    end
    if(soc.livecore.panel_ack&&soc.livecore.rq_q_ack)$fatal(1,"C_Q_ACK_COLLISION");
    if(soc.q_count==63&&((prior_debt&&owner==Q)||(soc.livecore.dreq&&soc.livecore.req_kind==Q)))begin
     if(soc.complete||soc.livecore.ctl.pending!=0||!soc.lock||soc.q_valid)$fatal(1,"Q_LAST_STILL_LOCKED");
     last_inflight++;
    end
    if(prior_debt)begin
      if(!soc.livecore.dma_diag_valid||!soc.livecore.dma_diag_accepted||soc.livecore.dma_diag_addr!==owner_addr||
         {soc.livecore.rq_ret_kind,soc.livecore.rq_ret_epoch,soc.livecore.rq_ret_panel,soc.livecore.rq_ret_seq,soc.livecore.rq_ret_addr}
           !=={owner,owner_epoch,owner_pan,owner_seq,owner_addr}||owner_epoch!==8'(job))
        $fatal(1,"OLD_OWNER_MISMATCH");
      if(soc.livecore.panel_ack!==(owner==C&&owner_seq==63)||soc.livecore.rq_q_ack!==(owner==Q&&owner_seq==15))
        $fatal(1,"WRONG_ACK_KIND");
      case(owner)
       A,B:begin
         ix=jidx*336+abt;
         if(abt>=336||owner_addr!==ab_addr[ix]||soc.livecore.drdata!==ab_word[ix]||!soc.livecore.rd_ok)
           $fatal(1,"AB_RET");
         abt++;
       end
       C:if(owner_addr!==c_addr[jidx*256+ret_n[C]]||!soc.livecore.wr_ok||soc.livecore.drdata!==0)$fatal(1,"C_RET");
       P:begin
         ix=jidx*96+ret_n[P];
         if(owner_addr!==p_addr[ix]||soc.livecore.drdata!==p_word[ix])$fatal(1,"P_RET");
       end
       Q:begin
         ix=jidx*64+ret_n[Q];
         if(owner_addr!==q_addr[ix]||soc.livecore.drdata!==0)$fatal(1,"Q_RET");
         if(ret_n[Q]==63)begin
          if(!soc.livecore.rq_q_ack||soc.complete||soc.q_count!=63||native_done_edge==0||native_done_edge>=rise)
            $fatal(1,"FINAL_Q_NOT_OLD_OR_EARLY");
          q_last=rise;
         end
       end
       default:$fatal(1,"OLD_KIND_RANGE");
      endcase
      ret_n[owner]++;
      if(soc.livecore.panel_ack)ack_c++;
      if(soc.livecore.rq_q_ack)ack_q++;
      $display("E2_RET %0d %0d %0d %0d %0d %0d %08h %08h %b%b",rise,job,owner,owner_epoch,owner_pan,owner_seq,
         owner_addr,soc.livecore.drdata,soc.livecore.panel_ack,soc.livecore.rq_q_ack);
    end
    if(prior_debt&&soc.livecore.dreq&&soc.livecore.dready)e1++;
    if(soc.livecore.dreq&&!soc.livecore.dready&&soc.livecore.fab.cpu_access&&soc.c_addr==32'h3ffc)held_n++;
    if(soc.complete)begin
     if(q_last==0||rise<=q_last||native_done_edge==0||soc.q_count!=64||!soc.livecore.rq_peer_ready||
       !soc.livecore.ctl.done_seen||!soc.livecore.reader_end||soc.livecore.committed!=4||
       soc.livecore.slot_full||soc.livecore.core_busy||soc.irq||soc.livecore.dreq||soc.livecore.drv||
       soc.livecore.dma_held||soc.livecore.dma_debt||soc.livecore.p_pending||soc.livecore.q_pending)
        $fatal(1,"COMPLETE_WITHOUT_QUIET_JOIN");
     if(iv!=336||rawd!=256||quota_seen!=256||cache_n!=4||last_inflight<1||
        ack_c!=4||ack_q!=4||abr!=336||abt!=336||
        req_n[A]!=112||req_n[B]!=224||req_n[C]!=256||req_n[P]!=96||req_n[Q]!=64||
        ret_n[A]!=112||ret_n[B]!=224||ret_n[C]!=256||ret_n[P]!=96||ret_n[Q]!=64)
       $fatal(1,"JOB_ROLE_TOTALS job=%0d",job);
     for(int i=0;i<256;i++)begin
      if(soc.livecore.fab.u_sysram.mem[c_addr[jidx*256+i][13:2]]!==c_word[jidx*256+i])$fatal(1,"C_PHYSICAL");
     end
     for(int i=0;i<64;i++)begin
      if(soc.livecore.fab.u_sysram.mem[q_addr[jidx*64+i][13:2]]!==q_word[jidx*64+i])$fatal(1,"Q_PHYSICAL");
      if(job==2&&soc.livecore.fab.u_sysram.mem[(QQ>>2)+i]!==qold[i])$fatal(1,"Q0_STALE_OR_OVERWRITTEN");
     end
     end_edge=rise;done_jobs++;
     $display("E2_DONE %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
        rise,job,q_last,native_done_edge,iv,rawd,req_n[A],req_n[B],req_n[C],req_n[P],req_n[Q],e1,held_n);
    end
    if(soc.livecore.dreq&&soc.livecore.dready)begin
     owner=soc.livecore.req_kind;owner_epoch=soc.livecore.req_epoch;owner_pan=soc.livecore.req_panel;
     owner_seq=soc.livecore.req_seq;owner_addr=soc.livecore.daddr;
     if(!soc.livecore.fab.dma_access||soc.livecore.fab.word_index!==owner_addr[13:2]||
        soc.livecore.fab.wr!==soc.livecore.dwr||soc.livecore.fab.wd!==soc.livecore.ddata||
        soc.livecore.fab.mask!==soc.livecore.mask||owner_epoch!==8'(job)||
        soc.livecore.dwr!==(owner==C||owner==Q)||soc.livecore.mask!==(soc.livecore.dwr?4'hf:4'h0))
       $fatal(1,"PHYSICAL_TAG_OR_MASK");
     case(owner)
      A,B:begin
       ix=jidx*336+abr;
       if(abr>=336||owner_addr!==ab_addr[ix]||soc.livecore.ddata!==0||owner!==(owner_addr>=BB?B:A)
          ||owner_seq!==8'(req_n[owner])||owner_pan!==8'((req_n[owner]/56)*(owner==A?2:1)))
        $fatal(1,"AB_REQ");
       abr++;
      end
      C:begin
       t=req_n[C];ix=jidx*256+t;
       if(t>=256||owner_addr!==c_addr[ix]||soc.livecore.ddata!==c_word[ix]||owner_pan!==8'(t/64)||owner_seq!==8'(t%64))
        $fatal(1,"C_REQ");
      end
      P:begin
       t=req_n[P];ix=jidx*96+t;
       if(t>=96||owner_addr!==p_addr[ix]||soc.livecore.ddata!==0||owner_pan!==8'(t/24)||owner_seq!==8'(t%24))
        $fatal(1,"P_REQ");
      end
      Q:begin
       t=req_n[Q];ix=jidx*64+t;
       if(t>=64||owner_addr!==q_addr[ix]||soc.livecore.ddata!==q_word[ix]||owner_pan!==8'(t/16)||owner_seq!==8'(t%16))
        $fatal(1,"Q_REQ");
      end
      default:$fatal(1,"REQ_ROLE");
     endcase
     req_n[owner]++;
     $display("E2_REQ %0d %0d %0d %0d %0d %0d %08h %08h %x",
       rise,job,owner,owner_epoch,owner_pan,owner_seq,owner_addr,soc.livecore.ddata,soc.livecore.mask);
    end
   end
   prior_debt=soc.livecore.dreq&&soc.livecore.dready;
   held=soc.livecore.dreq&&!soc.livecore.dready;hold_payload=payload;
   if(soc.c_rv)begin
    if(!cpu_req_model||!cpu_memop||pc!==cpu_old_pc||soc.c_err)$fatal(1,"CPU_OWN_RESPONSE");
    if(!cpu_old_w)begin
     if(soc.c_rd!==cpu_old_expected||!soc.cpu.w_wb_we||soc.cpu.w_wb_data!==cpu_old_expected)
       $fatal(1,"CPU_READ_RETIRE %0d addr=%h data=%h expect=%h",job,cpu_old_addr,soc.c_rd,cpu_old_expected);
     if(cpu_old_addr>=CC&&cpu_old_addr<CC+1024)begin cpuc[job]++;c_word_hash=c_word_hash*32'd33+soc.c_rd;end
     if(job>0&&cpu_old_addr>=QQ+32'((job-1)*256)&&cpu_old_addr<QQ+32'(job*256))begin
       cpuq[job]++;q_byte_hash=fold_q(q_byte_hash,soc.c_rd);combined=fold_q(combined,soc.c_rd);
     end
    end
    $display("E2_CPU_RET %0d %08h %08h %b %08h",rise,cpu_old_pc,cpu_old_addr,cpu_old_w,soc.c_rd);
    cpu_req_model=0;
    if(exit_seen)begin
     if(job!=2||done_jobs!=2||mark!=6||start_nr!=2||w1c_nr!=2||stage_p_nr!=2||stage_q_nr!=2||
        irq_ups!=2||irq_downs!=2||soc.irq||soc.lock||!soc.q_valid||soc.q_count!=64||soc.cap_epoch!=2||
        soc.livecore.ctl.pending!=0||soc.livecore.fab.dma_access||n_setup!=n_access||seen_setup||
        !value_seen||combined!==32'h6b9aeec7||!first_fetch||copy_ld!=112||copy_sw!=112||
        cpuc[1]!=256||cpuc[2]!=256||cpuq[1]!=64||cpuq[2]!=64||probes[1]==0||probes[2]==0||
        polls[1]!=probes[1]+1||polls[2]!=probes[2]+1)
      $fatal(1,"END_ACCOUNTING");
     for(int x=0;x<4096;x++)begin
      want_final=(x<1024)?boot_image[x]:final_ram[x];
      case(x)
       (32'hf90>>2):want_final=6;
       (32'hff8>>2):want_final=0;
       (32'hffc>>2):want_final=32'h6b9aeec7;
       default:;
      endcase
      if(soc.livecore.fab.u_sysram.mem[x]!==want_final)
        $fatal(1,"FINAL_RAM %h actual=%h want=%h",x*4,soc.livecore.fab.u_sysram.mem[x],want_final);
      $display("E2_RAM %08h %08h",x*4,soc.livecore.fab.u_sysram.mem[x]);
     end
     $display("A3B2_REARM_PASS jobs=2 starts=%0d W1C=%0d APB=%0d C_CPU=%0d Q_CPU=%0d probes=%0d/%0d copy=%0d/%0d Q=%08h",
            start_nr,w1c_nr,n_access,cpuc[1]+cpuc[2],cpuq[1]+cpuq[2],probes[1],probes[2],copy_ld,copy_sw,combined);
     $finish;
    end
   end
   if(soc.c_valid&&soc.c_ready)begin
    if(!soc.livecore.fab.cpu_access||cpu_req_model||!cpu_memop||(soc.psel&&soc.pen))
      $fatal(1,"CPU_NOT_ACTUAL_P0");
    cpu_req_model=1;cpu_old_addr=soc.c_addr;cpu_old_pc=pc;cpu_old_w=soc.c_write;
    if(soc.c_write)begin
      if(soc.c_strb!==15)$fatal(1,"CPU_STORE_STROBE");
      if(soc.c_addr==32'hf90)begin
       if(soc.c_wd!==32'(mark+1)||mark>=6)$fatal(1,"MARKER_SEQUENCE");
       mj=mark/3+1;
       case(mark%3)
        0:if(job!=mj-1||done_jobs!=mj-1||stage_p_nr!=mj||stage_q_nr!=mj||
             (mj==2&&(copy_ld!=112||copy_sw!=112||w1c_nr!=1||
                     cpuc[1]!=256||cpuq[1]!=64||combined!==32'h163a4a2f)))
              $fatal(1,"MARKER_START_BEFORE_CQ0_OR_STAGING");
        1:if(job!=mj||done_jobs!=mj||w1c_nr!=mj||soc.lock||!soc.q_valid||soc.livecore.ctl.pending!=0)
              $fatal(1,"MARKER_READ_BEFORE_W1C");
        2:begin
           if(job!=mj||done_jobs!=mj||cpuc[mj]!=256||cpuq[mj]!=64||
             c_word_hash!==(mj==1?32'hd2ea32fd:32'h4dad1d0a)||
             q_byte_hash!==(mj==1?32'h163a4a2f:32'h0bf8c498))$fatal(1,"CPU_READBACK_HASH");
           $display("E2_HASH %0d %0d %08h %08h %08h",rise,mj,c_word_hash,q_byte_hash,combined);
        end
        default:$fatal(1,"MARKER_KIND");
       endcase
       mark++;
      end else if(soc.c_addr>=AA&&soc.c_addr<AA+448)begin
       if(job!=1||done_jobs!=1||mark!=3||copy_sw>=112||copy_ld!=copy_sw+1||pc!=32'h3d0||
          soc.c_addr!==AA+32'(4*copy_sw)||soc.c_wd!==seed[(32'h3000>>2)+copy_sw])
           $fatal(1,"A2_COPY_STORE");
       copy_sw++;
      end else if(soc.c_addr==32'hffc)begin
       if(mark!=6||value_seen||pc!=32'h654||soc.c_wd!==32'h6b9aeec7)$fatal(1,"EXIT_VALUE");
       value_seen=1;
      end else if(soc.c_addr==32'hff8)begin
       if(mark!=6||exit_seen||!value_seen||pc!=32'h658||soc.c_wd!==0)$fatal(1,"CPU_NONZERO_EXIT");
       exit_seen=1;
      end else $fatal(1,"UNEXPECTED_CPU_WRITE %h",soc.c_addr);
    end else begin
      if(soc.c_strb!==0)$fatal(1,"CPU_READ_STROBE");
      if(soc.c_addr==32'h3ffc)begin
       if(job==0||job!=done_jobs+1||mark!=3*(job-1)+1||pc!==(job==1?32'h20c:32'h498))
         $fatal(1,"GUARD_PROBE_ROLE");
       probes[job]++;cpu_old_expected=G;
      end else if(soc.c_addr>=32'h3000&&soc.c_addr<32'h31c0)begin
       if(job!=1||done_jobs!=1||mark!=3||copy_ld>=112||copy_ld!=copy_sw||
          pc!=32'h3cc||soc.c_addr!==32'h3000+32'(4*copy_ld))$fatal(1,"A2_COPY_LOAD");
       cpu_old_expected=seed[(32'h3000>>2)+copy_ld];copy_ld++;
      end else if(soc.c_addr>=CC&&soc.c_addr<CC+1024) begin
       if(job==0||job!=done_jobs||mark!=3*(job-1)+2||soc.lock||!soc.q_valid||
          cpuc[job]>=256||soc.c_addr!==CC+32'(4*cpuc[job])||pc!==(job==1?32'h2dc:32'h568))
          $fatal(1,"C_CPU_READ_NOT_ORDERED_AFTER_W1C");
       for(int k=0;k<256;k++)if(c_addr[(job-1)*256+k]==soc.c_addr)cpu_old_expected=c_word[(job-1)*256+k];
      end else if(soc.c_addr>=QQ&&soc.c_addr<QQ+512) begin
       if(job==0||job!=done_jobs||mark!=3*(job-1)+2||soc.lock||!soc.q_valid||cpuc[job]!=256||
          cpuq[job]>=64||soc.c_addr!==QQ+32'(256*(job-1)+4*cpuq[job])||pc!==(job==1?32'h318:32'h5a4))
          $fatal(1,"Q_CPU_READ_NOT_ORDERED_AFTER_W1C");
       cpu_old_expected=final_ram[soc.c_addr[13:2]];
      end else $fatal(1,"UNEXPECTED_CPU_READ %h",soc.c_addr);
    end
    $display("E2_CPU %0d %08h %08h %b %x %08h",rise,pc,soc.c_addr,soc.c_write,soc.c_strb,soc.c_wd);
   end
   if(watch_after_start)begin
    #1;
    if(!soc.livecore.u_active||soc.livecore.u_busy||soc.livecore.u_out_v||soc.livecore.u_bad||
       soc.livecore.mini.epoch_q!==8'(job)||soc.livecore.p_pending||soc.livecore.q_pending||
       soc.livecore.raw_n!=0||soc.livecore.c_ret_n!=0||soc.livecore.p_ret_n!=0||
       soc.livecore.p_panel!=0||soc.livecore.p_fill!=0||
       soc.livecore.writer.slot_full||soc.livecore.writer.pending||
       soc.livecore.a_req_n!=0||soc.livecore.b_req_n!=0)
      $fatal(1,"STALE_STATE_AFTER_REAL_REARM");
    watch_after_start=0;
   end
  end
 end
 initial begin #1300000;$fatal(1,"BOUNDED_TWO_JOB_WATCHDOG");end
endmodule
