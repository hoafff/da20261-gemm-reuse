// Combinational contract on all 32-bit input words. Size 3 remains an adapter fault.
module compact_decode(input logic [31:0] ins);
    wire rd, wr, wb, illegal, uns;
    wire [1:0] size;
    instruction_decoder dut(.i_instr(ins),.o_mem_read(rd),.o_mem_write(wr),
        .o_reg_write(wb),.o_illegal_instr(illegal),.o_mem_size(size),.o_mem_uns(uns));
    wire [2:0] f=ins[14:12];
    always @* begin
        if (ins[6:0]==7'h03) begin
            if (f==6) assert(illegal && !rd && !wr && !wb);
            else assert(!illegal && rd && !wr && wb && size==f[1:0] && uns==f[2]);
        end else if(ins[6:0]==7'h23) begin
            if(f>=4 && f<=6) assert(illegal && !wr && !rd && !wb);
            else assert(!illegal && wr && !rd && !wb && size==f[1:0]);
        end else assert(!rd && !wr);
        cover(ins[6:0]==7'h23 && f==4 && illegal);
        cover(ins[6:0]==7'h03 && f==6 && illegal);
        cover(ins[6:0]==7'h23 && f==2 && wr);
        cover(ins[6:0]==7'h03 && f==5 && rd);
    end
endmodule
