`timescale 1ns/1ps
`include "uvm_macros.svh"

// Active block verification independent of the CPU/fabric. The core and the
// E1 issuer have separate resets, so a test cannot borrow the other's state.
interface unit_bus(input bit clk);
  bit rst_n, cmd_valid, iv, ilast, ordy, measuring;
  bit [15:0] m,n,k;
  bit [31:0] idata;
  bit [3:0] ikeep;
  wire cmd_ready, ir, ov, olast, done, busy, error, re, we;
  wire [31:0] od;
  wire [3:0] okeep, code;
  wire issue, commit;
  wire [15:0] itag, ctag;
  wire [71:0] sums;
  wire [9:0] ram_addr;
  bit drst, want_r, want_w, ready, rv, err, halt, overflow, ambiguous, reader_b, bad_take;
  bit [31:0] ra,wa,wd;
  wire req, wr, take_r, take_w, rok, wok, fault, fault_write;
  wire held, debt, quiet, orphan, agu, diag_valid, quiet_next;
  wire [31:0] diag_addr;
  wire [31:0] addr, data, fault_addr;
endinterface

package units_pkg;
  import uvm_pkg::*;
  class native_job extends uvm_sequence_item;
    `uvm_object_utils(native_job)
    int m,n,k,beats,words,groups;
    bit [31:0] frame[8192],golden[1024];
    bit [3:0] mask[8192];
    bit [15:0] tags[8192];
    bit [71:0] sums[8192];
    function new(string name="native_job"); super.new(name); endfunction
    function void read_plan(int fd);
      int d,keep,t;
      bit [71:0] sum;
      if ($fscanf(fd,"%d %d %d %d %d %d",m,n,k,beats,words,groups)!=6 ||
          beats<1 || beats>8192 || words!=m*n || words<1 || words>1024 ||
          groups<1 || groups>8192)
        `uvm_fatal("UNIT_PLAN","unsupported job")
      for (int i=0;i<beats;i++) begin
        if ($fscanf(fd,"%h %h",d,keep)!=2) `uvm_fatal("UNIT_PLAN","bad input")
        frame[i]=d; mask[i]=4'(keep);
      end
      for (int i=0;i<words;i++) begin
        if ($fscanf(fd,"%h",d)!=1) `uvm_fatal("UNIT_PLAN","bad output")
        golden[i]=d;
      end
      for (int i=0;i<groups;i++) begin
        if ($fscanf(fd,"%h %h",t,sum)!=2) `uvm_fatal("UNIT_PLAN","bad partial")
        tags[i]=16'(t); sums[i]=sum;
      end
    endfunction
  endclass

  class native_sequence extends uvm_sequence #(native_job);
    `uvm_object_utils(native_sequence)
    int count;
    function new(string name="native_sequence"); super.new(name); endfunction
    task body();
      int fd;
      string path;
      if (!$value$plusargs("PLAN=%s",path)) `uvm_fatal("UNIT_PLAN","missing path")
      fd=$fopen(path,"r");
      if (fd==0 || $fscanf(fd,"%d",count)!=1 || count<1)
        `uvm_fatal("UNIT_PLAN","empty plan")
      repeat(count) begin
        native_job job=new();
        job.read_plan(fd);
        start_item(job); finish_item(job);
      end
      if ($fscanf(fd,"%s",path)==1) `uvm_fatal("UNIT_PLAN","extra rows")
      $fclose(fd);
    endtask
  endclass

  class native_checker extends uvm_scoreboard;
    `uvm_component_utils(native_checker)
    int jobs,total_out,total_commits,issued,retired,got;
    bit expected_done;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void observe(virtual unit_bus v, native_job j);
      if (v.error || (v.re && v.we) || ((v.re||v.we) && v.ram_addr>=128))
        `uvm_fatal("UNIT_CORE","error or invalid SRAM access")
      if (v.done!==expected_done) `uvm_fatal("UNIT_DONE","not exactly one cycle after last fire")
      expected_done=v.ov && v.ordy && v.olast;
      if (v.issue) begin
        if (issued>=j.groups || v.itag!==j.tags[issued])
          `uvm_fatal("UNIT_ISSUE",$sformatf("job=%0d index=%0d tag=%h",jobs,issued,v.itag))
        issued++;
      end
      if (v.commit) begin
        if (retired>=issued || v.ctag!==j.tags[retired] || v.sums!==j.sums[retired])
          `uvm_fatal("UNIT_COMMIT",$sformatf("job=%0d c=%0d tag=%h/%h sum=%h/%h",
                      jobs,retired,v.ctag,j.tags[retired],v.sums,j.sums[retired]))
        retired++;
      end
      if (v.ov && v.ordy) begin
        if (got>=j.words || v.od!==j.golden[got] || v.okeep!=15 || v.olast!==(got==j.words-1))
          `uvm_fatal("UNIT_OUTPUT",$sformatf("job=%0d offset=%0d actual=%h",jobs,got,v.od))
        got++;
      end
      if (v.done) begin
        if (got!=j.words || issued!=j.groups || retired!=issued || v.busy || v.cmd_ready)
          `uvm_fatal("UNIT_INCOMPLETE","missing or duplicate commits")
        jobs++; total_out+=got; total_commits+=retired;
        issued=0; retired=0; got=0;
      end
    endfunction
  endclass

  class native_driver extends uvm_driver #(native_job);
    `uvm_component_utils(native_driver)
    native_checker checker_ref;
    virtual unit_bus v;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    task reset_core();
      v.rst_n=0; v.iv=0; v.cmd_valid=0; v.ordy=0;
      repeat(2) @(negedge v.clk);
      if ({v.cmd_ready,v.ir,v.ov,v.busy,v.done,v.error,v.re,v.we}!='0)
        `uvm_fatal("UNIT_RESET","outputs during reset")
      v.rst_n=1; @(negedge v.clk);
      if (!v.cmd_ready || v.error) `uvm_fatal("UNIT_RESET","bad release")
    endtask
    task command(int m,n,k);
      if (!v.cmd_ready) `uvm_fatal("UNIT_CMD","busy before command")
      v.m=16'(m); v.n=16'(n); v.k=16'(k); v.cmd_valid=1;
      @(negedge v.clk); v.cmd_valid=0;
    endtask
    task put(bit last);
      v.iv=1; v.idata='hff807f00; v.ikeep=15; v.ilast=last;
      do @(posedge v.clk); while (!v.ir);
      @(negedge v.clk); v.iv=0;
    endtask
    task startup();
      reset_core();
      command(0,8,8);
      if (!v.cmd_ready || !v.error || v.code!=1 || v.busy)
        `uvm_fatal("UNIT_DIM","invalid command not rejected")
      command(2,2,2);
      if (v.error || !v.busy) `uvm_fatal("UNIT_DIM","next valid command did not recover")
      v.iv=1; v.ikeep=1; v.ilast=0;
      do @(posedge v.clk); while (!v.ir);
      @(negedge v.clk); v.iv=0;
      repeat(3) @(negedge v.clk);
      if (!v.error || v.code!=2 || v.ir || v.ov || v.cmd_ready || v.done)
        `uvm_fatal("UNIT_FRAME","malformed keep not fenced")
      reset_core();
      command(8,8,64);
      v.iv=1; v.ikeep=15; v.ilast=0; v.idata='hdeadbeef;
      repeat(6) @(negedge v.clk);
      if (!v.busy) `uvm_fatal("UNIT_ABORT","missed input reset site")
      reset_core();
      for(int kind=0;kind<4;kind++) begin
        command(2,2,2);
        put(kind==0); // early last on A
        if (kind!=0) put(kind!=1); // missing last on B
        if (kind<2) begin
          repeat(4) @(negedge v.clk);
          if (!v.error || v.code!=2 || v.ir || v.ov || v.cmd_ready || v.done)
            `uvm_fatal("UNIT_FRAME","incorrect LAST not fenced")
        end else begin
          // Abort during compute, then while an output is stalled.
          do @(posedge v.clk); while (kind==2 ? !v.issue : !v.ov);
          @(negedge v.clk);
        end
        reset_core();
      end
    endtask
    task run_phase(uvm_phase phase);
      int sent,cycles;
      bit accepted;
      startup();
      forever begin
        seq_item_port.get_next_item(req);
        v.measuring=1;
        command(req.m,req.n,req.k);
        sent=0; cycles=0; accepted=0;
        forever begin
          if (accepted) v.iv=0;
          if (!v.iv && sent<req.beats && cycles%7!=2) begin
            v.iv=1; v.idata=req.frame[sent]; v.ikeep=req.mask[sent]; v.ilast=(sent==req.beats-1);
          end
          v.ordy=(cycles%23)<13;
          @(posedge v.clk);
          checker_ref.observe(v,req);
          accepted=v.iv && v.ir;
          if (accepted) sent++;
          if (v.done) break;
          if (cycles++>250000) `uvm_fatal("UNIT_TIMEOUT","core job")
          @(negedge v.clk);
        end
        if (sent!=req.beats) `uvm_fatal("UNIT_INCOMPLETE","input truncated")
        @(negedge v.clk);
        if (!v.cmd_ready || v.done || v.busy) `uvm_fatal("UNIT_IDLE","late ready")
        v.measuring=0;
        seq_item_port.item_done();
      end
    endtask
  endclass

  // Own the memory return channel here instead of relying on the SoC.
  // Cover each old owner/new owner, grant delay and response outcome.
  class issuer_sequence extends uvm_sequence #(uvm_sequence_item);
    `uvm_object_utils(issuer_sequence)
    virtual unit_bus v;
    int transitions;
    function new(string name="issuer_sequence"); super.new(name); endfunction
    task clear();
      v.want_r=0; v.want_w=0; v.ready=0; v.rv=0; v.err=0;
      v.halt=0; v.overflow=0; v.ambiguous=0; v.reader_b=0; v.bad_take=0;
      v.ra='h1000; v.wa='h3400; v.wd='h11223344;
    endtask
    task reset_dma();
      clear(); v.drst=0;
      repeat(2) @(negedge v.clk);
      if (v.req || v.held || v.debt || v.rok || v.wok || v.fault)
        `uvm_fatal("ISSUER_RESET","stale state")
      v.drst=1; @(negedge v.clk);
      if (!v.quiet || v.orphan) `uvm_fatal("ISSUER_RESET","not idle")
    endtask
    task transition(bit old_wr,bit new_wr,int delay,bit fail);
      reset_dma();
      v.want_r=1; v.want_w=old_wr; v.ready=(delay==0);
      @(posedge v.clk);
      if (!v.req || v.wr!=old_wr || v.take_w!=old_wr || v.take_r==old_wr ||
          v.addr!=(old_wr?'h3400:'h1000) || v.data!=(old_wr?'h11223344:0))
        `uvm_fatal("ISSUER_SELECT","new selection/priority")
      @(negedge v.clk);
      clear(); v.ra='h1004; v.wa='h3404; v.wd='hdeadbeef;
      for(int x=0;x<delay;x++) begin
        v.ready=x==delay-1;
        @(posedge v.clk);
        if (!v.held || !v.req || v.debt || v.take_r || v.take_w || v.wr!=old_wr ||
            v.addr!=(old_wr?'h3400:'h1000) || v.data!=(old_wr?'h11223344:0))
          `uvm_fatal("ISSUER_HELD","offer changed")
        @(negedge v.clk);
      end
      v.want_w=new_wr; v.want_r=!new_wr; v.rv=1; v.err=fail; v.ready=1;
      if (fail && $test$plusargs("BAD_TAKE")) begin
        $display("INJECT false_reservation"); v.bad_take=1;
      end
      @(posedge v.clk);
      if (v.take_r!==(!new_wr && !fail) || v.take_w!==(new_wr && !fail))
        `uvm_fatal("ISSUER_RESERVATION","wrong replacement reservation")
      if (!v.debt || v.held || v.fault!=fail || v.wok!=(old_wr && !fail) ||
          v.rok!=(!old_wr && !fail) || v.fault_write!=(old_wr && fail) ||
          (fail && (v.req || v.fault_addr!=(old_wr?'h3400:'h1000))) ||
          (!fail && (!v.req || v.wr!=new_wr || v.addr!=(new_wr?'h3404:'h1004) ||
                     v.data!=(new_wr?'hdeadbeef:0))))
        `uvm_fatal("ISSUER_RESPONSE","wrong owner or replacement on error")
      @(negedge v.clk);
      clear(); v.rv=!fail;
      @(posedge v.clk);
      if (v.debt==fail || v.req || v.take_r || v.take_w || v.wok!=(new_wr&&!fail) || v.rok!=(!new_wr&&!fail) || v.orphan)
        `uvm_fatal("ISSUER_NEW_DEBT","second response")
      @(negedge v.clk); clear(); transitions++;
    endtask
    task body();
      for(int i=0;i<32;i++) transition(i[0],i[1],int'(i[3:2]),i[4]);
      for (int i=0;i<2;i++) begin
        reset_dma(); v.want_r=1; v.ready=i[0];
        @(negedge v.clk);
        v.want_r=0; @(posedge v.clk);
        if (v.debt!=i[0] || v.held==i[0]) `uvm_fatal("ISSUER_RESET","missed reset site")
        @(negedge v.clk); reset_dma();
      end
      v.want_r=1; v.overflow=1;
      @(posedge v.clk);
      if (!v.agu || v.req || v.take_r) `uvm_fatal("ISSUER_RANGE","overrun accepted")
      @(negedge v.clk); clear(); v.rv=1;
      @(posedge v.clk);
      if (!v.orphan || v.rok || v.wok || v.fault) `uvm_fatal("ISSUER_ORPHAN","unowned response")
      @(negedge v.clk); reset_dma();
      v.reader_b=1; v.want_r=1; v.ready=1;
      @(posedge v.clk);
      if (!v.agu || v.req || v.take_r || v.take_w)
        `uvm_fatal("ISSUER_RANGE","A address accepted for B")
      @(negedge v.clk); v.ra='h2000;
      @(posedge v.clk);
      if (!v.take_r || !v.req || v.take_w || v.wr || v.agu || v.addr!='h2000)
        `uvm_fatal("ISSUER_B","B not accepted")
      @(negedge v.clk); clear();
      v.ambiguous=1; v.rv=1; v.err=1; v.want_w=1; v.ready=1;
      @(posedge v.clk);
      if (!v.debt || !v.orphan || v.wok || v.rok || v.fault || v.req ||
          v.take_w || v.take_r || v.diag_valid || v.quiet_next)
        `uvm_fatal("ISSUER_AMBIGUOUS","wrong owner, completion, grant or diagnostic")
      @(negedge v.clk); clear();
      @(posedge v.clk);
      if (!v.debt || v.orphan || !v.diag_valid || v.diag_addr!='h2000)
        `uvm_fatal("ISSUER_AMBIGUOUS","ambiguous response erased B debt")
      @(negedge v.clk); reset_dma(); v.drst=0;
      $display("ISSUER_PASS transitions=%0d reader_b=1 ambiguous=1",transitions);
    endtask
  endclass

  class units_test extends uvm_test;
    `uvm_component_utils(units_test)
    virtual unit_bus v;
    native_checker sb;
    native_driver driver;
    uvm_sequencer #(native_job) sq;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual unit_bus)::get(this,"","v",v)) `uvm_fatal("CONFIG","unit bus")
      sb=native_checker::type_id::create("sb",this);
      driver=native_driver::type_id::create("driver",this);
      driver.v=v; driver.checker_ref=sb;
      sq=new("sq",this);
    endfunction
    function void connect_phase(uvm_phase phase);
      driver.seq_item_port.connect(sq.seq_item_export);
    endfunction
    task run_phase(uvm_phase phase);
      native_sequence core_seq=new();
      issuer_sequence dma_seq=new();
      phase.raise_objection(this);
      core_seq.start(sq);
      if (sb.jobs!=core_seq.count) `uvm_fatal("UNIT_COUNT","missing jobs")
      dma_seq.v=v; dma_seq.start(null);
      $display("UNITS_PASS jobs=%0d words=%0d commits=%0d",sb.jobs,sb.total_out,sb.total_commits);
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module units_tb;
  import uvm_pkg::*;
  import units_pkg::*;
  bit clk;
  always #6 clk=!clk;
  unit_bus v(clk);
  r4_core #(.A_ONLY(1),.RETAIN_A(1)) dut(
    .clk,.rst_n(v.rst_n),.cmd_valid(v.cmd_valid),.cmd_ready(v.cmd_ready),.m(v.m),.n(v.n),.k(v.k),
    .iv(v.iv),.ir(v.ir),.idata(v.idata),.ikeep(v.ikeep),.ilast(v.ilast),
    .ov(v.ov),.ordy(v.ordy),.od(v.od),.okeep(v.okeep),.olast(v.olast),
    .done(v.done),.busy(v.busy),.error(v.error),.error_code(v.code),.ram_re(v.re),.ram_we(v.we),
    .native_tag_valid(),.native_panel(),.native_chunk());
  assign v.issue=dut.issue_fire;
  assign v.commit=dut.commit_fire;
  assign v.itag={dut.slab_tag,dut.issue_ctx};
  assign v.ctag=dut.p1_tag;
  bit corrupt_sum;
  initial if ($test$plusargs("BAD_SUM")) begin
    do @(negedge clk); while (!v.measuring || !dut.commit_fire);
    $display("INJECT sum_bit"); corrupt_sum=1;
  end
  assign v.sums=72'(corrupt_sum) ^ {dut.sums[3],dut.sums[2],dut.sums[1],dut.sums[0]};
  assign v.ram_addr=v.re ? dut.read_word : dut.write_word;
  // Negative tests corrupt one observed signal. The RTL is never edited.
  wire actual_take_r;
  assign v.take_r=actual_take_r || v.bad_take;
  r4_issuer #(.E1(1),.TK(64)) issuer(
    .clk,.rst_n(v.drst),.halt(v.halt),.want_r(v.want_r),.want_w(v.want_w),.ra(v.ra),.wa(v.wa),.wd(v.wd),
    .ready(v.ready),.rv(v.rv),.err(v.err),.take_r(actual_take_r),.take_w(v.take_w),.read_ok(v.rok),.write_ok(v.wok),
    .fault(v.fault),.fault_write(v.fault_write),.fault_addr(v.fault_addr),.quiet(v.quiet),
    .req(v.req),.write(v.wr),.addr(v.addr),.data(v.data),.a('h1000),.end_a('h1100),.b('h2000),.end_b('h2100),
    .c('h3400),.end_c('h3500),.m(16'd8),.n(16'd8),.k(16'd32),.reader_b(v.reader_b),
    .in_panel(8'd0),.in_chunk(8'd0),.write_panel(8'd0),.ra_overflow(v.overflow),.wa_overflow(1'b0),
    .rv_ambiguous(v.ambiguous),.dma_held(v.held),.dma_debt(v.debt),.dma_quiet_next(v.quiet_next),.dma_orphan(v.orphan),
    .dma_agu_bad(v.agu),.dma_diag_valid(v.diag_valid),.dma_diag_write(),.dma_diag_accepted(),.dma_diag_addr(v.diag_addr),
    .dma_diag_panel(),.dma_diag_chunk());
  a_stable: assert property (@(posedge clk) disable iff (!v.rst_n)
    v.ov && !v.ordy |=> v.ov && $stable({v.od,v.okeep,v.olast}));
  a_issue: assert property (@(posedge clk) disable iff (!v.rst_n)
    v.commit |-> $past(v.issue,2) && v.ctag==$past(v.itag,2));
  cp_core_stall: cover property (@(posedge clk) v.ov && !v.ordy);
  cp_tail: cover property (@(posedge clk) v.iv && v.ir && v.ikeep!=15);
  cp_issue: cover property (@(posedge clk) v.issue);
  cp_commit: cover property (@(posedge clk) v.commit);
  cp_bad_frame: cover property (@(posedge clk) v.error && v.code==2);
  cp_debt_reset: cover property (@(posedge clk) v.debt |=> !v.drst);
  cp_held_reset: cover property (@(posedge clk) v.held |=> !v.drst);
  cp_replacement: cover property (@(posedge clk) v.rv && v.req && v.ready);
  cp_fault: cover property (@(posedge clk) v.fault);
  cp_reader_b: cover property (@(posedge clk) v.reader_b && v.take_r && v.ready);
  cp_ambiguous: cover property (@(posedge clk) v.debt && v.rv && v.ambiguous && v.orphan);
  cp_issue_reset: cover property (@(posedge clk) v.issue |=> !v.rst_n);
  cp_output_reset: cover property (@(posedge clk) v.ov && !v.ordy |=> !v.rst_n);
  cp_bad_address: cover property (@(posedge clk) v.agu);
  cp_orphan: cover property (@(posedge clk) v.orphan);
  initial begin
    uvm_config_db#(virtual unit_bus)::set(null,"uvm_test_top","v",v);
    run_test("units_test");
  end
  initial begin repeat(2_000_000) @(posedge clk); $fatal(1,"UNIT watchdog"); end
endmodule
