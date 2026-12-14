`timescale 1ns/1ps
module dot_tb;
  import uvm_pkg::*;
  import dot_pkg::*;
  `include "compact_boot.svh"
  dot_bus bus(clk);
  assign bus.s.rst = dut.rst_n;
  assign bus.s.launch = dut.launch;
  assign bus.s.start = dut.start_streams;
  assign bus.s.stop_job = dut.complete;
  assign bus.s.fatal = dut.fatal_edge;
  assign bus.s.lock = dut.lock;
  assign bus.s.halt = dut.halt;
  assign bus.s.state = dut.control.state;
  assign bus.s.err_info = dut.control.err_info;
  assign bus.s.m = dut.m;
  assign bus.s.n = dut.n;
  assign bus.s.k = dut.k;
  assign bus.s.a = dut.a;
  assign bus.s.b = dut.b;
  assign bus.s.c = dut.c;
  assign bus.s.pending = dut.control.pending;
  assign bus.s.irqen = dut.control.irq_enable;
  assign bus.s.irq = dut.irq;
  assign bus.s.isr = dut.cpu.w_hz_trap_taken&&dut.cpu.w_csr_int_req;
  assign bus.s.pbad = dut.perr;
  assign bus.s.w1c = dut.psel&&dut.pen&&dut.pready&&dut.pwrite&&dut.paddr==32'h40001040&&dut.pstrb[0]&&dut.pwd==1;
  assign bus.s.code = dut.control.err_code;
  assign bus.s.err_addr = dut.control.err_addr;
  assign bus.s.iv = dut.iv;
  assign bus.s.ir = dut.ir;
  assign bus.s.idata = dut.id;
  assign bus.s.ikeep = dut.ik;
  assign bus.s.ilast = dut.ilast;
  assign bus.s.ov = dut.ov;
  assign bus.s.ordy = dut.ordy;
  assign bus.s.odata = dut.od;
  assign bus.s.okeep = dut.ok;
  assign bus.s.olast = dut.olast;
  assign bus.s.done_pulse = dut.native_done;
  assign bus.s.quota = dut.quota;
  assign bus.s.req = dut.dreq;
  assign bus.s.rdy = dut.dready;
  assign bus.s.wr = dut.dwr;
  assign bus.s.addr = dut.daddr;
  assign bus.s.data = dut.ddata;
  assign bus.s.held = dut.dma_held;
  assign bus.s.debt = dut.dma_debt;
  assign bus.s.rv = dut.drv;
  assign bus.s.err = dut.derr;
  assign bus.s.rdok = dut.rd_ok;
  assign bus.s.wrok = dut.wr_ok;
  assign bus.s.reply = dut.dread;
  assign bus.s.pack = dut.panel_ack;
  assign bus.s.last_ack = dut.last_ack;
  assign bus.s.ram = dut.fabric.dma_access;
  assign bus.s.p0idx = dut.fabric.word_index;
  assign bus.s.p0data = dut.fabric.wd;
  assign bus.s.p0wr = dut.fabric.wr;
  assign bus.s.p0mask = dut.fabric.mask;
  assign bus.s.cpu = dut.fabric.cpu_access;
  assign bus.s.contention = dut.fabric.p0_free && dut.fabric.cpu_wants_ram && dut.fabric.dma_wants_ram;
  assign bus.s.cpuaddr = dut.c_addr;
  assign bus.s.cpurd = dut.c_rd;
  assign bus.s.cpurv = dut.c_rv;
  assign bus.s.cpuerr = dut.c_err;

  // A stall denies grants, never suppresses an already-owned response.
  always @(bus.stall) begin
    if (bus.stall) force dut.fabric.dma_credit = 1'b0;
    else release dut.fabric.dma_credit;
  end

  // Injection points are net-level overrides in this simulation only.
  initial begin
    int inject;
    if (!$value$plusargs("INJECT=%d",inject)) inject = 0;
    wait (dut.rst_n);
    case (inject)
      1: begin
        do @(negedge clk); while (!(dut.ov && dut.ordy));
        $display("INJECT core_value");
        force dut.od = 32'h7fc0ffee; // outside all legal INT8 sums
      end
      2: begin
        do @(negedge clk); while (!(dut.wr_want && dut.dreq && dut.dwr));
        $display("INJECT dma_order");
        force dut.wa = 32'h3404;
      end
      3: begin
        do @(posedge clk); while (!(dut.fabric.cpu_access && !dut.fabric.wr && dut.c_addr=='h3400));
        @(negedge clk);
        $display("INJECT cpu_readback");
        force dut.c_rd = 32'h7fc0ffee;
      end
      4,5,8: begin
        do @(negedge clk); while (!(dut.drv && dut.dma_debt && dut.dma_diag_write==(inject==5) &&
                                    (inject!=8 || dut.dma_diag_addr=='h2000)));
        $display("INJECT response_error=%0d",inject);
        force dut.derr = 1'b1;
        @(negedge clk);
        release dut.derr;
      end
      6: begin
        do @(negedge clk); while (!(dut.iv && dut.ir && dut.quota==0));
        $display("INJECT early_quota");
        force dut.quota = 7'd1;
      end
      7: begin
        do @(posedge clk); while (!(dut.ov && dut.ordy && dut.olast));
        @(negedge clk);
        $display("INJECT lost_done");
        force dut.native_done = 1'b0;
      end
      default: ;
    endcase
  end

  a_hold: assert property (@(posedge clk) disable iff (!dut.rst_n)
    dut.dreq && !dut.dready |=> dut.dreq && $stable({dut.dwr,dut.daddr,dut.ddata}));
  a_input_hold: assert property (@(posedge clk) disable iff (!dut.rst_n || dut.native_cancel)
    dut.iv && !dut.ir |=> dut.iv && $stable({dut.id,dut.ik,dut.ilast}));
  cp_contention: cover property (@(posedge clk) bus.s.contention);
  cp_input_hold: cover property (@(posedge clk) dut.iv && !dut.ir);
  cp_output_hold: cover property (@(posedge clk) dut.ov && !dut.ordy);
  a_stream_hold: assert property (@(posedge clk) disable iff (!dut.rst_n || dut.halt || dut.fatal_edge)
    dut.ov && !dut.ordy |=> dut.ov && $stable({dut.od,dut.ok,dut.olast}));
  cp_stall_read: cover property (@(posedge clk) dut.dreq && !dut.dready && !dut.dwr);
  cp_stall_write: cover property (@(posedge clk) dut.dreq && !dut.dready && dut.dwr);
  cp_overlap: cover property (@(posedge clk) dut.drv && dut.dreq && dut.dready);
  cp_tail: cover property (@(posedge clk) dut.iv && dut.ir && dut.ik!=15);
  cp_int_taken: cover property (@(posedge clk) dut.cpu.w_hz_trap_taken && dut.cpu.w_csr_int_req);
  cp_complete: cover property (@(posedge clk) dut.complete);
  cp_response_error: cover property (@(posedge clk) dut.drv && dut.derr && dut.fatal_edge);
  initial begin
    uvm_config_db#(virtual dot_bus)::set(null,"uvm_test_top","bus",bus);
    run_test("dot_test");
  end
  initial begin
    repeat(5_000_000) @(posedge clk);
    $fatal(1,"UVM cycle limit");
  end
endmodule
