`timescale 1ns/1ps
module tb_macro_ports;
    bit clk;
    always #5 clk = !clk;
    bit ore, owe, ce0, we0, ce1;
    bit [6:0] oa;
    bit [11:0] a0, a1;
    bit [3:0] mask;
    logic [31:0] wd, oq, q0, q1, a, b;
    logic signed [17:0] sum;
    r4_operand_sram op(.clk,.re(ore),.we(owe),.addr(oa),.wmask(mask),.wdata(wd),.rdata(oq));
    r4_system_sram sys(.clk,.ce0,.we0,.addr0(a0),.wmask0(mask),.wdata0(wd),.rdata0(q0),
                      .ce1,.addr1(a1),.rdata1(q1));
    r4_dot4 dot4(.a,.b,.sum);

    task automatic tick;
        @(posedge clk); #1;
    endtask
    task automatic check_dot(input logic [31:0] x, y);
        int expect_sum, lhs, rhs;
        a=x; b=y; #1;
        expect_sum=0;
        for (int i=0; i<4; i++) begin
            lhs=int'($signed(x[8*i+:8]));
            rhs=int'($signed(y[8*i+:8]));
            expect_sum+=lhs*rhs;
        end
        if (int'($signed(sum)) !== expect_sum)
            $fatal(1,"Dot4 a=%h b=%h expected=%0d got=%0d", x, y, expect_sum, sum);
    endtask

    initial begin
        logic [31:0] word_expected, old_word, prng;
        // Initialize two different words. Exercise both end addresses and simultaneous disjoint ports.
        @(negedge clk);
        oa=0; a0=0; ce0=1; we0=1; owe=1; mask='1; wd=32'h97e62358; tick();
        oa=127; a0=4095; ce1=1; a1=0; wd=32'h01234567; tick();
        if(q1!==32'h97e62358) $fatal(1,"P1 independent read during P0 write");
        ce1=0; a1=4095; we0=0; owe=0; ore=1; tick();
        if({oq,q0,q1}!=={32'h01234567,32'h01234567,32'h97e62358}) $fatal(1,"registered return");
        word_expected=32'h01234567;
        for(int m=0; m<16; m++) begin
            mask=4'(m); wd=32'h9b175aec ^ (32'h11111111*m);
            owe=1; we0=1; ore=0;
            old_word=word_expected;
            for(int lane=0; lane<4; lane++)
                if(mask[lane]) word_expected[8*lane+:8]=wd[8*lane+:8];
            tick();
            if(oq!==old_word || q0!==old_word || q1!==32'h97e62358) $fatal(1,"Q hold on write");
            we0=0; owe=0; ore=1; tick();
            if(oq!==word_expected || q0!==word_expected) $fatal(1,"mask %h",mask);
        end
        ce0=0; ore=0; oa=0; a0=0; ce1=1; a1=4095; tick();
        if(oq!==word_expected || q0!==word_expected || q1!==word_expected) $fatal(1,"idle hold or P1");
        ce0=1; a0=0; a1=0; tick();
        if(q0!==32'h97e62358 || q1!==32'h97e62358) $fatal(1,"dual read");
        check_dot('h80808080,'h80808080);
        check_dot('h80808080,'h7f7f7f7f);
        check_dot('h7f7f7f7f,'h7f7f7f7f);
        check_dot('hff010080,'hff00ff01);
        prng=32'h20261;
        for(int i=0; i<256; i++) begin
            logic [31:0] x;
            prng=prng*32'd1664525+32'd1013904223; x=prng;
            prng=prng*32'd1664525+32'd1013904223;
            check_dot(x,prng);
        end
        $display("MACRO_PORTS_PASS masks=16 dot_vectors=260 dual_read=1 disjoint_rw=1");
        $finish;
    end
endmodule
