  // Full VT-WRITE stress differs from the short smoke: block only the last
  // write of *each* panel, for exactly three edges. Never force an ACK.
  class stress_seq extends uvm_sequence #(uvm_sequence_item);
    `uvm_object_utils(stress_seq)
    virtual dot_bus bus;
    function new(string name="stress_seq"); super.new(name); endfunction
    task body();
      int number,m,n,end_r,end_c,target,delayed;
      number=0;
      forever begin
        do @(negedge bus.clk); while (!(bus.s.rst && bus.s.start));
        number++;
        if ((number-1)%4<2) continue;
        m=int'(bus.s.m); n=int'(bus.s.n); delayed=0;
        for(int r=0;r<m;r+=8) begin
          end_r=(r+8<m ? r+8:m)-1;
          for(int c=0;c<n;c+=8) begin
            end_c=(c+8<n ? c+8:n)-1;
            target='h3400+4*(end_r*n+end_c);
            do @(negedge bus.clk); while (!(bus.s.req && bus.s.wr && bus.s.addr==target));
            bus.stall=1;
            repeat(3) begin
              @(posedge bus.clk);
              if (!bus.s.req || bus.s.rdy || !bus.s.wr || bus.s.addr!=target ||
                  bus.s.stop_job || bus.s.pack)
                `uvm_fatal("PANEL_DELAY","changed address or premature ACK")
            end
            @(negedge bus.clk); bus.stall=0;
            do @(posedge bus.clk); while (!(bus.s.req && bus.s.rdy));
            if (!bus.s.wr || bus.s.addr!=target)
              `uvm_fatal("PANEL_RELEASE","wrong write resumed")
            delayed++;
          end
        end
        $display("DELAYED job=%0d panels=%0d cycles=%0d",number,delayed,delayed*3);
      end
    endtask
  endclass
