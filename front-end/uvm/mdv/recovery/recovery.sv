`timescale 1ns/1ps
`include "uvm_macros.svh"

interface warm_bus(input bit clk);
  bit warm, reset, check_mem, deny, resp_error, meta, bad_complete, bad_replay, bad_response;
  wire rst, launch, lock, fatal, complete, ack, final_ack, native_done, irq, isr;
  wire [15:0] m,n,k;
  wire [31:0] a,b,c;
  wire [2:0] state;
  wire [4:0] panels;
  wire [1:0] pending;
  wire [7:0] code;
  wire [31:0] fault_addr,info;
  wire req, ready, wr, held, debt, rv, rdok, wrok, derr;
  wire [31:0] addr, data, reply;
  wire dma, cpu, p0wr, cpu_rv, cpu_error;
  wire [31:0] p0data, p0addr, cpu_data;
  wire [3:0] mask;
  wire apb, pwrite, perror;
  wire [11:0] reg_addr;
  wire [31:0] wd, rd;
endinterface

package warm_pkg;
  import uvm_pkg::*;

  class warm_scoreboard extends uvm_scoreboard;
    `uvm_component_utils(warm_scoreboard)
    virtual warm_bus v;
    int scenario,epoch,launches,irqs,clears,completions,fatals;
    int nrd[2],nwr[2],raddr[2][512],rdata[2][512];
    int waddr[2][72],wdata[2][72],ack[2][72],golden[63];
    int nr,nw,panels,ndone,old_words,old_panels,readback,expected_cpu;
    bit active,owed,owed_write,poisoned,cpu_due,low,high,marked,exited,witness;
    bit [5:0] snapshots;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void load();
      int fd,a,d,p;
      string path;
      if (!$value$plusargs("PLAN=%s",path)) `uvm_fatal("WARM_PLAN","missing oracle")
      fd=$fopen(path,"r");
      for (int e=0;e<2;e++) begin
        if (fd==0 || $fscanf(fd,"%d %d",nrd[e],nwr[e])!=2 ||
            nrd[e]<1 || nrd[e]>512 || nwr[e]!=(e==0 ? 72:63))
          `uvm_fatal("WARM_PLAN","bad job extent")
        for (int i=0;i<nrd[e];i++) begin
          if ($fscanf(fd,"%h %h",a,d)!=2) `uvm_fatal("WARM_PLAN","read vector")
          raddr[e][i]=a; rdata[e][i]=d;
        end
        for (int i=0;i<nwr[e];i++) begin
          if ($fscanf(fd,"%h %h %d",a,d,p)!=3) `uvm_fatal("WARM_PLAN","write vector")
          waddr[e][i]=a; wdata[e][i]=d; ack[e][i]=p;
          if (e==1) golden[(a-'h3800)/4]=d;
        end
      end
      if ($fscanf(fd,"%s",path)==1) `uvm_fatal("WARM_PLAN","trailing data")
      $fclose(fd);
    endfunction

    function void on_reset();
      if (v.req || v.rv || v.debt || v.held || v.lock || v.irq || v.ack || v.complete ||
          v.dma || v.cpu || v.state!=0 || v.pending!=0 || v.code!=0 || v.panels!=0)
        `uvm_fatal("WARM_RESET","activity or stale state in reset")
      if (v.warm && epoch==0) begin
        old_words=nw; old_panels=panels;
        if (launches!=1 || nr!=(scenario==6 ? 1:scenario==7 ? 9:nrd[0]) || fatals!=(scenario==5 ? 0:1) ||
            completions!=(scenario==5 ? 1:0) ||
            old_words!=(scenario>=6 ? 0:scenario==4 ? 64:scenario inside {2,3} ? 65:72) ||
            old_panels!=(scenario>=6 ? 0:scenario==5 ? 2:1))
          `uvm_fatal("WARM_FOOTPRINT",$sformatf("case=%0d reads=%0d writes=%0d panels=%0d",scenario,nr,nw,panels))
        if (scenario inside {1,2,5,6,7} && (irqs!=1 || clears!=1 || !marked))
          `uvm_fatal("WARM_ISR","missing ISR, event consumption or firmware marker")
        if (scenario inside {3,4} && (!witness || marked))
          `uvm_fatal("WARM_CUT","warm reset missed DRAIN")
        epoch=1; nr=0; nw=0; panels=0; ndone=0; clears=0; marked=0;
        owed=0; active=0; poisoned=0; completions=0; irqs=0;
      end
    endfunction

    function void watch_dma();
      bit accept,ok,expect_ack;
      accept=v.req && v.ready;
      if (v.native_done) ndone++;
      if (v.complete && (!active || poisoned || v.fatal || nw!=nwr[epoch] ||
                         nr!=nrd[epoch] || ndone!=1 || v.req || (owed && !v.rv))) begin
        `uvm_fatal("EARLY_COMPLETE","completion before final physical acceptance")
        return;
      end
      if (v.debt!==owed || v.rv!==owed || (v.rdok!==(owed && !owed_write && !v.derr)) ||
          (v.wrok!==(owed && owed_write && !v.derr)) || (v.derr && (!owed || owed_write!=(scenario<6))))
        `uvm_fatal("WARM_OWNER","orphan, stale or misrouted response")
      if (v.rdok && v.reply!==rdata[epoch][nr-1])
        `uvm_fatal("WARM_READ","read data or owner mismatch")
      ok=v.wrok && !v.fatal && !poisoned;
      expect_ack=ok && (ack[epoch][nw-1]==1);
      if (v.ack!==expect_ack || v.final_ack!==(ok && nw==nwr[epoch]) || v.panels!=5'(panels))
        `uvm_fatal("WARM_ACK","ACK with wrong owner, index or fatal")
      if (expect_ack) panels++;
      if (v.dma!==accept || (v.dma && v.cpu))
        `uvm_fatal("WARM_PORT","wrong DMA grant")
      if (v.req) begin
        if (!active || (poisoned && !v.held)) `uvm_fatal("WARM_STALE","new request after fatal")
        if (v.wr) begin
          if (nw>=nwr[epoch] || v.addr!==waddr[epoch][nw] || v.data!==wdata[epoch][nw]) begin
            `uvm_fatal("WARM_STALE",$sformatf("epoch=%0d index=%0d addr=%h data=%h",epoch,nw,v.addr,v.data))
            return;
          end
          if (accept) nw++;
        end else begin
          if (nr>=nrd[epoch] || v.addr!==raddr[epoch][nr]) `uvm_fatal("WARM_STALE","read address")
          if (accept) nr++;
        end
      end
      if (accept && (v.p0addr!==v.addr || v.p0wr!==v.wr ||
                     v.mask!==(v.wr ? 4'hf:4'h0) || (v.wr && v.p0data!==v.data)))
        `uvm_fatal("WARM_PORT","P0 address, data, operation or mask")
      owed=accept; owed_write=v.wr;
      if (v.complete) begin
        if (panels!=2 || owed || completions!=0) `uvm_fatal("EARLY_COMPLETE","debt or missing commit")
        completions++; active=0;
      end
    endfunction

    function void diagnostics();
      bit write_error;
      int expected_addr,expected_info;
      write_error=(scenario==1);
      expected_addr=scenario==6 ? 'h1000:scenario==7 ? 'h2000:write_error ? 'h311c:0;
      expected_info=scenario==6 ? 'h1502:scenario==7 ? 'h2502:write_error ? 'hff014702:'hff014004;
      if (poisoned) begin
        if (!v.lock || !(v.state inside {5,6}) || v.panels!=(scenario>=6 ? 0:1) || v.complete || v.ack ||
            v.code!==(scenario>=6 ? 8'h10:write_error ? 8'h11:8'h13) || v.fault_addr!==expected_addr ||
            v.info!==expected_info || v.pending!==(clears==0 ? 2'd2:2'd0) ||
            v.irq!==(clears==0))
          `uvm_fatal("WARM_FIRST",$sformatf("state=%0d code=%h address=%h info=%h pending=%h",v.state,v.code,v.fault_addr,v.info,v.pending))
        if (v.state==5) witness=1;
      end
      if (v.fatal) begin
        if (epoch!=0 || poisoned || scenario==5 || !v.lock || v.ack || v.complete ||
            (write_error && (!v.derr || !v.rv || nw!=72 || v.req)) ||
            (scenario>=6 && (!v.derr || !v.rv || nw!=0 || v.req)) ||
            (scenario inside {2,3,4} && (!v.held || !v.wr || v.ready || nw!=64)))
          `uvm_fatal("WARM_FAULT","wrong failure edge")
        fatals++; poisoned=1;
      end
      if (v.isr) begin
        if (epoch!=0 || irqs!=0 || clears!=0 || !v.irq)
          `uvm_fatal("WARM_ISR","unexpected trap entry")
        irqs++;
      end
      if (v.apb && !v.pwrite && poisoned) begin
        case (v.reg_addr)
          'h40: if (v.rd==2) snapshots[0]=1;
          'h1c: if (v.rd[11:8]==6 && v.rd[4] && !v.rd[1]) snapshots[1]=1;
          'h3c: if (v.rd[4:0]==(scenario>=6 ? 0:1) && v.rd[12:8]==2) snapshots[2]=1;
          'h48: if (v.rd==32'(v.code)) snapshots[3]=1;
          'h4c: if (v.rd==expected_addr) snapshots[4]=1;
          'h50: if (v.rd==expected_info) snapshots[5]=1;
          default: ;
        endcase
      end
      if (v.apb && v.pwrite && v.reg_addr=='h40) begin
        if (clears!=0 || v.wd!==(poisoned ? 2:1) || (poisoned && snapshots!=6'h3f) ||
            (!poisoned && completions!=1))
          `uvm_fatal("WARM_W1C",$sformatf("ack before snapshot: %h",snapshots))
        clears++;
      end
    endfunction

    function void watch_cpu();
      if (cpu_due && (!v.cpu_rv || v.cpu_data!==expected_cpu))
        `uvm_fatal("WARM_READBACK","stale or incorrect architectural readback")
      cpu_due=0;
      if (v.cpu && !v.p0wr && v.p0addr>='h37fc && v.p0addr<='h38fc) begin
        if (epoch!=1 || completions!=1 || v.lock || v.complete)
          `uvm_fatal("WARM_READBACK","C read before success")
        if (v.p0addr=='h37fc && !low) begin low=1; expected_cpu='h0f1e2d3c; end
        else if (v.p0addr=='h38fc && !high) begin high=1; expected_cpu='h76543210; end
        else begin
          if (readback>=63 || v.p0addr!='h3800+4*readback) `uvm_fatal("WARM_READBACK","C order")
          expected_cpu=golden[readback]; readback++;
        end
        cpu_due=1;
      end
      if (v.cpu && v.p0wr && v.p0addr=='hf90 && v.p0data!=0) begin
        if (clears!=1 || v.pending!=0 || v.mask!=15 ||
            v.p0data!==(epoch==1 ? 'h200:scenario>=6 ? 'h110:scenario==1 ? 'h111:scenario==2 ? 'h113:'h101))
          `uvm_fatal("WARM_MARKER","unexpected boot outcome")
        marked=1;
      end
      if (v.cpu && v.p0wr && v.p0addr=='hff8) begin
        if (epoch!=1 || !marked || v.p0data!=0 || v.mask!=15 || irqs!=0 || launches!=2 ||
            completions!=1 || !low || !high || cpu_due || readback!=63 || nw!=63 || panels!=2)
          `uvm_fatal("WARM_EXIT",$sformatf("boot=%0d fw=%h",epoch,v.p0data))
        exited=1;
      end
    endfunction

    task run_phase(uvm_phase phase);
      load();
      forever begin
        @(posedge v.clk);
        if (!v.rst) begin on_reset(); continue; end
        if (v.perror || v.cpu_error) `uvm_fatal("WARM_BUS","firmware fault")
        if (v.launch) begin
          if (active || launches!=epoch || poisoned || v.lock || v.pending!=0)
            `uvm_fatal("WARM_START","stale launch")
          active=1; launches++;
        end else if (active && (!v.lock || v.m!==(epoch==0 ? 16'd8:16'd7) || v.n!=9 ||
                   v.k!==(epoch==0 ? 16'd4:16'd73) || v.a!==(epoch==0 ? 'h1000:'h1800) ||
                   v.b!==(epoch==0 ? 'h2000:'h2800) || v.c!==(epoch==0 ? 'h3000:'h3800)))
          `uvm_fatal("WARM_DESCRIPTOR","wrong shape, bases or ownership")
        watch_dma();
        diagnostics();
        watch_cpu();
      end
    endtask
  endclass
  class warm_test extends uvm_test;
    `uvm_component_utils(warm_test)
    virtual warm_bus v;
    warm_scoreboard sb;
    int scenario;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual warm_bus)::get(this,"","v",v) ||
          !$value$plusargs("CASE=%d",scenario) || scenario<1 || scenario>7)
        `uvm_fatal("WARM_CONFIG","need bus and scenario")
      sb=warm_scoreboard::type_id::create("sb",this); sb.v=v; sb.scenario=scenario;
    endfunction
    task held_case();
      do @(negedge v.clk); while (!(v.req && v.wr && v.addr=='h3020));
      v.deny=1;
      repeat(2) @(negedge v.clk);
      if (!v.held || v.ready || v.debt || v.panels!=1) `uvm_fatal("WARM_HOLD","not held")
      v.meta=1;
      @(negedge v.clk); v.meta=0;
      repeat(2) @(negedge v.clk);
      if (!v.held || v.ready || v.state!=5 || !v.req) `uvm_fatal("WARM_DRAIN","lost held offer")
      if (scenario==4) return;
      v.deny=0;
      do @(posedge v.clk); while (!(v.req && v.ready));
      @(negedge v.clk);
      if (!v.rv || !v.debt || v.state!=5) `uvm_fatal("WARM_DRAIN","debt not transferred")
      if (scenario==3) return;
      // Even a second error must not replace the diagnostic of the first.
      v.resp_error=1; @(negedge v.clk); v.resp_error=0;
      if (v.state!=6 || v.held || v.debt) `uvm_fatal("WARM_HALT","DRAIN did not clear")
    endtask
    task final_case();
      do @(negedge v.clk); while (!(v.req && v.wr && v.addr=='h311c));
      if (scenario==5) begin
        v.deny=1;
        repeat(3) @(negedge v.clk);
        if (!v.held || v.ready || v.complete || v.panels!=1)
          `uvm_fatal("WARM_FINAL","final write did not wait")
        if ($test$plusargs("BAD_COMPLETE")) begin
          $display("INJECT premature_completion"); v.bad_complete=1;
          @(negedge v.clk);
        end
        v.deny=0;
        return;
      end
      do @(posedge v.clk); while (!(v.req && v.ready));
      @(negedge v.clk);
      if (!v.rv || !v.debt) `uvm_fatal("WARM_FINAL","missing final debt")
      v.meta=1; v.resp_error=1;
      @(negedge v.clk); v.meta=0; v.resp_error=0;
      if (v.state!=6 || v.held || v.debt) `uvm_fatal("WARM_HALT","final error not terminal")
    endtask
    task run_phase(uvm_phase phase);
      phase.raise_objection(this);
      if (scenario>=6) begin
        do @(posedge v.clk); while (!(v.req && v.ready && !v.wr && v.addr==(scenario==6 ? 'h1000:'h2000)));
        @(negedge v.clk); v.resp_error=1;
        @(negedge v.clk); v.resp_error=0;
        if (v.state!=6 || v.held || v.debt) `uvm_fatal("WARM_HALT","read error not terminal")
      end else if (scenario inside {1,5}) final_case(); else held_case();
      if (scenario inside {1,2,5,6,7}) begin
        do @(negedge v.clk); while (!sb.marked);
      end
      v.warm=1; v.reset=1; v.deny=0;
      repeat(2) @(negedge v.clk);
      v.check_mem=1;
      @(negedge v.clk); v.check_mem=0;
      $display("RAM_PRESERVED words=4096");
      v.reset=0;
      @(negedge v.clk);
      if (v.rst) `uvm_fatal("WARM_RESET","early release")
      @(negedge v.clk);
      if (!v.rst) `uvm_fatal("WARM_RESET","late release")
      if ($test$plusargs("BAD_RESPONSE")) begin
        $display("INJECT stale_response"); v.bad_response=1;
      end
      if ($test$plusargs("BAD_REPLAY")) begin
        do @(negedge v.clk); while (!(v.req && v.wr));
        $display("INJECT stale_replay"); v.bad_replay=1;
      end
      do @(negedge v.clk); while (!sb.exited);
      $display("WARM_PASS case=%0d old_writes=%0d old_panels=%0d new_writes=%0d new_reads=%0d",
               scenario,sb.old_words,sb.old_panels,sb.nw,sb.readback);
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module warm_tb;
  import uvm_pkg::*;
  import warm_pkg::*;
  bit clk,boot,loaded;
  always #6 clk=!clk;
  warm_bus v(clk);
  r4_soc #(.A_ONLY(1),.RETAIN_A(1),.DMA_E1(1)) dut(.clk,.sys_rst_n(boot && !v.reset),.irq_gemm());

  // One preload. Shadow every byte of every accepted P0 write from boot.
  logic [31:0] image[4096], shadow[4096];
  initial begin
    string path;
    if (!$value$plusargs("IMAGE=%s",path)) $fatal(1,"no image");
    $readmemh(path,image);
    shadow=image;
    loaded=1;
    repeat(4) @(negedge clk); boot=1;
    forever begin
      @(posedge clk);
      if ((v.cpu || v.dma) && v.p0wr)
        for (int b=0;b<4;b++) if (v.mask[b])
          shadow[v.p0addr[13:2]][b*8+:8]=v.p0data[b*8+:8];
    end
  end
  for (genvar bank=0;bank<8;bank++) begin
    initial begin
      wait(loaded);
      for (int i=0;i<512;i++)
        dut.fabric.u_sysram.banks[bank].ram.mem[i]=image[512*bank+i];
    end
    always @(posedge clk) if (v.check_mem) begin
      for (int i=0;i<512;i++)
        if (dut.fabric.u_sysram.banks[bank].ram.mem[i]!==shadow[512*bank+i])
          $fatal(1,"warm RAM retention bank=%0d row=%0d",bank,i);
    end
  end
  always @(v.deny) begin
    if (v.deny) force dut.fabric.dma_credit=1'b0;
    else release dut.fabric.dma_credit;
  end
  always @(v.meta) begin
    if (v.meta) force dut.bad_meta=1'b1;
    else release dut.bad_meta;
  end
  always @(v.bad_response) begin
    if (v.bad_response) force dut.drv=1'b1;
    else release dut.drv;
  end
  always @(v.resp_error) begin
    if (v.resp_error) force dut.derr=1'b1;
    else release dut.derr;
  end

  assign v.rst=dut.rst_n;
  assign v.launch=dut.launch;
  assign v.lock=dut.lock;
  assign v.fatal=dut.fatal_edge;
  assign v.complete=dut.complete || v.bad_complete;
  assign v.ack=dut.panel_ack;
  assign v.final_ack=dut.last_ack;
  assign v.native_done=dut.native_done;
  assign v.irq=dut.irq;
  assign v.isr=dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req;
  assign v.m=dut.m;
  assign v.n=dut.n;
  assign v.k=dut.k;
  assign v.a=dut.a;
  assign v.b=dut.b;
  assign v.c=dut.c;
  assign v.state=dut.control.state;
  assign v.panels=dut.committed;
  assign v.pending=dut.control.pending;
  assign v.code=dut.control.err_code;
  assign v.fault_addr=dut.control.err_addr;
  assign v.info=dut.control.err_info;
  assign v.req=dut.dreq;
  assign v.ready=dut.dready;
  assign v.wr=dut.dwr;
  assign v.held=dut.dma_held;
  assign v.debt=dut.dma_debt;
  assign v.rv=dut.drv;
  assign v.rdok=dut.rd_ok;
  assign v.wrok=dut.wr_ok;
  assign v.derr=dut.derr;
  assign v.addr=v.bad_replay ? 'h3020:dut.daddr;
  assign v.data=dut.ddata;
  assign v.reply=dut.dread;
  assign v.dma=dut.fabric.dma_access;
  assign v.cpu=dut.fabric.cpu_access;
  assign v.p0wr=dut.fabric.wr;
  assign v.p0data=dut.fabric.wd;
  assign v.p0addr={18'b0,dut.fabric.word_index,2'b0};
  assign v.mask=dut.fabric.mask;
  assign v.cpu_rv=dut.c_rv;
  assign v.cpu_error=dut.c_err;
  assign v.cpu_data=dut.c_rd;
  assign v.apb=dut.psel && dut.pen && dut.pready;
  assign v.perror=dut.perr;
  assign v.pwrite=dut.pwrite;
  assign v.reg_addr=dut.paddr[11:0];
  assign v.wd=dut.pwd;
  assign v.rd=dut.prd;
  a_stall: assert property (@(posedge clk) disable iff (!v.rst)
     v.req && !v.ready |=> v.req && $stable({v.addr,v.data,v.wr}));
  // Fatal alone is not permission to cancel either held stream. An old
  // input may finish; a post-fatal output handshake may not.
  a_input_hold: assert property (@(posedge clk) disable iff (!v.rst || dut.native_cancel)
     dut.iv && !dut.ir |=> dut.iv && $stable({dut.id,dut.ik,dut.ilast}));
  a_output_hold: assert property (@(posedge clk) disable iff (!v.rst || dut.native_cancel)
     dut.ov && !dut.ordy |=> dut.ov && $stable({dut.od,dut.ok,dut.olast}));
  a_no_late_fire: assert property (@(posedge clk) disable iff (!v.rst)
     dut.halt |-> !(dut.ov && dut.ordy) && !v.ack && !v.complete);
  cp_fatal_hold: cover property (@(posedge clk) dut.halt && dut.ov && !dut.ordy);
  cp_read_fault: cover property (@(posedge clk) v.rv && v.derr && !dut.dma_diag_write && v.fatal);
  cp_final_fault: cover property (@(posedge clk) v.rv && v.derr && v.meta && v.fatal);
  cp_held: cover property (@(posedge clk) v.held && v.fatal);
  cp_drain: cover property (@(posedge clk) v.state==5);
  cp_halt: cover property (@(posedge clk) v.state==6);
  cp_late_response: cover property (@(posedge clk) v.state==5 && v.rv && v.derr);
  cp_isr: cover property (@(posedge clk) v.isr);
  cp_cut_debt: cover property (@(posedge clk) v.state==5 && v.req && v.ready |=> v.reset);
  cp_cut_hold: cover property (@(posedge clk) v.state==5 && v.held && !v.ready |=> v.reset);
  cp_last_stall: cover property (@(posedge clk) v.req && !v.ready && v.wr && v.addr=='h311c);
  cp_recovery: cover property (@(posedge clk) v.warm && v.launch);
  cp_new_done: cover property (@(posedge clk) v.warm && v.complete);
  initial begin
    uvm_config_db#(virtual warm_bus)::set(null,"uvm_test_top","v",v);
    run_test("warm_test");
  end
  initial begin repeat(150000) @(posedge clk); $fatal(1,"recovery timeout"); end
endmodule
