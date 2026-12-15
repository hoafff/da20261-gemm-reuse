    // Replace only the original host sequence. The instance, clock and
    // cold(), send_bits(), receive() tasks above are byte-identical.
    integer tagged_run, tx_count, rx_count, first_at, elapsed, low_count, trace_fd;
    // Rising-edge pin samples are just before sequential state updates.
    // Subtract one when reporting the edge producing RUN or result_valid.
    always @(posedge clk) begin
        if (!sys_rst_n) begin
            tagged_run = 0;
            first_at = 0;
            tx_count = 0;
            rx_count = 0;
            elapsed = 0;
            low_count = low_count + 1;
        end else begin
            if (load_valid || tx_count != 0) elapsed = elapsed + 1;
            if (load_valid) begin
                if (!load_ready || tx_count >= LENGTH || elapsed != tx_count+1 ||
                    $isunknown(load_data)) $fatal(1,"bad ingress");
                $fwrite(trace_fd,"%b",load_data);
                tx_count = tx_count + 1;
                if (tx_count == LENGTH) $fwrite(trace_fd,"\n");
            end
            if (boot_run && !tagged_run) tagged_run = elapsed-1;
            if (result_valid) begin
                if (!boot_run || !tagged_run) $fatal(1,"no run");
                if (first_at == 0) first_at = elapsed-1;
                if (elapsed != first_at + rx_count+1) $fatal(1,"nonconsecutive result");
                rx_count = rx_count + 1;
            end
            if (boot_error || boot_timeout || irq_gemm) $fatal(1,"unexpected status");
        end
    end
    initial begin
        mode = 0;
        limit = 100000;
        trace_fd = $fopen("ingress.bits","w");
        if (trace_fd==0) $fatal(1,"missing trace");
        for (integer j = 0; j < 3; j = j+1) begin
            if (j==1) $readmemh("B.mem",tx);
            else $readmemh("A.mem",tx);
            $display("BEGIN phase=%0d",j);
            low_count = 0;
            cold();
            if (low_count != 4) $fatal(1,"wrong reset length");
            send_bits(LENGTH);
            @(negedge clk); // mandatory low delimiter is sampled between these edges
            receive();
            if (tx_count!=131104 || tagged_run!=270369 || first_at<=tagged_run ||
                first_at>tagged_run+limit || rx_count!=65 || elapsed != first_at+65+79)
                $fatal(1,"invalid measured interval");
            $display("END phase=%0d reset_low=%0d tx=%0d run=%0d first=%0d rx=%0d ingress_to_end=%0d",
                     j,low_count,tx_count,tagged_run,first_at,rx_count,elapsed);
        end
        $fclose(trace_fd);
        $display("THREE_FRAMES_COMPLETE");
        $finish;
    end
endmodule
