`timescale 1ns/1ps
// Isolated test aperture. Never used by product filelists.
module capsule #(parameter bit RQ_MMIO=0)(input logic clk,sys_rst_n, output bit finished);
 (* async_reg="true" *) logic rst_sync,rst_n;
 always_ff @(posedge clk or negedge sys_rst_n)
  if(!sys_rst_n)begin rst_sync<=0;rst_n<=0;end
  else begin rst_sync<=1;rst_n<=rst_sync;end
 wire fv,fr,frv,fe,c_valid,c_ready,c_write,c_rv,c_err,cpu_debt;
 wire [31:0] fa,frdata,c_addr,c_wd,c_rd;
 wire [3:0] c_strb;
 wire psel,pen,pwrite,pready,perr,irq,reg_ready,reg_err;
 wire [31:0] paddr,pwd,prd,reg_data;
 wire [3:0] pstrb;
 wire [15:0] m,n,k;
 wire [31:0] a,b,c,end_a,end_b,end_c;
 wire cmd,live,lock,halt,launch,complete,fatal_edge;
 wire rq_active,rq_q_ack;
 wire [31:0] cap_p,cap_p_end,cap_q,cap_q_end;
 wire [7:0] cap_epoch;
 wire [6:0] q_count;
 logic [31:0] staged_p,staged_q;
 logic vp,vq;
 wire old_dev=paddr[31:12]==20'h40001;
 wire rq_dev=RQ_MMIO && paddr[31:12]==20'h40002;
 wire access_edge=rst_n&&psel&&pen;
 wire [11:0] offset=paddr[11:0];
 // CPU bridge always drives prealigned PADDR. This wrapper adds no bus read-size.
 wire aligned=paddr[1:0]==0;
 wire legal_stage_offset=offset==12'h00c||offset==12'h010;
 wire stage_policy=!lock&&ctl.pending==0;
 wire stage_cand=rq_dev&&aligned&&pwrite&&pstrb==15&&legal_stage_offset&&stage_policy;
 wire start_cand=rq_dev&&aligned&&pwrite&&pstrb==15&&offset==12'h014&&
      pwd==32'h00010001&&vp&&vq&&stage_policy;
 wire stage_write=stage_cand&&access_edge;
 wire start_route=start_cand&&access_edge;
 wire r_read= rq_dev&&aligned&&!pwrite&&pstrb==0&&
      (offset==0||offset==4||offset==8||offset==12'h00c||offset==12'h010||
       offset==12'h018||offset==12'h01c||offset==12'h020);
 reg [31:0] rdata;
 always @* begin
   rdata=0;
   if(r_read)case(offset)
    12'h000:rdata=32'h52415751;
    12'h004:rdata=32'h00010000;
    12'h008:rdata=32'h0000000f;
    12'h00c:rdata=staged_p;
    12'h010:rdata=staged_q;
    12'h018:rdata={8'd0,cap_epoch,3'd0,rq_active,vq,vp,halt,1'b0,lock,q_count};
    12'h01c:rdata=cap_p;
    12'h020:rdata=cap_q;
    default:;
   endcase
 end
 assign pready=(old_dev||start_cand)?reg_ready:rst_n;
 assign perr=(old_dev||start_cand)?reg_err:access_edge&&!(r_read||stage_cand);
 assign prd=old_dev?reg_data:rdata;
 wire rq_hit=access_edge&&(start_cand||r_read||stage_cand);
 always_ff @(posedge clk or negedge rst_n) begin
   if(!rst_n)begin staged_p<=0;staged_q<=0;vp<=0;vq<=0;end
   else begin
     if(stage_write)begin
       if(offset==12'h00c)begin staged_p<=pwd;vp<=1;end
       if(offset==12'h010)begin staged_q<=pwd;vq<=1;end
     end
     if(launch)begin vp<=0;vq<=0;end
   end
 end
 riscv_core_top cpu(
   .i_clk(clk),.i_rst_n(rst_n),.i_ext_irq(irq),.i_timer_irq(1'b0),
   .fetch_req_valid(fv),.fetch_req_addr(fa),.fetch_req_ready(fr),.fetch_rsp_valid(frv),.fetch_rsp_error(fe),
   .fetch_rsp_data(frdata),.fetch_perm_change(launch||complete),.cpu_mem_debt(cpu_debt),
   .cpu_valid(c_valid),.cpu_ready(c_ready),.cpu_write(c_write),.cpu_addr(c_addr),.cpu_wdata(c_wd),
   .cpu_wstrb(c_strb),.cpu_rsp_valid(c_rv),.cpu_rsp_error(c_err),.cpu_rdata(c_rd),
   .o_apb_paddr(paddr),.o_apb_pwrite(pwrite),.o_apb_pstrb(pstrb),.o_apb_psel(psel),.o_apb_penable(pen),.o_apb_pwdata(pwd),
   .i_apb_prdata(prd),.i_apb_pready(pready),.i_apb_pslverr(perr)
 );
 // The precise A2b controller, unmodified. Route an attempted research START
 // into its existing START with existing sideband. No real job is allowed.
 r4_control_a2b #(.EXPERIMENT(1)) ctl(
   .clk,.rst_n,.sel(psel&&(old_dev||start_cand)),.enable(pen),.wr(pwrite),
   .addr(old_dev?offset:12'h018),.wd(old_dev?pwd:32'd1),.strb(pstrb),
   .rd(reg_data),.ready(reg_ready),.err(reg_err),.irq,.m,.n,.k,
   .a,.b,.c,.end_a,.end_b,.end_c,.cmd,.live,.lock,.halt,.launch,.complete,.fatal_edge,
   .cmd_ready(1'b1),.core_busy(1'b0),.native_done(1'b0),.native_err(1'b0),.native_code(4'd0),
   .quiet(1'b1),.cpu_debt,.slot_full(1'b0),.reader_end(1'b0),.reader_b(1'b0),.in_panel(8'd0),.in_chunk(8'd0),
   .infire(1'b0),.outfire(1'b0),.olast(1'b0),.in_stall(1'b0),.out_stall(1'b0),.ikeep(4'd0),.okeep(4'd0),
   .dreq(1'b0),.dready(1'b0),.dwr(1'b0),.drv(1'b0),.data_fault(1'b0),.fault_write(1'b0),.fault_addr(32'd0),
   .meta_bad(1'b0),.last_ack(1'b0),.panel_ack(1'b0),.committed(5'd0),
   .dma_held(1'b0),.dma_debt(1'b0),.dma_quiet_next(1'b1),.dma_orphan(1'b0),.dma_agu_bad(1'b0),
   .dma_diag_valid(1'b0),.dma_diag_write(1'b0),.dma_diag_accepted(1'b0),.dma_diag_addr(32'd0),
   .dma_diag_panel(8'hff),.dma_diag_chunk(8'hff),.stream_panel(8'hff),
   .native_tag_valid(1'b0),.native_panel(8'hff),.native_chunk(8'hff),
   .rq_requested(start_cand),.rq_p_i(staged_p),.rq_q_i(staged_q),.rq_epoch_i(8'd1),
   .rq_peer_ready(1'b0),.rq_ret_kind(3'd0),.rq_ret_epoch(8'd0),.rq_ret_panel(8'd0),
   .rq_ret_seq(8'd0),.rq_ret_addr(32'd0),.rq_active,.rq_p(cap_p),.rq_p_end(cap_p_end),
   .rq_q(cap_q),.rq_q_end(cap_q_end),.rq_epoch(cap_epoch),.rq_q_committed(q_count),.rq_q_ack
 );
 r4_fabric #(.DMA_E1(1)) fab(
  .clk,.rst_n,.lock,.base_a(a),.end_a,.base_b(b),.end_b,.base_c(c),.end_c,
  .fetch_req_valid(fv),.fetch_req_addr(fa),.fetch_req_ready(fr),
  .fetch_rsp_valid(frv),.fetch_rsp_error(fe),.fetch_rsp_data(frdata),
  .c_valid,.c_write,.c_addr,.c_wdata(c_wd),.c_strb,.c_ready,.c_rvalid(c_rv),
  .c_error(c_err),.c_rdata(c_rd),.c_rsp_ready(rst_n),
  .d_valid(1'b0),.d_write(1'b0),.d_addr(32'd0),.d_wdata(32'd0),.d_strb(4'd0),
  .d_ready(),.d_rvalid(),.d_error(),.d_rsp_ambiguous(),.d_rdata(),.d_rsp_ready(rst_n)
 );
 initial $readmemh("firmware.hex",fab.u_sysram.mem);
 wire mempc=cpu.w_ex_mem_valid&&(cpu.w_ex_mem_mem_read||cpu.w_ex_mem_mem_write);
 wire [31:0] pc=cpu.w_ex_mem_pc;
 wire [68:0] payload={paddr,pwrite,pstrb,pwd};
 bit setup_seen,req_seen,first_cpu_fetch,exit_accepted,check_trap,irq_prev;
 logic [68:0] setup_bits;
 logic [31:0] trap_pc;
 int ticks, n_setup,n_access,n_irq_rise,n_irq_fall,n_p0,n_trap,n_wb,n_stage,n_reject,n_route,n_ack;
 always @(posedge clk)begin
  if(rst_n&&!finished) begin
   ticks++;if(ticks>50000)$fatal(1,"bounded firmware watchdog");
   if(launch||cmd||live||lock||halt||fatal_edge||complete||rq_active||rq_q_ack||q_count!=0||
      {cap_p,cap_p_end,cap_q,cap_q_end,cap_epoch}!==0||fab.dma_access||fe)
    $fatal(1,"forbidden datapath or launch activity");
   if(!first_cpu_fetch&&fab.ce1)begin
    if(fa!=0)$fatal(1,"boot starts outside PC0");
    first_cpu_fetch=1;
    $display("BOOT %0d pc0=%08h",RQ_MMIO,fa);
   end
   if(check_trap)begin
    if(cpu.u_csr.mepc!==trap_pc)$fatal(1,"wrong CSR mepc");
    $display("TRAP %08h %08h %08h",cpu.u_csr.mepc,cpu.u_csr.mcause,cpu.u_csr.mtval);
    check_trap=0;
   end
   if(cpu.w_hz_trap_taken)begin
    if(!mempc||!cpu.w_csr_exc_req||cpu.w_wb_we||c_valid||fab.cpu_access)
       $fatal(1,"trap missing or collateral P0/WB");
    trap_pc=pc; check_trap=1;n_trap++;
   end
   if(irq!=irq_prev)begin
    if(!RQ_MMIO||(irq&&ctl.pending!=2)||(!irq&&ctl.pending!=0))$fatal(1,"IRQ pending mismatch");
    if(irq)n_irq_rise++;else n_irq_fall++;
    $display("IRQ %0d %0d",irq,ctl.pending);
    irq_prev=irq;
   end
   if(psel&&!pen)begin
    if(setup_seen||!mempc||cpu.w_hz_trap_taken||stage_write||start_route||ctl.config_reject)
      $fatal(1,"APB SETUP side effect");
    setup_seen=1;setup_bits=payload;n_setup++;
    $display("SETUP %08h %08h %0d %x %08h",pc,paddr,pwrite,pstrb,pwd);
   end
   if(psel&&pen)begin
    if(!setup_seen||setup_bits!==payload||!pready||!mempc||c_valid||fab.cpu_access||cpu_debt||
       (perr!==cpu.w_apb_bus_error))$fatal(1,"APB ACCESS owner/ready");
    if(rq_hit&&!RQ_MMIO)$fatal(1,"disabled target hit");
    if(perr&&!cpu.w_hz_trap_taken)$fatal(1,"APB error was not a CPU fault");
    if(stage_write)begin if(perr)$fatal(1,"invalid write mutated stage");n_stage++;end
    if(start_route)n_route++;
    if(ctl.config_reject)begin
     if(!start_route||!perr||staged_p!=staged_q||!vp||!vq||ctl.pending!=0)
      $fatal(1,"incorrect reject origin");
     n_reject++;
    end
    if(ctl.irq_ack!=0)begin
     if(!old_dev||paddr!=32'h40001040||perr||!pwrite||pwd!=2||ctl.pending!=2)
      $fatal(1,"unqualified W1C ACK");
     n_ack++;
    end
    n_access++;setup_seen=0;
    $display("APB %08h %08h %0d %x %08h %0d %0d %0d %0d",pc,paddr,pwrite,pstrb,pwrite?pwd:prd,perr,rq_hit,stage_write,ctl.config_reject);
   end
   if(cpu.w_wb_we&&cpu.w_ex_mem_mem_read&&cpu.w_wb_rd_addr==10) begin
    if(!mempc||perr||!psel||!pen||!pready)$fatal(1,"load WB without accepted APB");
    n_wb++;
    $display("WB %08h %08h",pc,cpu.w_wb_data);
   end
   if(c_rv)begin
    if(!req_seen||c_err)$fatal(1,"mailbox P0 return ownership");
    req_seen=0;
    if(exit_accepted)begin
     if(fab.u_sysram.mem[1023] != (RQ_MMIO?32'h1aa38160:32'h0ff07216) || fab.u_sysram.mem[1022] != 0 ||
        !first_cpu_fetch||ctl.pending!=0||irq||check_trap||setup_seen||n_setup!=n_access||n_p0!=2||
        n_stage!=(RQ_MMIO?2:0)||n_reject!=RQ_MMIO||n_route!=RQ_MMIO||n_ack!=RQ_MMIO||
        n_irq_rise!=RQ_MMIO||n_irq_fall!=RQ_MMIO) $fatal(1,"end invariants");
     $display("PASS %0d %0d %0d %0d %0d %0d %0d %0d %08h",RQ_MMIO,n_setup,n_access,n_wb,n_trap,n_p0,n_reject,n_ack,fab.u_sysram.mem[1023]);
     finished<=1;
    end
   end
   if(fab.cpu_access)begin
    if(req_seen||!mempc||!c_write||c_strb!=15||!(c_addr==32'hffc||c_addr==32'hff8)||n_p0>=2)
      $fatal(1,"P0 side effect outside exit/value");
    if(c_addr==32'hff8&&c_wd!=0)$fatal(1,"capsule failed, PC=%h data=%h",pc,c_wd);
    if(c_addr==32'hff8)exit_accepted=1;
    req_seen=1;n_p0++;
    $display("P0 %08h %08h %08h",pc,c_addr,c_wd);
   end
  end
 end
endmodule

module tb;
 logic use_on=0,sys_rst_n=0,clk=0;
 always #6 clk=~clk;
 wire done_on,done_off;
 capsule #(.RQ_MMIO(0)) off(.clk,.sys_rst_n(sys_rst_n&&!use_on),.finished(done_off));
 capsule #(.RQ_MMIO(1)) on (.clk,.sys_rst_n(sys_rst_n&& use_on),.finished(done_on));
 string arm;
 initial begin
   if(!$value$plusargs("arm=%s",arm)||(arm!="on"&&arm!="off"))$fatal(1,"one named arm per boot");
   use_on=(arm=="on");
   repeat(5)@(negedge clk);
   sys_rst_n=1;
   wait(done_on||done_off);
   if(done_on!=use_on||done_off==use_on)$fatal(1,"two or wrong cores ran");
   $finish;
 end
 initial begin #800000;$fatal(1,"simulation cap");end
endmodule
