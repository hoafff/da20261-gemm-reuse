`timescale 1ns/1ps
`include "uvm_macros.svh"
interface irq_bus(input bit clk);
  bit stall, armed;
  wire rst, intent, setup_w1c, access_w1c, launch, done_pulse, complete;
  wire req, ready, wr, accepted, ok, last_ack, irq, cpu_irq, sync_irq, isr;
  wire [1:0] pending,enables;
  wire problem,pending_read,status_read,panel_read,exit_seen;
  wire [31:0] data,rd,exit_data;
endinterface

package edge_pkg;
  import uvm_pkg::*;
  class edge_seq extends uvm_sequence #(uvm_sequence_item);
    `uvm_object_utils(edge_seq)
    virtual irq_bus v;
    int timing;
    function new(string name="edge_seq"); super.new(name); endfunction
    task body();
      do @(negedge v.clk); while (!(v.req && v.wr));
      v.stall=1;
      repeat(3) @(negedge v.clk);
      // Observe a genuine CPU store in the APB bridge. No bus overrides.
      do @(negedge v.clk); while (!v.intent);
      repeat(2-timing) @(negedge v.clk);
      if ((timing==0 && !v.access_w1c) || (timing==1 && !v.setup_w1c) ||
          !v.req || !v.wr || v.ready)
        `uvm_fatal("IRQ_ALIGN","missing W1C alignment or held offer")
      v.armed=1; v.stall=0;
      @(posedge v.clk);
      if (!v.accepted) `uvm_fatal("IRQ_ALIGN","write not granted at release")
    endtask
  endclass

  class edge_scoreboard extends uvm_scoreboard;
    `uvm_component_utils(edge_scoreboard)
    virtual irq_bus v;
    int timing,cycles,launches,grants,returns,native,events,irq_cycles,entries;
    int ack_cycle,event_cycle,consumed,zero_reads;
    bit expect_pending,enabled,previous_irq,delayed_irq,expect_response,finished;
    bit saw_pending,saw_status,saw_panels,late_reentry,was_rechecked;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    task run_phase(uvm_phase phase);
      forever begin
        @(posedge v.clk);
        if (!v.rst) continue;
        cycles++;
        if (v.problem) `uvm_fatal("IRQ_BUS","unexpected bus or controller error")
        if (v.pending!=={1'b0,expect_pending}) begin
          `uvm_fatal("IRQ_PENDING",$sformatf("cycle=%0d actual=%0d expected=%0d",cycles,v.pending,expect_pending))
          return; // avoid reporting the derived IRQ mismatch as another root cause
        end
        if (v.irq!==(expect_pending && enabled) || v.cpu_irq!==v.irq || v.sync_irq!==delayed_irq)
          `uvm_fatal("IRQ_LEVEL","IRQ pin, routing or two-flop synchronization")
        delayed_irq=previous_irq; previous_irq=v.irq;
        if (v.irq) irq_cycles++;
        if (v.launch) begin
          if (launches!=0 || v.enables!={1'b0,enabled}) `uvm_fatal("IRQ_START","duplicate or wrong mask")
          launches++;
        end
        if (v.done_pulse) native++;
        if (v.ok!==expect_response || v.last_ack!==expect_response || v.complete!==expect_response)
          `uvm_fatal("IRQ_COMMIT","single result did not complete on final ACK")
        if (v.ok) returns++;
        expect_response=v.accepted;
        if (v.accepted) begin
          if (!v.armed || grants!=0 || v.data!==32'hfffffffa) `uvm_fatal("IRQ_DATA","duplicate or wrong -6")
          grants++;
        end
        if (v.complete) begin
          if (events!=0 || native!=1) `uvm_fatal("IRQ_COMMIT","missing native completion")
          events++; event_cycle=cycles;
        end
        if (v.isr) begin
          if (!enabled || timing==2) `uvm_fatal("IRQ_ISR","unexpected ISR with CPU masked")
          if (entries==0 && !expect_pending) `uvm_fatal("IRQ_ISR","empty initial ISR")
          // A synchronized deassertion may trail the W1C. One subsequent
          // empty entry is legal; it must not reconsume or launch a job.
          if (entries==1 && !expect_pending && consumed==1) late_reentry=1;
          else if (entries!=0) `uvm_fatal("IRQ_ISR","more than one empty late reentry")
          entries++;
        end
        if (v.pending_read) begin
          if (v.rd!==32'(expect_pending)) `uvm_fatal("IRQ_READBACK","pending read mismatch")
          if (entries==1 && expect_pending) saw_pending=1;
          if (consumed==1 && !expect_pending) was_rechecked=1;
          if (late_reentry && !expect_pending) zero_reads++;
        end
        if (entries==1 && saw_pending && v.status_read && v.rd[2:1]==1) saw_status=1;
        if (entries==1 && saw_status && v.panel_read && v.rd=='hff000101) saw_panels=1;
        if (v.access_w1c) begin
          if (v.armed && ack_cycle==0) ack_cycle=cycles;
          if (expect_pending) begin
            if (consumed!=0 || (enabled && timing!=2 && !saw_panels))
              `uvm_fatal("IRQ_ACK","second consume or ACK before snapshot")
            consumed++;
          end
          expect_pending=0;
        end
        if (v.complete) expect_pending=1; // terminal event wins the collision
        if (v.exit_seen) begin
          if (v.exit_data!=0 || launches!=1 || grants!=1 || returns!=1 || events!=1 ||
              consumed!=1 || expect_pending || !was_rechecked || ack_cycle-event_cycle!=timing-1 ||
              (!enabled && irq_cycles!=0) || (enabled && timing==2 && irq_cycles!=1) ||
              (enabled && timing!=2 && (irq_cycles<1 || entries<1)) ||
              (late_reentry && zero_reads==0))
            `uvm_fatal("IRQ_EXIT",$sformatf("fw=%h irq=%0d entries=%0d delta=%0d ack=%0d",v.exit_data,irq_cycles,entries,ack_cycle-event_cycle,consumed))
          finished=1;
        end
      end
    endtask
  endclass

  class edge_test extends uvm_test;
    `uvm_component_utils(edge_test)
    virtual irq_bus v;
    edge_scoreboard sb;
    int mode;
    function new(string name,uvm_component parent); super.new(name,parent); endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual irq_bus)::get(this,"","v",v) ||
          !$value$plusargs("MODE=%d",mode) || mode<0 || mode>5)
        `uvm_fatal("IRQ_CONFIG","invalid mode or interface")
      sb=edge_scoreboard::type_id::create("sb",this);
      sb.v=v; sb.timing=mode%3; sb.enabled=(mode>=3);
    endfunction
    task run_phase(uvm_phase phase);
      edge_seq seq=new();
      phase.raise_objection(this);
      seq.v=v; seq.timing=sb.timing;
      seq.start(null);
      do @(negedge v.clk); while (!sb.finished);
      $display("IRQ_EDGE_PASS enabled=%0d delta=%0d pin_cycles=%0d isr=%0d consumed=%0d",
               sb.enabled,sb.ack_cycle-sb.event_cycle,sb.irq_cycles,sb.entries,sb.consumed);
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module irq_tb;
  import uvm_pkg::*;
  import edge_pkg::*;
  `include "compact_boot.svh"
  irq_bus v(clk);
  always @(v.stall) begin
    if (v.stall) force dut.fabric.dma_credit=1'b0;
    else release dut.fabric.dma_credit;
  end
  assign v.rst=dut.rst_n;
  assign v.intent=dut.cpu.u_apb_bridge.r_state==0 &&
        dut.cpu.u_apb_bridge.i_bus_wstrb==4'hf &&
        dut.cpu.u_apb_bridge.i_addr=='h40001040 && dut.cpu.u_apb_bridge.i_wdata==1;
  wire selected=dut.psel && dut.paddr=='h40001040 && dut.pwrite && dut.pstrb==15 && dut.pwd==1;
  wire read_reg=dut.psel && dut.pen && dut.pready && !dut.pwrite;
  assign v.setup_w1c=selected && !dut.pen;
  assign v.access_w1c=selected && dut.pen && dut.pready;
  assign v.pending_read=read_reg && dut.paddr=='h40001040;
  assign v.status_read=read_reg && dut.paddr=='h4000101c;
  assign v.panel_read=read_reg && dut.paddr=='h4000103c;
  assign v.rd=dut.prd;
  assign v.launch=dut.launch;
  assign v.done_pulse=dut.native_done;
  assign v.complete=dut.complete;
  assign v.req=dut.dreq;
  assign v.ready=dut.dready;
  assign v.wr=dut.dwr;
  assign v.data=dut.ddata;
  assign v.accepted=dut.fabric.dma_access && dut.fabric.wr;
  assign v.ok=dut.wr_ok;
  assign v.last_ack=dut.last_ack;
  assign v.pending=dut.control.pending;
  assign v.enables=dut.control.irq_enable;
  assign v.irq=dut.irq_gemm;
  assign v.cpu_irq=dut.cpu.i_ext_irq;
  assign v.sync_irq=dut.cpu.w_ext_irq_sync;
  assign v.isr=dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req;
  assign v.problem=dut.perr || dut.fatal_edge || dut.c_err;
  assign v.exit_seen=dut.fabric.cpu_access && dut.c_write && dut.c_addr=='hff8;
  assign v.exit_data=dut.c_wd;
  cp_before: cover property (@(posedge clk) v.access_w1c && v.armed |=> v.complete);
  cp_same: cover property (@(posedge clk) v.access_w1c && v.complete);
  cp_after: cover property (@(posedge clk) v.complete |=> v.access_w1c);
  cp_pin: cover property (@(posedge clk) v.irq);
  cp_isr: cover property (@(posedge clk) v.isr);
  cp_terminal: cover property (@(posedge clk) v.complete);
  initial begin
    uvm_config_db#(virtual irq_bus)::set(null,"uvm_test_top","v",v);
    run_test("edge_test");
  end
  initial begin repeat(30000) @(posedge clk); $fatal(1,"IRQ edge timeout"); end
endmodule
