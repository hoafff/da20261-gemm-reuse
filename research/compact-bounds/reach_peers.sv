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
    assign fetch_req_valid=reach.env[0 +: 1];
    assign fetch_req_addr=reach.env[1 +: 32];
    assign cpu_mem_debt=reach.env[33 +: 1];
    assign cpu_valid=reach.env[34 +: 1];
    assign cpu_write=reach.env[35 +: 1];
    assign cpu_addr=reach.env[36 +: 32];
    assign cpu_wdata=reach.env[68 +: 32];
    assign cpu_wstrb=reach.env[100 +: 4];
    assign o_apb_paddr=reach.env[104 +: 32];
    assign o_apb_pwrite=reach.env[136 +: 1];
    assign o_apb_pstrb=reach.env[137 +: 4];
    assign o_apb_psel=reach.env[141 +: 1];
    assign o_apb_penable=reach.env[142 +: 1];
    assign o_apb_pwdata=reach.env[143 +: 32];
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
    assign rdata0=reach.env[241 +: 32];
    assign rdata1=reach.env[273 +: 32];
endmodule
