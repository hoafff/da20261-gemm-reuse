module compare(input wire clk);
    (* anyseq *) reg ce0, we0, ce1;
    (* anyseq *) reg [11:0] addr0,addr1;
    (* anyseq *) reg [255:0] raw0,raw1;
    wire [31:0] qa0,qa1,qb0,qb1,ha0,ha1,hb0,hb1;
    wire [2:0] ba0,ba1,bb0,bb1;
    wire ra0,ra1,rb0,rb1;
    reference_ram a(.clk,.ce0,.we0,.ce1,.addr0,.addr1,.wmask0(4'd0),.wdata0(32'd0),.raw0,.raw1,
        .rdata0(qa0),.rdata1(qa1),.observe0(ra0),.observe1(ra1),.select0(ba0),.select1(ba1),.save0(ha0),.save1(ha1));
    candidate_ram b(.clk,.ce0,.we0,.ce1,.addr0,.addr1,.wmask0(4'd0),.wdata0(32'd0),.raw0,.raw1,
        .rdata0(qb0),.rdata1(qb1),.observe0(rb0),.observe1(rb1),.select0(bb0),.select1(bb1),.save0(hb0),.save1(hb1));
    always @* begin
        if ($initstate) begin
            assume(ra0==rb0 && ra1==rb1 && ba0==bb0 && ba1==bb1);
            assume(ha0==hb0 && ha1==hb1);
        end
        assert(ra0==rb0 && ra1==rb1);
        assert((!ra0 || ba0==bb0) && (!ra1 || ba1==bb1));
        assert(ha0==hb0 && ha1==hb1);
        assert(qa0==qb0 && qa1==qb1);
    end
endmodule
