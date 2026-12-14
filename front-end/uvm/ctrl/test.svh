class ctrl_sequence extends uvm_sequence #(apb_item);
  `uvm_object_utils(ctrl_sequence)
  virtual apb_if bus;
  virtual peer_if p;
  ctrl_regs model;
  rand bit [2:0] delay_clocks;
  constraint short_delay {delay_clocks inside {[0:5]};}
  function new(string name="ctrl_sequence"); super.new(name); endfunction
  task reset_dut();
    @(negedge bus.clk); bus.rst_n=0; p.clear();
    repeat(3) @(negedge bus.clk); bus.rst_n=1;
  endtask
  task xfer(bit w, int off, bit [31:0] data=0,bit [3:0] st=0);
    apb_item b=new();
    start_item(b);
    b.wr=w; b.addr=12'(off); b.strb=st; b.data=data;
    finish_item(b);
  endtask
  task wr(int off, bit [31:0] data, bit [3:0] st=15);
    xfer(1,off,data,st);
  endtask
  task rd(int off); xfer(0,off); endtask
  task inspect();
    rd(28); rd(60); rd(64); rd(72); rd(76); rd(80); rd(96);
  endtask
  task setup_job(int m=1,n=1,k=1,wd=0);
    wr(32,m); wr(36,n); wr(40,k); wr(56,wd);
  endtask
  task sweep();
    for(int ix=0;ix<25;ix++) begin
      for(int st=0;st<16;st++) begin
        xfer(0,ix*4,0,4'(st));
        wr(ix*4,ix>=8 && ix<=14 ? 32'(model.regs[ix].get_mirrored_value()) : 0,4'(st));
      end
    end
  endtask
  task ral_test();
    uvm_status_e status;
    uvm_reg_data_t value;
    for (int i=0;i<25;i++) begin
      if (i==6) continue;
      model.regs[i].read(status,value,UVM_FRONTDOOR,model.default_map,this);
      if (status!=UVM_IS_OK || value!==64'(RESET[i]))
        `uvm_fatal("RAL_RESET",$sformatf("reg=%0d read=%h status=%0d",i,value,status))
    end
    model.regs[8].write(status,64'h12345678,UVM_FRONTDOOR,model.default_map,this);
    if (status!=UVM_IS_OK || model.regs[8].get_mirrored_value()!=64'h12345678)
      `uvm_fatal("RAL_WRITE","DIM_M mirror")
    wr(32,'h89abcdef,5);
    if (model.regs[8].get_mirrored_value()!=64'h12ab56ef)
      `uvm_fatal("RAL_BYTE","partial DIM_M mirror")
    model.regs[8].read(status,value,UVM_FRONTDOOR,model.default_map,this);
    if (status!=UVM_IS_OK || value!=64'h12ab56ef) `uvm_fatal("RAL_BYTE","readback")
    model.regs[6].write(status,0,UVM_FRONTDOOR,model.default_map,this);
    if (status!=UVM_IS_OK) `uvm_fatal("RAL_WO","COMMAND=0")
  endtask
  task collide(bit fail,bit meta,int w,bit [3:0] mask);
    fork
      p.finish_one(fail,meta);
      wr(64,w,mask);
    join
  endtask
  task irq_matrix();
    for(int i=0;i<512;i++) begin
      reset_dut();
      setup_job(); wr(68,int'(i[7:6])); wr(24,1);
      @(negedge bus.clk);
      if (this.randomize()!=1) `uvm_fatal("RAND","pause")
      repeat(int'(delay_clocks)) @(negedge bus.clk);
      collide(i[8],0,int'(i[5:4]),i[3:0]);
      rd(64); rd(72); rd(28); rd(76); rd(80);
      wr(64,int'(i[5:4]),i[3:0]); rd(64);
      wr(64,3); rd(64);
      if(i==0) begin
        for(int lane=0;lane<8;lane++) begin wr(84,lane); rd(88); rd(92); end
        sweep();
      end
    end
  endtask
  task errors_and_snapshot();
    reset_dut(); sweep();
    wr(33,1); rd('hffc); rd('h064); wr(24,3); wr(64,4); wr(68,4); wr(84,8);
    wr(24,'h100,1); wr(24,'h100,2); wr(24,1,0); inspect();
    wr(84,5); rd(92); rd(88); wr(84,2,2); rd(92); wr(84,5,1); rd(92);
    for(int i=1;i<=5;i++) begin
      reset_dut(); setup_job(8,8,8);
      case(i)
        1:wr(32,'h10001);
        2:wr(48,'h2003);
        3:wr(44,'hfffffff8);
        4:wr(52,'h1010);
        5:wr(56,4095);
      endcase
      rd(88); wr(24,1); inspect(); rd(92);
      wr(68,2); wr(68,0); wr(24,1); wr(64,2,2); rd(64); wr(64,2); rd(64);
      if (i==2) begin
        sweep(); wr(32,0); wr(24,1); inspect(); // first diagnostic is sticky
        wr(64,2); setup_job(32,32,128); wr(48,'h2000);
        p.cpu_debt=1; wr(24,1); p.cpu_debt=0;
        p.hold_input=1; wr(24,1); p.hold_input=0;
        p.block_cmd=1; wr(24,1); p.block_cmd=0;
        rd(88); wr(24,1); p.block_cmd=1; rd(92); inspect();
        wr(24,1); sweep(); p.block_cmd=0; @(negedge bus.clk);
        sweep(); wr(24,1); inspect();
        p.req=1; @(negedge bus.clk); p.req=0; p.debt=1; p.native_err=1;
        @(negedge bus.clk); p.native_err=0;
        inspect(); sweep(); p.rsp=1; @(negedge bus.clk); p.rsp=0; p.debt=0;
        inspect(); sweep(); wr(64,2); inspect();
      end
    end
  endtask
  task peer_faults();
    for(int i=0;i<6;i++) begin
      reset_dut(); setup_job(1,1,1,i==0 ? 4096 : 0);
      wr(24,1); @(negedge bus.clk);
      case(i)
        0:repeat(4096) @(negedge bus.clk);
        1:begin
          p.req=1; @(negedge bus.clk); p.req=0; p.debt=1; p.rsp=1; p.fail=1; p.meta=1;
          @(negedge bus.clk); p.debt=0; p.rsp=0; p.fail=0; p.meta=0;
        end
        2:begin p.meta=1; @(negedge bus.clk); p.meta=0; end
        3:collide(1,1,2,15);
        4:begin
          p.req=1; @(negedge bus.clk); p.req=0; p.debt=1; p.native_err=1;
          @(negedge bus.clk); p.native_err=0;
        end
        5:begin p.req=1; @(negedge bus.clk); p.req=0; p.debt=1; end
      endcase
      inspect();
    end
  endtask
  `include "boundaries.svh"
  task body();
    reset_dut();
    ral_test();
    irq_matrix();
    errors_and_snapshot();
    peer_faults();
    boundaries();
    reset_dut(); inspect();
  endtask
endclass

class ctrl_env extends uvm_env;
  `uvm_component_utils(ctrl_env)
  virtual apb_if bus;
  virtual peer_if peer;
  apb_agent apb;
  ctrl_regs regs;
  ctrl_predictor sb;
  apb_adapter adapter;
  function new(string name,uvm_component parent); super.new(name,parent); endfunction
  function void build_phase(uvm_phase phase);
    super.build_phase(phase);
    apb=apb_agent::type_id::create("apb",this);
    apb.bus=bus; apb.peer=peer;
    regs=ctrl_regs::type_id::create("regs"); regs.build();
    sb=ctrl_predictor::type_id::create("sb",this); sb.model=regs;
    adapter=apb_adapter::type_id::create("adapter");
  endfunction
  function void connect_phase(uvm_phase phase);
    regs.default_map.set_sequencer(apb.seqr,adapter);
    apb.mon.ap.connect(sb.analysis_export);
  endfunction
  function void check_phase(uvm_phase phase);
    if (adapter.tx!=27 || adapter.rx!=27)
      `uvm_fatal("RAL_COUNT",$sformatf("tx=%0d rx=%0d",adapter.tx,adapter.rx))
    $display("RAL_PASS registers=25 frontdoor=%0d",adapter.rx);
  endfunction
endclass

class ctrl_test extends uvm_test;
  `uvm_component_utils(ctrl_test)
  ctrl_env env;
  function new(string name,uvm_component parent); super.new(name,parent); endfunction
  function void build_phase(uvm_phase phase);
    super.build_phase(phase);
    env=ctrl_env::type_id::create("env",this);
    if (!uvm_config_db#(virtual apb_if)::get(this,"","bus",env.bus) ||
        !uvm_config_db#(virtual peer_if)::get(this,"","peer",env.peer))
      `uvm_fatal("CONFIG","missing control interfaces")
  endfunction
  task run_phase(uvm_phase phase);
    ctrl_sequence seq;
    phase.raise_objection(this);
    seq=ctrl_sequence::type_id::create("seq");
    seq.p=env.peer; seq.bus=env.bus; seq.model=env.regs;
    seq.start(env.apb.seqr);
    repeat(2) @(negedge env.bus.clk);
    phase.drop_objection(this);
  endtask
endclass
