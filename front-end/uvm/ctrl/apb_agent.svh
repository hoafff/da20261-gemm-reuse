class apb_item extends uvm_sequence_item;
  `uvm_object_utils(apb_item)
  bit wr;
  bit [11:0] addr;
  bit [31:0] data;
  bit [3:0] strb;
  logic err;
  function new(string name="apb_item"); super.new(name); endfunction
endclass

class apb_driver extends uvm_driver #(apb_item);
  `uvm_component_utils(apb_driver)
  virtual apb_if bus;
  function new(string name,uvm_component parent); super.new(name,parent); endfunction
  task run_phase(uvm_phase phase);
    forever begin
      seq_item_port.get_next_item(req);
      @(negedge bus.clk);
      bus.sel=1; bus.enable=0; bus.wr=req.wr; bus.addr=req.addr;
      bus.wd=req.wr ? req.data : 0; bus.strb=req.strb;
      @(negedge bus.clk); bus.enable=1;
      do @(posedge bus.clk); while (!bus.ready);
      req.err=bus.err;
      if (!req.wr) req.data=bus.rd;
      @(negedge bus.clk); bus.idle();
      seq_item_port.item_done();
    end
  endtask
endclass

// Snapshot once per edge, including edges with no bus activity. This avoids
// races between two analysis ports for a simultaneous W1C and interrupt.
class ctrl_obs extends uvm_sequence_item;
  `uvm_object_utils(ctrl_obs)
  logic rst_n,sel,enable,wr,ready,err,irq,cmd,live,locked,halt,launch,complete,fatal;
  logic block_cmd,cpu_debt,last_out,done,reader_end,req,rsp,debt,fail,write_op,meta,native_err,hold_input,agu,orphan,in_fire;
  logic [11:0] addr;
  logic [3:0] strb;
  logic [31:0] wd,rd,a,b,c,ea,eb,ec;
  logic [15:0] m,n,k;
  function new(string name="ctrl_obs"); super.new(name); endfunction
endclass

class ctrl_monitor extends uvm_monitor;
  `uvm_component_utils(ctrl_monitor)
  virtual apb_if bus;
  virtual peer_if p;
  uvm_analysis_port #(ctrl_obs) ap;
  function new(string name,uvm_component parent); super.new(name,parent); ap=new("ap",this); endfunction
  task run_phase(uvm_phase phase);
    ctrl_obs t;
    forever begin
      @(posedge bus.clk);
      t=new();
      t.rst_n=bus.rst_n; t.sel=bus.sel; t.enable=bus.enable; t.wr=bus.wr;
      t.ready=bus.ready; t.err=bus.err; t.addr=bus.addr; t.strb=bus.strb; t.wd=bus.wd; t.rd=bus.rd;
      t.irq=p.irq; t.cmd=p.cmd; t.live=p.live; t.locked=p.locked;
      t.halt=p.halt; t.launch=p.launch; t.complete=p.complete; t.fatal=p.fatal;
      t.m=p.m; t.n=p.n; t.k=p.k; t.a=p.a; t.b=p.b; t.c=p.c; t.ea=p.ea; t.eb=p.eb; t.ec=p.ec;
      t.block_cmd=p.block_cmd; t.cpu_debt=p.cpu_debt; t.last_out=p.last_out; t.done=p.done;
      t.reader_end=p.reader_end; t.req=p.req; t.rsp=p.rsp; t.debt=p.debt;
      t.fail=p.fail; t.write_op=p.write_op; t.meta=p.meta; t.native_err=p.native_err; t.hold_input=p.hold_input;
      t.agu=p.agu; t.orphan=p.orphan; t.in_fire=p.in_fire;
      ap.write(t);
    end
  endtask
endclass

class apb_agent extends uvm_agent;
  `uvm_component_utils(apb_agent)
  virtual apb_if bus;
  virtual peer_if peer;
  uvm_sequencer #(apb_item) seqr;
  apb_driver drv;
  ctrl_monitor mon;
  function new(string name,uvm_component parent); super.new(name,parent); endfunction
  function void build_phase(uvm_phase phase);
    super.build_phase(phase);
    mon=ctrl_monitor::type_id::create("mon",this);
    mon.bus=bus; mon.p=peer;
    if (is_active==UVM_ACTIVE) begin
      seqr=new("seqr",this);
      drv=apb_driver::type_id::create("drv",this); drv.bus=bus;
    end
  endfunction
  function void connect_phase(uvm_phase phase);
    if (is_active==UVM_ACTIVE) drv.seq_item_port.connect(seqr.seq_item_export);
  endfunction
endclass
