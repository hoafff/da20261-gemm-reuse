module apb_bridge_phase(input wire clk);
    reg rst_n = 0;
    always @(posedge clk) rst_n <= 1;

    (* anyseq *) reg rd, ready, error;
    (* anyseq *) reg [3:0] strobes;
    (* anyseq *) reg [31:0] addr, data, rdata;
    wire sel, enable, wr, cpu_ready, bus_error;
    wire [3:0] mask;
    wire [31:0] paddr, wdata, cpu_rdata;
    apb_bridge bridge(
        .i_clk(clk), .i_rst_n(rst_n), .i_bus_read(rd), .i_bus_wstrb(strobes),
        .i_addr(addr), .i_wdata(data), .o_cpu_rdata(cpu_rdata), .o_dmem_ready(cpu_ready),
        .o_bus_error(bus_error), .o_apb_paddr(paddr), .o_apb_pwrite(wr), .o_apb_pstrb(mask),
        .o_apb_psel(sel), .o_apb_penable(enable), .o_apb_pwdata(wdata),
        .i_apb_prdata(rdata), .i_apb_pready(ready), .i_apb_pslverr(error)
    );

    reg past_valid = 0;
    reg previous_direction = 0;
    reg completed = 0;
    reg waited = 0;
    wire request = rd || |strobes;
    always @(posedge clk) begin
        past_valid <= 1;
        if (rst_n) begin
            assert(!enable || sel);
            if (sel) assert(wr == (|mask));
            assert(bus_error == (sel && enable && ready && error));
            assert(cpu_ready == ((!sel && !request) || (sel && enable && ready)));
            if (past_valid && $past(rst_n)) begin
                if ($past(!sel)) begin
                    assert(sel == $past(request) && !enable);
                    if (sel) assert({wr, mask, paddr, wdata} ==
                                    $past({(|strobes), strobes, addr, data}));
                end
                if ($past(sel && (!enable || !ready))) begin
                    assert(sel && enable);
                    stable_access: assert($stable({wr, mask, paddr, wdata}));
                end
                if ($past(sel && enable && ready)) assert(!sel && !enable);
            end
            idle_read: cover(!sel && !wr);
            idle_write: cover(!sel && wr);
            setup_read: cover(sel && !enable && !wr);
            setup_write: cover(sel && !enable && wr);
            access_read: cover(enable && !wr && ready);
            access_write: cover(enable && wr && ready);
            if (enable && !ready) waited <= 1;
            if (enable && ready) begin
                after_wait: cover(waited);
                read_then_write: cover(completed && !previous_direction && wr);
                write_then_read: cover(completed && previous_direction && !wr);
                waited <= 0;
                completed <= 1;
                previous_direction <= wr;
            end
        end
    end
endmodule
