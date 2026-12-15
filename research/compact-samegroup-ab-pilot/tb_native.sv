`timescale 1ns / 1ps
module tb_native #(parameter bit TEST_A_ONLY=1, TEST_OVERLAP=1);
  logic clk=0;
  always #5 clk=~clk;
  logic rst_n=0;
  logic cmd_valid=0, cmd_ready;
  logic [15:0] m=1,n=1,k=1;
  logic iv=0, ir;
  logic [31:0] idata=0;
  logic [3:0] ikeep=1;
  logic ilast=0;
  logic ov, ordy=0;
  logic [31:0] od;
  logic [3:0] okeep;
  logic olast, done, busy, error, ram_re, ram_we, native_tag_valid;
  logic [3:0] error_code;
  logic [7:0] native_panel, native_chunk;
  r4_core #(.A_ONLY(TEST_A_ONLY),.RETAIN_A(TEST_A_ONLY),.SAMEGROUP_AB(TEST_OVERLAP)) dut(.*);
  localparam bit OVER=TEST_A_ONLY && TEST_OVERLAP;
  integer aid,bid,at,bt,joins,ha,commits,holds,order_a,order_b,order_t,aborts;
  logic pending_hold=0;
  logic [36:0] held;
  always @(posedge clk) begin
    if(!rst_n) begin
      aid=0;bid=0;at=-1;bt=-1;joins=0;ha=0;commits=0;holds=0;pending_hold=0;
    end else begin
      aid=aid+1;
      if (ram_re&&ram_we) $fatal(1,"1RW collision");
      if (error || error_code!=0) $fatal(1,"core error code %0d",error_code);
      if (dut.ram_re) ha=ha+1;
      if (dut.commit_fire) commits=commits+1;
      if (OVER && dut.ab_group) begin
        if (dut.response_valid && dut.remain==0) at=aid;
        if (dut.ab_b_last) bt=aid;
        if (dut.ab_join) begin
          if (at<0 || bt<0 || dut.ab_a_after!=dut.need_a || dut.ab_b_after!=dut.need_b)
            $fatal(1,"early/missing join");
          joins=joins+1;
          if(at<bt) order_a=order_a+1;
          else if(bt<at) order_b=order_b+1;
          else order_t=order_t+1;
        end
        if (dut.b_written && (ir || dut.icount!=0)) $fatal(1,"B queue reopened");
      end
      if(pending_hold && (!ov || held!=={olast,okeep,od})) $fatal(1,"hold changed");
      pending_hold=ov&&!ordy;
      if(pending_hold) begin held={olast,okeep,od}; holds=holds+1; end
    end
  end
  task automatic clean;
    begin
      rst_n=0; cmd_valid=0;iv=0;ordy=0;ilast=0;
      repeat(3) @(negedge clk);
      if(ram_re || ram_we || ov || ir || done || busy || cmd_ready) $fatal(1,"reset external");
      if(dut.slab_valid || dut.response_valid || dut.a_started || dut.icount || dut.ocount)
        $fatal(1,"reset private liability");
      rst_n=1;
      @(negedge clk);
    end
  endtask
  task automatic send(input integer data,input bit last);
    int guard;
    begin
      iv=1;idata=data & 255;ilast=last;guard=0;
      do begin
        @(posedge clk);
        guard=guard+1;
        if(guard>100) $fatal(1,"input timeout");
      end while(!ir);
      @(negedge clk);iv=0;ilast=0;
    end
  endtask
  task automatic start_scalar(input integer aa);
    int guard;
    begin
      if(!cmd_ready) $fatal(1,"not ready");
      cmd_valid=1;
      @(posedge clk);
      if(!cmd_ready) $fatal(1,"refused command");
      @(negedge clk);cmd_valid=0;
      send(aa,0);
      guard=0;
      while(dut.state!=3) begin
        @(negedge clk); guard=guard+1; if(guard>100) $fatal(1,"B state timeout");
      end
    end
  endtask
  task automatic run_scalar(input integer aa, b, gap);
    int timeout;
    begin
      clean();start_scalar(aa);
      repeat(gap) @(negedge clk);
      send(b,1);
      timeout=0;
      while(!ov) begin
        @(negedge clk);timeout=timeout+1;if(timeout>200) $fatal(1,"output wait");
      end
      repeat(5) @(negedge clk);
      if(!ov || od!==32'(aa*b) || okeep!==15 || !olast) $fatal(1,"signed scalar");
      ordy=1;
      @(posedge clk);
      @(negedge clk);
      if(ov || !done || commits!=1 || holds<5 || ha!=(TEST_A_ONLY ? 1:2) ||
         joins!=(OVER?1:0)) $fatal(1,"bad retirement readiness");
      $display("SCALAR_PASS a=%0d b=%0d gap=%0d C=%0d hold=%0d",aa,b,gap,aa*b,holds);
    end
  endtask
  task automatic abort_before(input int which, input int gap);
    int t;
    bit hit;
    begin
      clean();start_scalar(-128);
      // Observe an ordinary pre-edge phase and assert reset before that edge.
      hit=0;
      for(t=0;t<10;t=t+1) begin
        iv=(t==gap);idata=32'h80;ilast=iv;
        #1;
        if ((which==0 && dut.response_valid && dut.remain==0 && !dut.ab_b_done) ||
            (which==1 && dut.ab_b_last && !dut.ab_a_done) ||
            (which==2 && dut.ab_join && dut.response_valid && dut.ab_b_last)) begin
          hit=1;
          rst_n=0;iv=0;ilast=0;
          break;
        end
        @(negedge clk);
      end
      if(!hit) $fatal(1,"missed reset coverage %0d",which);
      aborts=aborts+1;
      @(negedge clk);
      if (ram_re || ram_we || ov || busy || dut.response_valid || dut.icount)
        $fatal(1,"old epoch after reset");
    end
  endtask
  initial begin
    order_a=0;order_b=0;order_t=0;aborts=0;
    @(negedge clk);
    run_scalar(-128,-128,0);
    run_scalar(-128,127,1);
    run_scalar(99,-8,5);
    if(OVER) begin
      if(order_a!=1 || order_b!=1 || order_t!=1) $fatal(1,"finish orders %0d %0d %0d",order_a,order_b,order_t);
      for(int j=0;j<3;j++) begin
        abort_before(j,j==0 ? 5 : j==1 ? 0 : 1);
        run_scalar(-5, 11+j,0);
      end
    end
    $display("NATIVE_PASS overlap=%0b A_ONLY=%0b Afirst=%0d Bfirst=%0d tie=%0d aborts=%0d",OVER,TEST_A_ONLY,order_a,order_b,order_t,aborts);
    $finish;
  end
endmodule

