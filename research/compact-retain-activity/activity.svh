// Passive monitor only; no writes to DUT, no stimulus changes.
integer trace_file, edges, start_edge, phase, nlaunch, ncomplete;
wire [7:0] csb;
wire ce = dut.u_soc.fabric.u_sysram.ce0;
wire we = dut.u_soc.fabric.u_sysram.we0;
wire [11:0] wa = dut.u_soc.fabric.u_sysram.addr0;
wire [3:0] wm = dut.u_soc.fabric.u_sysram.wmask0;
wire [31:0] wd = dut.u_soc.fabric.u_sysram.wdata0;
wire [31:0] rd = dut.u_soc.fabric.u_sysram.rdata0;
wire cpu_p0 = dut.u_soc.fabric.cpu_access;
wire dma_p0 = dut.u_soc.fabric.dma_access;
wire [1:0] owner = {dma_p0,cpu_p0};
for (genvar b=0;b<8;b++) begin : sample
    assign csb[b] = dut.u_soc.fabric.u_sysram.banks[b].ram.csb0;
end
initial begin
    trace_file = $fopen("p0.trace","w");
    if (!trace_file) $fatal(1,"trace open");
    if (dut.u_soc.A_ONLY !== 1 || dut.u_soc.DMA_E1 !== 1 ||
        dut.u_soc.reader.RETAIN_A !== dut.u_soc.RETAIN_A ||
        dut.u_soc.core.RETAIN_A !== dut.u_soc.RETAIN_A ||
        dut.u_soc.reader.TK !== 64) $fatal(1,"unexpected elaboration parameters");
    $fdisplay(trace_file,"CONFIG %0d %0d %0d %0d %0d",
        dut.u_soc.RETAIN_A,dut.u_soc.core.RETAIN_A,dut.u_soc.reader.RETAIN_A,
        dut.u_soc.A_ONLY,dut.u_soc.DMA_E1);
end
always @(posedge clk) begin
    if (!boot_run) begin
        edges=0; start_edge=0; phase=0; nlaunch=0; ncomplete=0;
    end else begin
        if (dut.u_soc.launch) begin
            if (phase!=0) $fatal(1,"more than one launch");
            start_edge=edges; phase=1; nlaunch=nlaunch+1;
            $fdisplay(trace_file,"START %0d",edges);
        end
        if (dut.u_soc.complete) begin
            if (phase!=1 || dma_p0) $fatal(1,"bad completion boundary");
            ncomplete=ncomplete+1; phase=2;
            $fdisplay(trace_file,"END %0d %0d %0d",edges,edges-start_edge,owner);
        end
        if (phase==1) begin
            if (owner==3 || ce !== (owner!=0) || ~csb !== (ce ? (8'h1 << wa[11:9]) : 8'h0))
                $fatal(1,"P0 wiring/status");
            $fdisplay(trace_file,"%0d %0d %0d %03x %x %08x %08x %02x",
                        edges-start_edge,owner,we,wa,wm,wd,rd,~csb);
        end
        if (dut.exit_fire) begin
            if (phase!=2 || nlaunch!=1 || ncomplete!=1) $fatal(1,"bad finish");
            phase=3;
            $fdisplay(trace_file,"EXIT %0d",edges);
        end
        edges=edges+1;
    end
end
final begin
    $fclose(trace_file);
end

