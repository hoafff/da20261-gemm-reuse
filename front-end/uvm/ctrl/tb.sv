`timescale 1ns/1ps
module tb;
  import uvm_pkg::*;
  import ctrl_pkg::*;
  bit clk;
  always #5 clk=!clk;
  apb_if bus(clk);
  peer_if p(clk);
  wire [31:0] addr=p.write_op ? 'h3000 : 'h1000;
  r4_control #(.EXPERIMENT(1)) dut (
    .clk, .rst_n(bus.rst_n), .sel(bus.sel), .enable(bus.enable), .wr(bus.wr),
    .addr(bus.addr), .wd(bus.wd), .strb(bus.strb), .rd(bus.rd), .ready(bus.ready),
    .err(bus.err), .irq(p.irq), .m(p.m), .n(p.n), .k(p.k), .a(p.a), .b(p.b), .c(p.c),
    .end_a(p.ea), .end_b(p.eb), .end_c(p.ec), .cmd(p.cmd), .live(p.live),
    .lock(p.locked), .halt(p.halt), .launch(p.launch), .complete(p.complete), .fatal_edge(p.fatal),
    .cmd_ready(!p.done && !p.block_cmd), .core_busy(1'b0), .native_done(p.done),
    .native_err(p.native_err), .native_code(p.native_err ? 4'd2 : 4'd0),
    .quiet(!p.req && !p.debt), .cpu_debt(p.cpu_debt), .slot_full((p.req||p.debt)&&p.write_op),
    .reader_end(p.reader_end), .reader_b(1'b0), .in_panel('0), .in_chunk('0),
    .infire(p.in_fire), .outfire(p.last_out), .olast(p.last_out), .in_stall(p.hold_input),
    .out_stall(1'b0), .ikeep(4'hf), .okeep(4'hf), .dreq(p.req), .dready(1'b1),
    .dwr(p.write_op), .drv(p.rsp), .data_fault(p.fail), .fault_write(p.fail && p.write_op),
    .fault_addr(addr), .meta_bad(p.meta), .last_ack(p.rsp && p.write_op && !p.fail),
    .panel_ack(p.rsp && p.write_op && !p.fail), .committed(p.committed),
    .dma_held(1'b0), .dma_debt(p.debt), .dma_quiet_next(!p.req && (!p.debt || p.rsp)),
    .dma_orphan(p.orphan), .dma_agu_bad(p.agu), .dma_diag_valid(p.req||p.debt||p.agu),
    .dma_diag_write(p.write_op), .dma_diag_accepted(p.debt), .dma_diag_addr(addr),
    .dma_diag_panel('0), .dma_diag_chunk(p.write_op?'1:'0), .stream_panel('0),
    .native_tag_valid(1'b0), .native_panel('0), .native_chunk('0)
  );

  wire access=bus.sel && bus.enable && bus.ready;
  wire w1c=access && bus.wr && bus.addr=='h040 && bus.strb[0] && !bus.err;
  a_setup: assert property (@(posedge clk) disable iff (!bus.rst_n)
    bus.sel && !bus.enable |=> access && $stable({bus.wr,bus.addr,bus.strb,bus.wd}));
  a_launch: assert property (@(posedge clk) disable iff (!bus.rst_n)
    p.launch |-> access && bus.wr && !bus.err && bus.addr=='h018);
  a_hold: assert property (@(posedge clk) disable iff (!bus.rst_n)
    p.cmd && p.block_cmd |=> p.cmd && $stable({p.m,p.n,p.k,p.a,p.b,p.c}));
  a_fatal: assert property (@(posedge clk) disable iff (!bus.rst_n)
    p.fatal |-> !p.complete);
  cp_done_clear: cover property (@(posedge clk) w1c && bus.wd[0] && p.complete);
  cp_error_clear: cover property (@(posedge clk) w1c && bus.wd[1] && p.fatal);
  cp_cmd_hold: cover property (@(posedge clk) p.cmd && p.block_cmd);
  cp_drain: cover property (@(posedge clk) p.halt && p.debt);
  cp_agu: cover property (@(posedge clk) p.fatal && p.agu);
  cp_orphan: cover property (@(posedge clk) p.fatal && p.orphan && p.rsp);
  cp_input: cover property (@(posedge clk) p.live && p.in_fire);
  initial begin
    uvm_config_db#(virtual apb_if)::set(null,"uvm_test_top","bus",bus);
    uvm_config_db#(virtual peer_if)::set(null,"uvm_test_top","peer",p);
    run_test("ctrl_test");
  end
  initial #5000000 $fatal(1,"CTRL_TIMEOUT");
endmodule
