// Nominal pin-reset trial. The sole hierarchical write is powered-on image initialization.
`timescale 1ns/1ps
module tb_warm;
  bit clk;
  logic sys_rst_n=1;
  r4_soc #(.A_ONLY(1),.RETAIN_A(1),.DMA_E1(1)) dut(.clk,.sys_rst_n,.irq_gemm());
  always #6 clk=~clk;
  logic [31:0] image [0:4095];
  bit load_once;
  bit finish_after_retire;
  int edge_no,cut_edge=-1;
  bit cut_enable,cut_seen;
  int in_job,accepted_ack;
  int contender_before,dma_wait_before;
  wire contest=dut.fabric.cpu_wants_ram && dut.fabric.dma_wants_ram && dut.fabric.p0_free;
  wire old_live=dut.live && dut.a==32'h1000;
  // Absolute witness only if a prior ordinary CPU P0 contender won and waited DMA.
  wire clean_cut=old_live && accepted_ack==1 && contender_before>0 && dma_wait_before>0 &&
    dut.fabric.dma_access && !dut.fabric.wr && dut.daddr>=32'h2000 && dut.daddr<32'h2800 &&
    dut.core.state==3 && dut.core.owner.panel==1 && dut.core.ab_group &&
    (dut.core.ram_re || dut.core.response_valid);
  for(genvar g=0;g<8;g++) begin
    initial begin
      wait(load_once);
      for(int row=0;row<512;row++) dut.fabric.u_sysram.banks[g].ram.mem[row]=image[512*g+row];
    end
  end
  initial begin
    string path;
    if(!$value$plusargs("IMAGE=%s",path)) $fatal(1,"need image");
    cut_enable=$value$plusargs("CUT=%d",cut_edge);
    #1 sys_rst_n=0;
    $readmemh(path,image);
    load_once=1;
    repeat(4) @(negedge clk);
    #1 sys_rst_n=1;
    $display("RELEASE cold %0d time=%0t",edge_no,$time);
  end
  initial begin
    repeat(80000) @(posedge clk);
    $fatal(1,"finite trial timeout");
  end
  always @(posedge clk) begin
    edge_no++;
    if (!dut.rst_n) begin
      if(dut.fabric.cpu_access || dut.fabric.dma_access || dut.fabric.ce0 ||
         dut.fabric.fetch_fire || dut.launch || (dut.iv && dut.ir) || dut.ram_we || dut.ram_re ||
         dut.panel_ack || dut.complete || (edge_no>1 && (dut.fabric.p0_valid || dut.dma_debt)))
        $fatal(1,"reset debt or handshake");
      $display("RST_EDGE %0d %0d %0d",edge_no,sys_rst_n,dut.rst_sync);
      in_job=0;accepted_ack=0;contender_before=0;dma_wait_before=0;
    end else begin
      if(dut.fault || dut.halt || dut.native_err)
        $fatal(1,"non-nominal path");
      if(dut.c_err || dut.derr || dut.d_rsp_ambiguous || dut.irq)
        $fatal(1,"non-nominal buses");
      if (dut.launch) begin
        if(in_job!=0) $fatal(1,"unexpected second launch before reset");
        $display("START %0d %08x %08x %08x %0d %0d %0d",edge_no,dut.control.cfg[3],dut.control.cfg[4],
                 dut.control.cfg[5],dut.control.cfg[0],dut.control.cfg[1],dut.control.cfg[2]);
        in_job=1;
      end
      if (dut.psel && dut.pen && dut.pready) begin
        if (dut.perr) $fatal(1,"nominal MMIO error");
        $display("APB %0d %0d %03x %08x",edge_no,dut.pwrite,dut.paddr[11:0],dut.pwrite?dut.pwd:dut.prd);
      end
      // Retire old shared debt before recognizing a new accepted replacement.
      if(dut.fabric.c_rvalid && dut.fabric.c_rsp_ready)
        $display("R %0d C %0d %08x",edge_no,dut.fabric.p0_read,dut.fabric.c_rdata);
      if(dut.fabric.d_rvalid && dut.fabric.d_rsp_ready)
        $display("R %0d D %0d %08x",edge_no,dut.fabric.p0_read,dut.fabric.d_rdata);
      if(dut.fabric.ce0) begin
        if(dut.fabric.cpu_access==dut.fabric.dma_access ||
           dut.fabric.ce0!==dut.fabric.u_sysram.ce0 || dut.fabric.wr!==dut.fabric.u_sysram.we0 ||
           dut.fabric.word_index!==dut.fabric.u_sysram.addr0 ||
           dut.fabric.mask!==dut.fabric.u_sysram.wmask0 || dut.fabric.wd!==dut.fabric.u_sysram.wdata0)
          $fatal(1,"P0 physical command mismatch");
        if (dut.fabric.dma_access)
          $display("A %0d D %0d %08x %08x %x",edge_no,dut.fabric.wr,dut.daddr,dut.fabric.wd,dut.fabric.mask);
        else
          $display("A %0d C %0d %08x %08x %x",edge_no,dut.fabric.wr,dut.c_addr,dut.fabric.wd,dut.fabric.mask);
      end
      if (contest) begin
        if(!dut.fabric.ce0 || dut.c_write || dut.c_addr<32'h3c00 || dut.c_addr>=32'h3d00)
          $fatal(1,"contest not ordinary scratch");
        $display("P0 %0d %s %08x %08x",edge_no,dut.fabric.cpu_access?"C":"D",dut.c_addr,dut.daddr);
      end
      if (clean_cut)
        $display("CAND %0d %08x %0d %0d %0d %0d",edge_no,dut.daddr,
          dut.core.owner.panel,dut.core.kb,dut.core.ram_re,dut.core.response_valid);
      if (contest) begin
        contender_before++;
        if(dut.fabric.cpu_access && !dut.dready)dma_wait_before++;
      end
      if (dut.panel_ack) begin
        $display("ACK %0d %0d",edge_no,accepted_ack);
        accepted_ack++;
      end
      if (dut.complete) $display("COMP %0d %0d",edge_no,accepted_ack);
      if (finish_after_retire) begin
        if (!(dut.fabric.c_rvalid && dut.fabric.c_rsp_ready) || dut.fabric.p0_read)
          $fatal(1,"EXIT store not retired");
        if(cut_enable && !cut_seen) $fatal(1,"reset test was never cut");
        $display("FINISH %0d cut=%0d",edge_no,cut_seen);
        $finish;
      end
      finish_after_retire=dut.fabric.cpu_access && dut.c_write && dut.c_addr==32'h0ff8;
      if(cut_enable && !cut_seen && edge_no==cut_edge) begin
        if(!clean_cut) $fatal(1,"covered cut edge did not reproduce");
        fork
          begin
            #7;
            if(!dut.rst_n || !dut.fabric.p0_valid || !dut.fabric.p0_dma || !dut.fabric.p0_read ||
                  !dut.dma_debt || !dut.fabric.d_rvalid || dut.fabric.d_error)
              $fatal(1,"missing real issued P0 debt at cut");
            $display("CUT %0d %0d %0d %0d",edge_no,dut.fabric.p0_valid,
              dut.fabric.p0_dma,dut.dma_debt);
            cut_seen=1;
            sys_rst_n=0;
            repeat(4) @(posedge clk);
            @(negedge clk);
            #1 sys_rst_n=1;
            $display("RELEASE warm %0d time=%0t",edge_no,$time);
          end
        join_none
      end
    end
  end
endmodule
