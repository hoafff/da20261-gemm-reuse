module riscv_core_top (
`ifdef USE_POWER_PINS
    inout  wire        vccd1,
    inout  wire        vssd1,
`endif
    input  wire        i_clk,
    input  wire        i_rst_n,

    // ==========================================
    // EXTERNAL INTERRUPTS
    // ==========================================
    output wire        fetch_req_valid,
    output wire [31:0] fetch_req_addr,
    input  wire        fetch_req_ready, fetch_rsp_valid, fetch_rsp_error,
    input  wire [31:0] fetch_rsp_data,
    input  wire        fetch_perm_change,
    output wire        cpu_mem_debt,
    output wire        cpu_valid,
    input  wire        cpu_ready,
    output wire        cpu_write,
    output wire [31:0] cpu_addr, cpu_wdata,
    output wire [3:0]  cpu_wstrb,
    input  wire        cpu_rsp_valid, cpu_rsp_error,
    input  wire [31:0] cpu_rdata,
    input  wire        i_ext_irq,
    input  wire        i_timer_irq,

    // ==========================================
    // APB MASTER INTERFACE
    // ==========================================
    output wire [31:0] o_apb_paddr,
    output wire        o_apb_pwrite,
    output wire [3:0]  o_apb_pstrb,
    output wire        o_apb_psel,
    output wire        o_apb_penable,
    output wire [31:0] o_apb_pwdata,

    input  wire [31:0] i_apb_prdata,
    input  wire        i_apb_pready,
    input  wire        i_apb_pslverr
);
    assign fetch_req_valid=link.env[0 +: 1];
    assign fetch_req_addr=link.env[1 +: 32];
    assign cpu_mem_debt=link.env[33 +: 1];
    assign cpu_valid=link.env[34 +: 1];
    assign cpu_write=link.env[35 +: 1];
    assign cpu_addr=link.env[36 +: 32];
    assign cpu_wdata=link.env[68 +: 32];
    assign cpu_wstrb=link.env[100 +: 4];
    assign o_apb_paddr=link.env[104 +: 32];
    assign o_apb_pwrite=link.env[136 +: 1];
    assign o_apb_pstrb=link.env[137 +: 4];
    assign o_apb_psel=link.env[141 +: 1];
    assign o_apb_penable=link.env[142 +: 1];
    assign o_apb_pwdata=link.env[143 +: 32];
endmodule
module r4_core #(parameter bit A_ONLY=0, RETAIN_A=0)(
    input logic clk,rst_n,cmd_valid, output logic cmd_ready, input logic [15:0] m,n,k,
    input logic iv, output logic ir, input logic [31:0] idata, input logic [3:0] ikeep, input logic ilast,
    output logic ov, input logic ordy, output logic [31:0] od, output logic [3:0] okeep, output logic olast,
    output logic done,busy,error, output logic [3:0] error_code,
    output logic ram_re,ram_we,
    output logic native_tag_valid, output logic [7:0] native_panel,native_chunk
);
    assign cmd_ready=link.env[175 +: 1];
    assign ir=link.env[176 +: 1];
    assign ov=link.env[177 +: 1];
    assign od=link.env[178 +: 32];
    assign okeep=link.env[210 +: 4];
    assign olast=link.env[214 +: 1];
    assign done=link.env[215 +: 1];
    assign busy=link.env[216 +: 1];
    assign error=link.env[217 +: 1];
    assign error_code=link.env[218 +: 4];
    assign ram_re=link.env[222 +: 1];
    assign ram_we=link.env[223 +: 1];
    assign native_tag_valid=link.env[224 +: 1];
    assign native_panel=link.env[225 +: 8];
    assign native_chunk=link.env[233 +: 8];
endmodule
module r4_system_sram (
    input  logic clk, ce0, we0,
    input  logic [11:0] addr0,
    input  logic [3:0] wmask0,
    input  logic [31:0] wdata0,
    output logic [31:0] rdata0,
    input  logic ce1,
    input  logic [11:0] addr1,
    output logic [31:0] rdata1
);
    assign rdata0=link.env[241 +: 32];
    assign rdata1=link.env[273 +: 32];
endmodule
