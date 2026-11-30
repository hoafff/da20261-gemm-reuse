`timescale 1ns/1ps
module tb_mlp #(parameter bit A_ONLY=0,RETAIN_A=0,DMA_E1=0);
    bit clk;
    always #6 clk = !clk;
    logic reset_n=0;
    r4_soc #(.A_ONLY(A_ONLY),.RETAIN_A(RETAIN_A),.DMA_E1(DMA_E1))
        dut(.clk,.sys_rst_n(reset_n),.irq_gemm());
    int m, cpu, cycles=0, phase=0, starts=0, dones=0, print_count=0;
    int fc1a=0, fc1b=0, fc2a=0, fc2b=0, fc1w=0, fc2w=0, raw_reads=0, label_stores=0;
    int stamps[1:6], pack_writes=0;
    string ramfile, dumpfile;
    int fd;

    initial begin
        if (!$value$plusargs("IMAGE=%s",ramfile) || !$value$plusargs("DUMP=%s",dumpfile))
            $fatal(1,"missing file arguments");
        $readmemh(ramfile,dut.fabric.u_sysram.mem);
        m=dut.fabric.u_sysram.mem['hf80/4];
        cpu=dut.fabric.u_sysram.mem['hf8c/4];
        if (m<1 || m>32 || cpu<0 || cpu>3) $fatal(1,"invalid size/mode");
        fd=$fopen(dumpfile,"w");
        if (!fd) $fatal(1,"dump open failed");
        repeat(4) @(negedge clk);
        reset_n=1;
    end

    task automatic dump_words(input int base, input int count);
        for (int i=0;i<count;i++) $fdisplay(fd,"%08x",dut.fabric.u_sysram.mem[(base/4)+i]);
    endtask

    function automatic logic [7:0] mem_byte(input int addr);
        return dut.fabric.u_sysram.mem[addr/4][(addr%4)*8+:8];
    endfunction
    task automatic check_transpose(input int w, wt, k, n);
        for(int r=0;r<k;r++) for(int c=0;c<n;c++) begin
            if(mem_byte(w+r*n+c)!=mem_byte(wt+c*k+r)) $fatal(1,"packed model mismatch");
        end
    endtask
    always @(posedge clk) if (dut.rst_n) begin
        cycles++;
        if (cycles>4000000) $fatal(1,"firmware timeout");
        if (dut.launch) starts++;
        if (dut.complete) dones++;
        if (dut.fabric.cpu_access && !dut.fabric.wr && phase==1 &&
            dut.c_addr>='h2000 && dut.c_addr<'h2000+m*128) raw_reads++;
        if (dut.fabric.cpu_access && dut.fabric.wr) begin
            if (dut.c_addr>='h1000) begin
                if (!((phase==1 && dut.c_addr>='h1000 && dut.c_addr<'h1000+m*64) ||
                      (phase==3 && dut.c_addr>='h1000 && dut.c_addr<'h1000+m*32) ||
                      (phase==5 && dut.c_addr>='h3200 && dut.c_addr<'h3200+m*4) ||
                      (cpu==3 && ((phase==2 && dut.c_addr>='h3280 && dut.c_addr<'h3a80) ||
                                  (phase==4 && dut.c_addr>='h3a80 && dut.c_addr<'h3bc0))) ||
                      (cpu!=0 && ((phase==2 && dut.c_addr>='h2000 && dut.c_addr<'h2000+m*128) ||
                                  (phase==4 && dut.c_addr>='h2000 && dut.c_addr<'h2000+m*40)))))
                    $fatal(1,"unexpected data RAM write %h, phase %0d",dut.c_addr,phase);
                if (phase==5) label_stores++;
                if (cpu==3 && dut.c_addr>='h3280) begin
                    if (dut.fabric.mask!=15) $fatal(1,"not a packed-word store");
                    pack_writes++;
                end
            end
            if (dut.c_addr=='hf90) begin
                if (dut.c_wd!=phase+1 || phase>=6) $fatal(1,"bad marker");
                phase=dut.c_wd; stamps[phase]=cycles;
                if (cpu==3 && phase==3) check_transpose('h1800,'h3280,64,32);
                if (cpu==3 && phase==5) check_transpose('h3000,'h3a80,32,10);
                case(phase)
                    2: dump_words('h1000,m*16);
                    3: dump_words('h2000,m*32);
                    4: dump_words('h1000,m*8);
                    5: dump_words('h2000,m*10);
                    6: dump_words('h3200,m);
                    default: ;
                endcase
            end
            if (dut.c_addr=='hffc) begin
                if (phase!=6 || dut.c_wd>9) $fatal(1,"bad label");
                $display("LABEL %0d",dut.c_wd);
                print_count++;
            end
            if (dut.c_addr=='hff8) begin
                if (dut.c_wd || phase!=6 || print_count!=m || label_stores!=m || raw_reads!=32*m)
                    $fatal(1,"bad firmware exit %0d phase %0d raw %0d",dut.c_wd,phase,raw_reads);
                if (cpu==0 && (starts!=2 || dones!=2 || fc1w!=m*32 || fc2w!=m*10))
                    $fatal(1,"IP activity mismatch");
                if (pack_writes!=(cpu==3 ? 592 : 0)) $fatal(1,"wrong transpose traffic");
                if (cpu!=0 && (starts || dones || fc1w || fc2w || fc1a || fc2a || fc1b || fc2b))
                    $fatal(1,"CPU mode used IP");
                $display("STAGES pre=%0d fc1=%0d act=%0d fc2=%0d post=%0d total=%0d",stamps[2]-stamps[1],stamps[3]-stamps[2],stamps[4]-stamps[3],stamps[5]-stamps[4],stamps[6]-stamps[5],stamps[6]-stamps[1]);
                $display("TRAFFIC a1=%0d b1=%0d c1=%0d a2=%0d b2=%0d c2=%0d raw=%0d labels=%0d",fc1a,fc1b,fc1w,fc2a,fc2b,fc2w,raw_reads,label_stores);
                $display("PASS m=%0d cpu=%0d aonly=%0d hold=%0d e1=%0d starts=%0d dones=%0d",m,cpu,A_ONLY,RETAIN_A,DMA_E1,starts,dones);
                $fclose(fd); $finish;
            end
        end
        if (dut.fabric.dma_access) begin
            if (phase!=2 && phase!=4) $fatal(1,"DMA outside GEMM");
            if (dut.fabric.wr) begin
                if (dut.fabric.mask!=15 || dut.daddr<'h2000 ||
                    dut.daddr>='h2000+(phase==2 ? m*128 : m*40)) $fatal(1,"DMA write outside C");
                if (phase==2) fc1w++; else fc2w++;
            end else if (dut.daddr<'h1000) $fatal(1,"DMA address below operands");
            else if (phase==2 && dut.daddr<'h1000+m*64) fc1a++;
            else if (phase==2 && dut.daddr>='h1800 && dut.daddr<'h2000) fc1b++;
            else if (phase==4 && dut.daddr<'h1000+m*32) fc2a++;
            else if (phase==4 && dut.daddr>='h3000 && dut.daddr<'h3140) fc2b++;
            else $fatal(1,"DMA read outside A/B %h",dut.daddr);
        end
    end
endmodule
