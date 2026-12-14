  // 1x1x1 polling and IRQ jobs. A=-2, B=7, C=-14. This is a deterministic
  // observation-level sensitivity check, NOT DUT stimulus or UVM simulation.
  int pattern;
  task automatic edge_sample(input int j, input int cycle);
    observation obs;
    sample_t s;
    s='0; s.rst=1; s.m=1; s.n=1; s.k=1; s.a='h1000; s.b='h2000; s.c='h3400; s.irqen=j==0 ? 0:3;
    s.lock=cycle>=1 && cycle<=12;
    s.state=cycle==0 ? (j==0?0:3) : cycle==1 ? 1 : cycle<=12 ? 2 : 3;
    case(cycle)
      0: s.launch=1;
      1: s.start=1;
      2,5: begin
        s.req=1; s.rdy=1; s.ram=1; s.addr=cycle==2 ? 'h1000:'h2000; s.p0idx=s.addr[13:2];
      end
      3,6: begin
        s.rv=1; s.debt=1; s.rdok=1; s.reply=cycle==3 ? 'hfe:7;
      end
      4,7: begin
        s.iv=1; s.ir=1; s.ikeep=1; s.ilast=(cycle==7); s.quota=cycle==7 ? 1:0; s.idata=cycle==4 ? 'hfe:7;
      end
      10: begin s.ov=1; s.ordy=1; s.olast=1; s.okeep=15; s.odata=-14;end
      11: begin
        s.done_pulse=1; s.req=1; s.rdy=1; s.wr=1; s.ram=1; s.addr='h3400; s.data=-14;
        s.p0data=s.data; s.p0wr=1; s.p0mask=15; s.p0idx=s.addr[13:2];
      end
      12: begin s.rv=1; s.debt=1; s.wrok=1; s.pack=1; s.last_ack=1; s.stop_job=1;end
      13: begin s.pending=1; s.irq=j==1; s.isr=j==1; end
      14: begin s.pending=1; s.irq=j==1; s.w1c=1; end
      15,17,19: begin s.cpu=1; s.cpuaddr=cycle==15?'h33fc:cycle==17?'h3404:'h3400; s.p0idx=s.cpuaddr[13:2];end
      16,18,20: begin s.cpurv=1; s.cpurd=cycle==20 ? -14:'h6d0fb154; end
      21: begin s.cpu=1; s.p0wr=1; s.p0mask=15; s.cpuaddr='hf90; s.p0idx=s.cpuaddr[13:2]; s.p0data=j+1; end
      22: s.cpurv=1;
      default: ;
    endcase
    if (j==0) case (pattern)
      1: if (cycle==9) s.pending=1;
      2: if (cycle==8) s.pending=2;
      3: if (cycle==12) s.pending=1;
      4: if (cycle==0) begin s.req=1; s.rdy=1; s.ram=1; s.addr='h1000; s.p0idx=s.addr[13:2];end
      5: if (cycle==0) begin s.ov=1; s.ordy=1; s.olast=1; s.okeep=15;end
      6: if (cycle==1) s.start=0;
      7: if (cycle==8) s.start=1;
      8: if (cycle==8) s.state=1;
      9: if (cycle==13) s.state=0;
     10: if (cycle==0) s.last_ack=1;
     11: if (cycle==5) begin s.addr='h2004; s.p0idx=s.addr[13:2];end
     12: if (cycle==10) s.odata=-15;
     13: if (cycle==14) s.pending=0;
     14: if (cycle==19) s.rdok=1;
     15: if (cycle==13) s.start=1;
     16: if (cycle==1) begin s.iv=1; s.ir=0; s.ikeep=1; s.idata='hfe; end
     17: if (cycle==0) s.stop_job=1;
     18: if (cycle==1) begin s.start=0; s.state=1; end
      default: ;
    endcase
    obs.s=s; if(!failed) write(obs);
  endtask
  initial begin
    string plan_file;
    observation t;
    if (!$value$plusargs("PLAN=%s",plan_file)) $fatal;
    if (!$value$plusargs("CASE=%d",pattern)) $fatal;
    fd=$fopen(plan_file,"r"); if (fd==0 || $fscanf(fd,"%d",expected_jobs)!=1) $fatal;
    for (int j=0;j<2;j++) begin
      if(pattern==18) begin
        edge_sample(j,0);
        if(j==0) edge_sample(j,1); // synthetic delay, not natural E1 timing (SPEC section 8)
        pattern=0;
        for (int i=1;i<23;i++) edge_sample(j,i);
      end else begin
        for (int i=0;i<23;i++) edge_sample(j,i);
      end
    end
    t.s='0; t.s.rst=1; t.s.state=3; t.s.cpu=1; t.s.p0wr=1; t.s.p0mask=15; t.s.cpuaddr='hff8; if(!failed) write(t);
    if (!failed) begin
      if (checked!=2 || irqs!=1 || !finished || waiting_cpu || active || cpu_reply) $fatal;
      $display("SAMPLE_ACCEPT checked=%0d irqs=%0d",checked,irqs);
    end
    $finish;
  end
endmodule
