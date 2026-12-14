// The host verifies the entire architectural readback, not just fw exit.
function void check_cpu(sample_t s);
  if (cpu_reply && (!s.cpurv || s.cpurd!==expect_cpu))
    `uvm_fatal("SOC_READBACK",$sformatf("job=%0d rd=%08x expected=%08x",jobs,s.cpurd,expect_cpu))
  cpu_reply=0;
  if (s.isr) begin
    if (!waiting_cpu || mode==0 || clears!=0 || interrupts!=0)
      `uvm_fatal("SOC_ISR","unexpected interrupt entry")
    interrupts++; irqs++;
  end
  if (waiting_cpu && !s.stop_job) begin
    if (s.pending!==(clears==0 ? 2'd1:2'd0) || s.irq!==(mode==1 && clears==0))
      `uvm_fatal("SOC_PENDING","DONE pending or IRQ level does not match W1C")
    if (s.w1c) clears++;
  end else if (s.w1c || s.irq) `uvm_fatal("SOC_W1C","interrupt or clear outside completion")
  if (s.cpu && !s.p0wr && s.cpuaddr>='h33fc && s.cpuaddr<='h3400+4*size) begin
    if (!waiting_cpu || s.lock || s.stop_job) `uvm_fatal("SOC_LOCK","early CPU read")
    if (s.cpuaddr=='h33fc && !seen_lo) begin
      expect_cpu='h6d0fb154; seen_lo=1;
    end else if (s.cpuaddr=='h3400+4*size && !seen_hi) begin
      expect_cpu='h6d0fb154; seen_hi=1;
    end else begin
      if (reads>=size || s.cpuaddr!='h3400+4*reads)
        `uvm_fatal("SOC_CPU_ORDER","duplicate or out-of-order C read")
      expect_cpu=result[reads]; reads++;
    end
    cpu_reply=1;
  end
  if (s.cpu && s.p0wr && s.cpuaddr=='hf90 && s.p0data!=0) begin
    if (!waiting_cpu || s.p0data!=jobs || reads!=size || cpu_reply || !seen_lo || !seen_hi ||
        interrupts!=mode || clears!=1 || s.pending!=0 || s.p0mask!=15)
      `uvm_fatal("SOC_MARKER",$sformatf("job=%0d reads=%0d clears=%0d",jobs,reads,clears))
    checked++; waiting_cpu=0;
    $display("JOB %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
              m,n,k,mode,nread,idx_in,nwrite,acks,stalls_r,stalls_w);
  end
  if (s.cpu && s.p0wr && s.cpuaddr=='hff8) begin
    if (s.p0data!=0 || s.p0mask!=15 || finished)
      `uvm_fatal("SOC_EXIT",$sformatf("firmware code=%0d",s.p0data))
    finished=1;
  end
endfunction
