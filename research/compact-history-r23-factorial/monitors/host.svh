    // Two/three normal independent images on same DUT, each with original cold sequence.
    initial begin
        string p0,p1,p2;
        integer frames;
        if (!$value$plusargs("TX=%s",p0)) $fatal(1,"missing +TX");
        frames=1;
        if ($value$plusargs("TX2=%s",p1)) frames=2;
        if ($value$plusargs("TX3=%s",p2)) begin
            if (frames!=2) $fatal(1,"need second frame");
            frames=3;
        end
        mode=0;
        limit=120000;
        for (integer j=0;j<frames;j=j+1) begin
            if (j==0) $readmemh(p0,tx);
            else if (j==1) $readmemh(p1,tx);
            else $readmemh(p2,tx);
            cold();
            send_bits(LENGTH);
            @(negedge clk);
            receive();
            $display("PASS_FRAME %0d",j);
        end
        $finish;
    end
    `include "narrow.svh"
endmodule

