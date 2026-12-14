`timescale 1ns/1ps
// Addresses at this boundary are byte offsets within the 4 KiB window.
interface apb_if(input bit clk);
  bit rst_n, sel, enable, wr;
  bit [11:0] addr;
  bit [31:0] wd;
  bit [3:0] strb;
  wire [31:0] rd;
  wire ready, err;
  task automatic idle();
    sel=0; enable=0; wr=0; addr=0; wd=0; strb=0;
  endtask
endinterface

interface peer_if(input bit clk);
  bit block_cmd, cpu_debt, last_out, done, reader_end;
  bit req, rsp, debt, fail, write_op, meta, native_err, hold_input, agu, orphan, in_fire;
  bit [4:0] committed;
  wire irq, cmd, live, locked, halt, launch, complete, fatal;
  wire [15:0] m,n,k;
  wire [31:0] a,b,c,ea,eb,ec;
  task automatic clear();
    block_cmd=0; cpu_debt=0; last_out=0; done=0; reader_end=0;
    req=0; rsp=0; debt=0; fail=0; write_op=0; meta=0; native_err=0; hold_input=0; agu=0; orphan=0; in_fire=0;
    committed=0;
  endtask
  // Writer has exactly one word to retire. The APB sequence starts its
  // transfer on the next falling edge, coincident with the request.
  task automatic finish_one(input bit error_rsp, input bit collide_meta);
    reader_end=1; last_out=1;
    @(negedge clk);
    last_out=0; done=1; req=1; write_op=1;
    @(negedge clk);
    req=0; done=0; debt=1; rsp=1; fail=error_rsp; meta=collide_meta;
    @(negedge clk);
    rsp=0; fail=0; debt=0; meta=0; write_op=0;
    committed=error_rsp || collide_meta ? 0 : 1;
  endtask
endinterface
