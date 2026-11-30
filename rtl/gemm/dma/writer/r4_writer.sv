// A single result slot decouples native acceptance from RAM commit.
// Its p/q, address and payload are immutable until its write is retired.
module r4_writer(
    input logic clk,rst_n,start,live,monitor_live,halt,fatal_edge,
    input logic [15:0] m,n, input logic [31:0] c,
    input logic [6:0] quota_increment, input logic ov, output logic ordy,
    input logic [31:0] od, input logic [3:0] ok, input logic olast,
    output logic want, input logic chosen,write_ok,
    output logic [31:0] wa,wd, output logic [4:0] committed,
    output logic last_ack,panel_ack,bad_meta,had_output,slot_full,
    output logic [7:0] stream_panel,write_panel, output logic wa_overflow
);
    logic [5:0] m0,n0;
    logic [3:0] i,j;
    logic [4:0] p_accept;
    logic [5:0] q_accept,write_q;
    logic [6:0] ack_words;
    logic [10:0] budget,count;
    logic [32:0] cursor,panel_base;
    logic pending,held_panel_end,held_job_end;
    wire [15:0] remaining_m=m-16'(m0), remaining_n=n-16'(n0);
    wire [4:0] rm = remaining_m>16'd8 ? 5'd8 : remaining_m[4:0];
    wire [4:0] rn = remaining_n>16'd8 ? 5'd8 : remaining_n[4:0];
    wire final_n = remaining_n<=16'd8;
    wire row_end = j+1==rn;
    wire panel_end = row_end && i+1==rm;
    wire job_end = panel_end && final_n && remaining_m<=16'd8;
    wire [2:0] pm_count = 3'((m+16'd7)>>3);
    wire [2:0] pn_count = 3'((n+16'd7)>>3);
    wire [4:0] panels = pm_count*pn_count;
    // CMD_PENDING already owns a fresh snapshot, even if a previous job
    // exhausted both its cursor and quota before this command could fire.
    wire cmd_pending = monitor_live && !live && !halt;
    assign stream_panel = cmd_pending ? 8'd0 :
                          (monitor_live && p_accept<panels ? 8'(p_accept) : 8'hff);
    assign ordy = rst_n && live && !halt && !slot_full &&
                  p_accept==committed && p_accept<panels;
    assign had_output = ov && ordy;
    wire excess = ov && monitor_live && (cmd_pending || count>=budget);
    wire index_bad = 5'(i)>=rm || 5'(j)>=rn || 7'(q_accept)!=ack_words;
    assign bad_meta = rst_n && (excess || (had_output && (ok!=4'hf || olast!=job_end || index_bad)));

    // pending is reserved at first RAM offer. The issuer retains that offer
    // itself across stall/fatal. Pre-edge output and RAM handshakes must
    // remain independent of the combinational first-fatal selector.
    assign want = rst_n && !halt && slot_full && !pending;
    wire retire = slot_full && pending && write_ok;
    wire good_ack = retire && !halt && !fatal_edge &&
                    write_panel==8'(committed) && 7'(write_q)==ack_words;
    assign last_ack = good_ack && held_job_end;
    assign panel_ack = good_ack && held_panel_end;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m0<=0; n0<=0; i<=0; j<=0; p_accept<=0; q_accept<=0;
            ack_words<=0; committed<=0; count<=0; budget<=0;
            slot_full<=0; pending<=0; held_job_end<=0; held_panel_end<=0;
            cursor<=0; panel_base<=0; wa<=0; wd<=0; wa_overflow<=0; write_panel<=0; write_q<=0;
        end else if (start || cmd_pending) begin
            m0<=0; n0<=0; i<=0; j<=0; p_accept<=0; q_accept<=0;
            ack_words<=0; committed<=0; count<=0; budget<=0;
            slot_full<=0; pending<=0; held_job_end<=0; held_panel_end<=0;
            cursor<={1'b0,c}; panel_base<={1'b0,c};
        end else begin
            if (live && !halt) budget<=budget+11'(quota_increment);
            if (had_output) begin
                count<=count+1'b1;
                if (!fatal_edge && !bad_meta) begin
                    wd<=od; wa<=cursor[31:0]; wa_overflow<=cursor[32]; slot_full<=1;
                    write_panel<=8'(p_accept); write_q<=q_accept;
                    held_panel_end<=panel_end; held_job_end<=job_end;
                end
                // Advance the acceptance cursor at native fire. The slot
                // still identifies the old word at its RAM response.
                if (panel_end) begin
                    p_accept<=p_accept+1'b1; q_accept<=0; i<=0; j<=0;
                    if (final_n) begin
                        n0<=0; m0<=m0+6'd8;
                        panel_base<=panel_base+33'd32*n;
                        cursor<=panel_base+33'd32*n;
                    end else begin
                        n0<=n0+6'd8; cursor<=panel_base+33'd4*(33'(n0)+33'd8);
                    end
                end else begin
                    q_accept<=q_accept+1'b1;
                    if (row_end) begin
                        i<=i+1'b1; j<=0; cursor<=cursor+33'd4*(33'(n)-33'(rn)+33'd1);
                    end else begin
                        j<=j+1'b1; cursor<=cursor+33'd4;
                    end
                end
            end

            if (chosen) pending<=1;
            if (retire) begin
                slot_full<=0; pending<=0;
            end else if ((fatal_edge || halt) && !pending && !chosen) begin
                // This slot never reached the RAM interface.
                slot_full<=0;
            end
            if (good_ack) begin
                if (held_panel_end) begin committed<=committed+1'b1; ack_words<=0; end
                else ack_words<=ack_words+1'b1;
            end
        end
    end
endmodule
