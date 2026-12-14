`timescale 1ns/1ps
`include "uvm_macros.svh"
package mdv_pkg;
  import uvm_pkg::*;
  import mdv_types::*;

  class observation extends uvm_sequence_item;
    `uvm_object_utils(observation)
    sample_t s;
    function new(string name="observation"); super.new(name); endfunction
  endclass

  class tile_monitor extends uvm_monitor;
    `uvm_component_utils(tile_monitor)
    virtual mdv_bus bus;
    uvm_analysis_port #(observation) ap;
    function new(string name,uvm_component parent);
      super.new(name,parent); ap=new("ap",this);
    endfunction
    task run_phase(uvm_phase phase);
      observation t;
      forever begin
        @(posedge bus.clk);
        if (bus.s.rst) begin
          t=new();
          t.s=bus.s;
          ap.write(t);
        end
      end
    endtask
  endclass

  // Firmware owns the functional stimulus. A virtual sequence perturbs one
  // read and one write in both polling and IRQ jobs, without ever changing response timing.
  class stress_seq extends uvm_sequence #(uvm_sequence_item);
    `uvm_object_utils(stress_seq)
    virtual mdv_bus bus;
    function new(string name="stress_seq"); super.new(name); endfunction
    task body();
      int number;
      number=0;
      forever begin
        do @(negedge bus.clk); while (!(bus.s.rst && bus.s.start));
        number++;
        if ((number-1)%4<2) continue;
        for (int kind=0;kind<2;kind++) begin
          do @(negedge bus.clk); while (!bus.s.req || bus.s.wr!=kind[0]);
          bus.stall=1;
          repeat(2) begin
            @(posedge bus.clk);
            if (!bus.s.req || bus.s.rdy || bus.s.wr!=kind[0])
              `uvm_fatal("STALL_FIXTURE","request was not held")
          end
          @(negedge bus.clk); bus.stall=0;
        end
      end
    endtask
  endclass

  class tile_scoreboard extends uvm_subscriber #(observation);
    `uvm_component_utils(tile_scoreboard)
    int fd, inject, expected_jobs, jobs, checked, irqs;
    int m,n,k,mode,nreads,ninputs,size,panels;
    int raddr[8192], rdata[8192], frames[8192], keep[8192];
    int ix[1024], result[1024], last[1024];
    int idx_in, idx_out, quota, ndone, nread, nwrite, replies, acks;
    int credit[8192];
    bit expect_done, stream_open;
    int stalls_r,stalls_w,prev_addr,prev_data,expect_cpu,reads,interrupts,clears;
    int fatal_age, fault_addr;
    bit active, waiting_cpu, debt, owed_write, held, held_write, cpu_reply;
    bit seen_lo, seen_hi, finished, last_p0_cpu;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void start_of_simulation_phase(uvm_phase phase);
      string path;
      if (!$value$plusargs("ORACLE=%s",path)) `uvm_fatal("PLAN","missing oracle")
      if (!$value$plusargs("INJECT=%d",inject)) inject=0;
      fd=$fopen(path,"r");
      if (fd==0 || $fscanf(fd,"%d",expected_jobs)!=1 || expected_jobs<1)
        `uvm_fatal("PLAN","empty oracle")
    endfunction

    function void begin_job(sample_t s);
      int off,value,tag,addr,word,mask,grant;
      bit [1023:0] seen;
      if (jobs>=expected_jobs || active || waiting_cpu || cpu_reply || s.pending!=0 || s.lock)
        `uvm_fatal("START","overlapping job or stale state")
      if ($fscanf(fd,"%d %d %d %d %d %d",m,n,k,mode,nreads,ninputs)!=6 ||
          m<1 || m>32 || n<1 || n>32 || k<1 || k>128 || mode!=(jobs%2) ||
          nreads<1 || nreads>8192 || ninputs<1 || ninputs>8192)
        `uvm_fatal("PLAN","bad descriptor")
      size=m*n; panels=((m+7)/8)*((n+7)/8);
      for (int i=0;i<nreads;i++) begin
        if ($fscanf(fd,"%h %h",addr,word)!=2) `uvm_fatal("PLAN","truncated reads")
        raddr[i]=addr; rdata[i]=word;
      end
      for (int i=0;i<ninputs;i++) begin
        if ($fscanf(fd,"%h %h %h",word,mask,grant)!=3) `uvm_fatal("PLAN","truncated beats")
        frames[i]=word; keep[i]=mask; credit[i]=grant;
      end
      seen='0;
      for(int i=0;i<size;i++) begin
        if ($fscanf(fd,"%h %h %h",off,value,tag)!=3 || off<0 || off>=size || seen[off])
          `uvm_fatal("PLAN","invalid output permutation")
        ix[i]=off; result[off]=value; last[i]=tag; seen[off]=1;
      end
      active=1; jobs++; idx_in=0; idx_out=0; quota=0; ndone=0; expect_done=0;
      nread=0; nwrite=0; replies=0; acks=0; stalls_r=0; stalls_w=0;
      reads=0; interrupts=0; clears=0; seen_hi=0; seen_lo=0;
    endfunction
    `include "core.svh"
    `include "dma.svh"
    `include "soc.svh"

    function void write(observation t);
      sample_t s;
      s=t.s;
      // Round-robin direction changes on physical grants only.
      if ((s.cpu && s.ram) || (s.contention &&
          ({s.cpu,s.ram}!=={!last_p0_cpu,last_p0_cpu})))
        `uvm_fatal("SOC_P0","wrong winner during shared RAM arbitration")
      if (s.cpu || s.ram) last_p0_cpu=s.cpu;
      if (s.pbad || s.cpuerr) `uvm_fatal("SOC_BUS","unexpected APB/CPU fault")
      if (fatal_age>0) begin
        // This matched response retires the only debt without replacement.
        // The aggregate halt flag is also asserted in DRAIN; check HALT=6.
        if (s.state!==3'd6 || !s.halt || !s.lock || s.code!==(inject==5 ? 8'h11:8'h10) ||
            s.err_info!==(inject==4 ? 32'h00001502:inject==8 ? 32'h00002502:32'hff007702) ||
            s.err_addr!==fault_addr || s.pending!=2 || s.irq || s.req || s.rv ||
            s.held || s.debt || s.pack || s.stop_job || s.fatal)
          `uvm_fatal("DMA_FAULT",$sformatf("state=%0d code=%02x addr=%08x info=%08x debt=%0b",
                s.state,s.code,s.err_addr,s.err_info,s.debt))
        fatal_age++;
        if (fatal_age==6) finished=1;
        return;
      end
      if (s.fatal || s.err) begin
        if (!(inject inside {4,5,8}) || !active || !s.fatal || !s.err || !debt ||
            !s.rv || !s.debt || owed_write!=(inject==5) || s.req || s.rdok || s.wrok ||
            s.pack || s.stop_job || s.pending!=0 || !s.lock)
          `uvm_fatal("DMA_FAULT","unexpected fault or replacement on error")
        fault_addr=prev_addr; fatal_age=1;
        return;
      end
      case (check_job_phase(s,jobs!=0,active,stream_open,waiting_cpu))
        PHASE_OK: if (s.start) stream_open=1;
        EARLY_PENDING: begin
          `uvm_fatal("SOC_EARLY_PENDING",$sformatf("jobs=%0d pending=%0b",jobs,s.pending))
          return;
        end
        WRONG_STATE: begin
          `uvm_fatal("SOC_PHASE",$sformatf("jobs=%0d state=%0d active=%b open=%b",jobs,s.state,active,stream_open))
          return;
        end
        BAD_COMMAND: begin
          `uvm_fatal("SOC_COMMAND","native command without a pending job")
          return;
        end
        default: begin
          `uvm_fatal("SOC_UNOWNED","stream, DMA or completion outside native job")
          return;
        end
      endcase
      if (s.launch) begin_job(s);
      else if (active) begin
        if (!s.lock || s.m!==16'(m) || s.n!==16'(n) || s.k!==16'(k) ||
            s.a!='h1000 || s.b!='h2000 || s.c!='h3400 || s.irqen!=(mode==1 ? 3:0))
          `uvm_fatal("DESCRIPTOR","unexpected shape, base, ownership or mode")
        check_core(s);
        check_dma(s);
        if (s.stop_job) begin
          if (idx_in!=ninputs || idx_out!=size || quota!=size || ndone!=1 ||
              nread!=nreads || nwrite!=size || replies!=size || acks!=panels || debt || held ||
              ((jobs-1)%4>=2 && (stalls_r<2 || stalls_w<2)))
            `uvm_fatal("INCOMPLETE",$sformatf("job=%0d out=%0d wr=%0d ack=%0d read=%0d/%0d stalls=%0d/%0d",
                jobs,idx_out,nwrite,acks,nread,nreads,stalls_r,stalls_w))
          active=0; stream_open=0; waiting_cpu=1;
        end
      end else if (s.lock)
        `uvm_fatal("OUTSIDE_JOB","lock asserted outside job")
      check_cpu(s);
    endfunction

    function void check_phase(uvm_phase phase);
      string extra;
      if (!finished) `uvm_fatal("EARLY_END","test did not reach completion")
      if (inject inside {4,5,8}) begin
        if (fatal_age!=6 || jobs!=1) `uvm_fatal("NO_FAULT","response not injected")
        $display("FAULT_PASS code=%02x addr=%08x state=HALT",inject==5 ? 8'h11:8'h10,fault_addr);
      end else begin
        if (inject!=0 || checked!=expected_jobs || jobs!=checked || irqs*2!=jobs ||
            waiting_cpu || active || cpu_reply || $fscanf(fd,"%s",extra)==1)
          `uvm_fatal("SOC_TOTALS","incomplete plan, premature exit or lost interrupt")
        $display("INTEGRATED_PASS jobs=%0d irqs=%0d",jobs,irqs);
      end
      $fclose(fd);
    endfunction
  endclass

  class mdv_test extends uvm_test;
    `uvm_component_utils(mdv_test)
    virtual mdv_bus bus;
    tile_monitor mon;
    tile_scoreboard sb;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual mdv_bus)::get(this,"","bus",bus))
        `uvm_fatal("CONFIG","missing probe")
      mon = tile_monitor::type_id::create("mon",this);
      mon.bus = bus;
      sb = tile_scoreboard::type_id::create("sb",this);
    endfunction
    function void connect_phase(uvm_phase phase);
      mon.ap.connect(sb.analysis_export);
    endfunction
    task run_phase(uvm_phase phase);
      stress_seq seq;
      phase.raise_objection(this);
      seq=stress_seq::type_id::create("seq"); seq.bus=bus;
      fork
        seq.start(null);
      join_none
      do @(negedge bus.clk); while (!sb.finished);
      phase.drop_objection(this);
    endtask
  endclass
endpackage
