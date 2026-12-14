// Control-only proof. No SRAM data can affect acceptance, owner, error or valid.
module r4_system_sram(input wire clk,ce0,we0,ce1,input wire [11:0] addr0,addr1,
    input wire [3:0] wmask0,input wire [31:0] wdata0,output wire [31:0] rdata0,rdata1);
    assign rdata0=0;
    assign rdata1=0;
endmodule

module compact_fabric_formal(
    input wire clk,lock,fetch_req_valid,c_valid,c_write,d_valid,d_write,
    input wire [31:0] base_a,end_a,base_b,end_b,base_c,end_c,
    input wire [31:0] c_addr,d_addr,fetch_req_addr,
    input wire [3:0] c_strb,d_strb);
    reg rst_n=0;
    always @(posedge clk) rst_n<=1;
    wire [31:0] c_wdata=0,d_wdata=0;
    wire [31:0] c_rdata,d_rdata,fetch_rsp_data;
    wire c_ready,c_rvalid,c_error,d_ready,d_rvalid,d_error,d_rsp_ambiguous;
    wire fetch_req_ready,fetch_rsp_valid,fetch_rsp_error;
    wire c_rsp_ready=rst_n;
    wire d_rsp_ready=rst_n;
    r4_fabric #(.DMA_E1(1)) dut(.*);

    function automatic inside_obj(input [31:0] addr);
        inside_obj=(addr>=base_a && addr<end_a) || (addr>=base_b && addr<end_b)
                   || (addr>=base_c && addr<end_c);
    endfunction
    wire d_allowed=lock && (d_write ? d_addr>=base_c && d_addr<end_c :
                   (d_addr>=base_a && d_addr<end_a) || (d_addr>=base_b && d_addr<end_b));
    wire d_ok=d_allowed && !(|d_addr[31:14]) && !d_addr[1:0] && d_strb==(d_write?15:0);
    wire c_ok=!(|c_addr[31:14]) && !c_addr[1:0] && (!(lock && inside_obj(c_addr))) &&
              (c_write ? |c_strb : !c_strb);
    wire f_ok=!(|fetch_req_addr[31:14]) && !fetch_req_addr[1:0] && !(lock && inside_obj(fetch_req_addr));
    wire cf=c_valid && c_ready, df=d_valid && d_ready, ff=fetch_req_valid && fetch_req_ready;
    wire collide=fetch_req_valid && f_ok &&
        ((df && d_ok && d_write && d_addr==fetch_req_addr) ||
         (cf && c_ok && c_write && c_addr==fetch_req_addr));
    reg fresh=0;
    always @(posedge clk) begin
        fresh<=rst_n;
        if (rst_n) begin
            assert(!(df && d_ok && cf && c_ok));
            assert(!d_rsp_ambiguous);
            assert(fetch_req_ready==!collide);
            if (d_valid && !d_error && !d_ready) assert(cf && c_ok && d_ok);
            if (c_valid && !c_rvalid && !c_ready) assert(df && d_ok && c_ok);
            if (fresh) begin
                assert(d_rvalid==$past(df) && d_error==$past(df && !d_ok));
                assert(c_rvalid==$past(cf) && c_error==$past(cf && !c_ok));
                assert(fetch_rsp_valid==$past(ff) && fetch_rsp_error==$past(ff && !f_ok));
                if ($past(d_valid && !d_ready && !d_error)) assert(d_ready);
                if ($past(c_valid && !c_ready && !c_rvalid)) assert(c_ready);
                cover($past(d_valid && !d_ready && !d_error) && df && d_ok && c_valid);
                cover($past(c_valid && !c_ready && !c_rvalid) && cf && c_ok && d_valid);
                cover(df && d_ok && d_rvalid && !d_error);
                cover($past(collide) && ff && f_ok && fetch_req_addr==$past(fetch_req_addr));
                cover(c_error && d_error && fetch_rsp_error);
            end
        end
    end
endmodule
