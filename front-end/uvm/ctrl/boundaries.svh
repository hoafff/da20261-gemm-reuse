  task boundaries();
    for (int kind=0; kind<2; kind++) begin
      reset_dut(); setup_job(); wr(24,1); @(negedge bus.clk);
      p.agu=kind==0; p.orphan=kind==1; p.rsp=p.orphan; p.fail=p.orphan;
      @(negedge bus.clk); p.clear(); inspect();
    end
    for (int lim=4096; lim<=8192; lim*=2)
      for (int mode=0; mode<3; mode++) begin
        reset_dut(); setup_job(4,4,4,lim); wr(24,1); @(negedge bus.clk);
        p.req=1; @(negedge bus.clk); p.req=0; p.debt=1;
        repeat(lim-1) @(negedge bus.clk);
        p.rsp=(mode!=2); p.fail=(mode==1);
        @(negedge bus.clk); p.rsp=0; p.fail=0; p.debt=(mode==2);
        inspect();
        if (p.debt) begin
          p.rsp=1; @(negedge bus.clk); p.rsp=0; p.debt=0; inspect();
        end
        $display("WD_CHECK limit=%0d outcome=%0d",lim,mode);
      end
    reset_dut(); setup_job(4,4,4,0); wr(24,1); @(negedge bus.clk);
    repeat(8193) @(negedge bus.clk); rd(96);
    p.in_fire=1; @(negedge bus.clk); p.in_fire=0;
    wr(84,3); rd(88); rd(92);
  endtask
