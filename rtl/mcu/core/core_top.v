`timescale 1ns / 1ps
// ==============================================================================
// TOP MODULE: riscv_core_top
// ARCHITECTURE: 3-Stage Decoupled Elastic Pipeline with Full Data Forwarding
//               (Stage 1: IF, Stage 2: ID/EX, Stage 3: MEM/WB)
// ISA: RV32I + RV32M + Zicsr + Packed SIMD 4x INT8 Dot-Product (smdot.i8)
// ==============================================================================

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
    `include "riscv_core_defines.vh"

    // =========================================================================
    // WIRE DECLARATIONS
    // =========================================================================

    // 1. STAGE 1 (IF) SIGNALS
    wire [31:0] w_if_pc, w_if_pc_plus_4;
    wire [31:0] w_if_instr;
    wire        w_if_pred_taken;
    wire        w_if_valid;

    // 1.1. PIPE_REG_IF_ID -> STAGE 2 (ID/EX) SIGNALS
    wire [31:0] w_id_pc, w_id_pc_plus_4;
    wire [31:0] w_id_instr;
    wire        w_id_pred_taken;
    wire        w_id_valid;

    // 2. FORWARDING UNIT SIGNALS
    wire [4:0]  w_id_fwd_rs1, w_id_fwd_rs2;
    wire [1:0]  w_fwd_a;
    wire [1:0]  w_fwd_b;
    wire [1:0]  w_fwd_store;
    wire        w_stall_load_use;

    // 3. STAGE 2 (ID/EX) SIGNALS -> PIPE_REG_EX_MEM
    wire [4:0]  w_id_rs1_addr, w_id_rs2_addr;
    wire        w_id_rs1_used, w_id_rs2_used;

    wire        w_id_ex_branch_taken;
    wire        w_id_ex_branch_mispredict;
    wire [31:0] w_id_ex_branch_recovery_tgt;
    wire        w_id_ex_jalr_en;
    wire [31:0] w_id_ex_jalr_tgt;

    wire        w_id_ex_valid;
    wire [31:0] w_id_ex_pc, w_id_ex_pc_plus_4;
    wire [31:0] w_id_ex_result;
    (* keep = "true" *) wire [31:0] w_id_ex_mem_addr;
    wire [31:0] w_id_ex_store_data;
    wire [4:0]  w_id_ex_rd_addr;
    wire        w_id_ex_reg_write;
    wire [1:0]  w_id_ex_result_src;
    wire        w_id_ex_mem_read, w_id_ex_mem_write;
    wire [1:0]  w_id_ex_mem_size;
    wire        w_id_ex_mem_uns;

    wire [31:0] w_id_ex_rs1_data;
    wire [11:0] w_id_ex_csr_addr;
    wire [2:0]  w_id_ex_csr_op;
    wire        w_id_ex_csr_read, w_id_ex_csr_write;
    wire        w_id_ex_is_ecall, w_id_ex_is_ebreak, w_id_ex_is_mret, w_id_ex_sleep_req;
    wire        w_id_ex_illegal_instr;
    wire [31:0] w_id_ex_instr;
    wire        w_id_mul_busy;

    // 4. PIPE_REG_EX_MEM -> STAGE 3 (MEM/WB)
    wire        w_ex_mem_valid;
    wire [31:0] w_ex_mem_pc, w_ex_mem_pc_plus_4;
    wire [31:0] w_ex_mem_result;
    wire [31:0] w_ex_mem_store_data;
    wire [4:0]  w_ex_mem_rs1_addr;
    wire [4:0]  w_ex_mem_rd_addr;
    wire        w_ex_mem_reg_write;
    wire [1:0]  w_ex_mem_result_src;
    wire        w_ex_mem_mem_read, w_ex_mem_mem_write;
    wire [1:0]  w_ex_mem_size;
    wire        w_ex_mem_uns;

    wire [31:0] w_ex_mem_rs1_data;
    wire [11:0] w_ex_mem_csr_addr;
    wire [2:0]  w_ex_mem_csr_op;
    wire        w_ex_mem_csr_read, w_ex_mem_csr_write;
    wire        w_ex_mem_is_ecall, w_ex_mem_is_ebreak, w_ex_mem_is_mret, w_ex_mem_sleep_req;
    wire        w_ex_mem_illegal_instr;
    wire [31:0] w_ex_mem_instr;

    // 5. STAGE 3 (MEM/WB) -> REGISTER FILE & FORWARDING UNIT
    wire        w_wb_we;
    wire [4:0]  w_wb_rd_addr;
    wire [31:0] w_wb_data;

    // 6. MEMORY INTERFACE (SRAM PORT 0 & APB)
    wire [31:0] w_dmem_addr;
    wire [31:0] w_dmem_wdata;
    wire [3:0]  w_dmem_we;
    wire        w_ex_is_device;

    wire [31:0] w_apb_rdata;
    wire        w_apb_ready;
    wire        w_apb_bus_error;
    // Stall and retire the MEM/WB instruction on its own response.
    wire mem_access = w_ex_mem_valid && (w_ex_mem_mem_read || w_ex_mem_mem_write);
    wire bad_size = w_ex_mem_size == 3 ||
                    (w_ex_mem_size == 2 && |w_dmem_addr[1:0]) ||
                    (w_ex_mem_size == 1 && w_dmem_addr[0]);
    reg issued;
    assign cpu_valid = i_rst_n && mem_access && !w_ex_is_device && !bad_size && !issued;
    assign cpu_addr = {w_dmem_addr[31:2],2'b0};
    assign cpu_wdata = cpu_valid && w_ex_mem_mem_write ? w_dmem_wdata : 0;
    assign cpu_write = w_ex_mem_mem_write;
    assign cpu_wstrb = cpu_valid && w_ex_mem_mem_write ? w_dmem_we : 4'b0;
    // P0 debt starts at offer, includes the response edge and excludes APB.
    assign cpu_mem_debt = i_rst_n && (cpu_valid || issued || cpu_rsp_valid);
    always @(posedge i_clk or negedge i_rst_n) begin
        if (!i_rst_n) issued <= 0;
        else if (cpu_valid && cpu_ready) issued <= 1;
        else if (cpu_rsp_valid) issued <= 0;
    end
    wire w_mem_bus_error = (mem_access && bad_size) || w_apb_bus_error ||
                           (issued && cpu_rsp_valid && cpu_rsp_error);
    wire [31:0] w_dmem_rdata_mux = w_ex_is_device ? w_apb_rdata : cpu_rdata;
    wire w_dmem_ready_mux = !mem_access || bad_size ||
                            (w_ex_is_device ? w_apb_ready : (issued && cpu_rsp_valid));

    // 6.1. EXTERNAL INTERRUPT SYNCHRONIZATION
    wire        w_ext_irq_sync;
    wire        w_timer_irq_sync;


    // 8. HAZARD UNIT CONTROL
    wire        w_hz_trap_taken;
    wire        w_hz_stall_pc;
    wire        w_hz_stall_if_id, w_hz_flush_if_id;
    wire        w_hz_flush_id_ex;
    wire        w_hz_stall_ex_mem, w_hz_flush_ex_mem;
    wire        w_hz_mem_en, w_hz_wb_en;

    // Simulation & Testbench Backward Compatibility Aliases
    wire        w_hz_stall_pipe        = w_hz_stall_pc;
    wire        w_ex_branch_taken      = w_id_ex_branch_taken;
    wire        w_ex_branch_mispredict = w_id_ex_branch_mispredict;

    // 9. CSR UNIT
    wire        w_csr_exc_req, w_csr_int_req;
    wire [31:0] w_csr_data, w_csr_pc;
    wire        w_csr_pc_sel;

    // =========================================================================
    // 2. APB BRIDGE (MEMORY-MAPPED I/O IN STAGE 3)
    // =========================================================================
    apb_bridge u_apb_bridge (
        .i_clk         (i_clk),
        .i_rst_n       (i_rst_n),
        
        .i_bus_read    (w_ex_mem_mem_read & w_ex_mem_valid & w_ex_is_device & ~bad_size & w_hz_mem_en),
        .i_bus_wstrb   (w_ex_is_device && !bad_size ? w_dmem_we : 4'b0000),
        .i_addr        ({w_dmem_addr[31:2],2'b0}),
        .i_wdata       (w_dmem_wdata),
        
        .o_cpu_rdata   (w_apb_rdata),
        .o_dmem_ready  (w_apb_ready),
        .o_bus_error   (w_apb_bus_error),
        
        .o_apb_paddr   (o_apb_paddr),
        .o_apb_pwrite  (o_apb_pwrite),
        .o_apb_pstrb   (o_apb_pstrb),
        .o_apb_psel    (o_apb_psel),
        .o_apb_penable (o_apb_penable),
        .o_apb_pwdata  (o_apb_pwdata),
        .i_apb_prdata  (i_apb_prdata),
        .i_apb_pready  (i_apb_pready),
        .i_apb_pslverr (i_apb_pslverr)
    );

    // =========================================================================
    // 3. STAGE 1: INSTRUCTION FETCH (IF)
    // =========================================================================
    // MEM/WB is the oldest instruction. On a map change it may finish (or
    // keep its bus debt); replay the oldest younger PC under the new map.
    wire [31:0] w_next_uncommitted_pc = w_id_valid ? w_id_pc : w_if_pc;
    stage_if u_stage_if (
        .i_clk                     (i_clk),
        .i_rst_n                   (i_rst_n),
        
        .i_stall                   (w_hz_stall_pc),
        .i_flush                   (fetch_perm_change),
        .i_restart_pc              (w_next_uncommitted_pc),
        
        .i_csr_pc_sel              (w_csr_pc_sel),
        .i_csr_pc                  (w_csr_pc),
        .i_jalr_en                 (w_id_ex_jalr_en),
        .i_jalr_target             (w_id_ex_jalr_tgt),
        .i_branch_mispredict       (w_id_ex_branch_mispredict),
        .i_branch_recovery_target  (w_id_ex_branch_recovery_tgt),
        
        .fetch_req_valid           (fetch_req_valid),
        .fetch_req_addr            (fetch_req_addr),
        .fetch_req_ready           (fetch_req_ready),
        .fetch_rsp_valid           (fetch_rsp_valid),
        .fetch_rsp_data            (fetch_rsp_data),
        .fetch_rsp_error           (fetch_rsp_error),
        
        .o_pc                      (w_if_pc),
        .o_pc_plus_4               (w_if_pc_plus_4),
        .o_instr                   (w_if_instr),
        .o_pred_taken              (w_if_pred_taken),
        .o_valid                   (w_if_valid)
    );

    // =========================================================================
    // 3.1. PIPELINE REGISTER 1: IF / ID_EX (pipe_reg_if_id)
    // =========================================================================
    pipe_reg_if_id u_pipe_reg_if_id (
        .i_clk                     (i_clk),
        .i_rst_n                   (i_rst_n),
        
        .i_stall                   (w_hz_stall_if_id),
        .i_flush                   (w_hz_flush_if_id || fetch_perm_change),
        
        .i_valid                   (w_if_valid),
        .i_pc                      (w_if_pc),
        .i_pc_plus_4               (w_if_pc_plus_4),
        .i_instr                   (w_if_instr),
        .i_pred_taken              (w_if_pred_taken),
        
        .o_valid                   (w_id_valid),
        .o_pc                      (w_id_pc),
        .o_pc_plus_4               (w_id_pc_plus_4),
        .o_instr                   (w_id_instr),
        .o_pred_taken              (w_id_pred_taken),
        .o_fwd_rs1                 (w_id_fwd_rs1),
        .o_fwd_rs2                 (w_id_fwd_rs2)
    );

    // =========================================================================
    // 4. DATA FORWARDING UNIT
    // =========================================================================
    forwarding_unit u_fwd (
        .i_id_ex_rs1        (w_id_fwd_rs1),
        .i_id_ex_rs2        (w_id_fwd_rs2),
        .i_id_ex_rs1_used   (w_id_rs1_used),
        .i_id_ex_rs2_used   (w_id_rs2_used),
        .i_id_ex_valid      (w_id_valid),
        
        .i_ex_mem_rd        (w_ex_mem_rd_addr),
        .i_ex_mem_reg_write (w_ex_mem_reg_write),
        .i_ex_mem_mem_read  (w_ex_mem_mem_read),
        .i_ex_mem_valid     (w_ex_mem_valid),
        
        .o_forward_a        (w_fwd_a),
        .o_forward_b        (w_fwd_b),
        .o_forward_store    (w_fwd_store),
        .o_stall_load_use   (w_stall_load_use)
    );

    // =========================================================================
    // 5. STAGE 2: INSTRUCTION DECODE & EXECUTE (ID/EX)
    // =========================================================================
    stage_id_ex u_stage_id_ex (
        .i_clk                     (i_clk),
        .i_rst_n                   (i_rst_n),
        .i_stall                   (w_hz_stall_pc),
        .i_stall_load_use          (w_stall_load_use),
        .i_flush                   (w_hz_flush_id_ex || fetch_perm_change),
        
        .i_valid                   (w_id_valid),
        .i_pc                      (w_id_pc),
        .i_pc_plus_4               (w_id_pc_plus_4),
        .i_instr                   (w_id_instr),
        .i_pred_taken              (w_id_pred_taken),
        
        .i_forward_a               (w_fwd_a),
        .i_forward_b               (w_fwd_b),
        .i_forward_store           (w_fwd_store),
        .i_fwd_ex_mem_data         (w_wb_data),
        .i_fwd_mem_wb_data         (w_wb_data),
        
        .i_wb_we                   (w_wb_we),
        .i_wb_rd_addr              (w_wb_rd_addr),
        .i_wb_data                 (w_wb_data),
        
        .o_rs1_addr                (w_id_rs1_addr),
        .o_rs2_addr                (w_id_rs2_addr),
        .o_rs1_used                (w_id_rs1_used),
        .o_rs2_used                (w_id_rs2_used),
        
        .o_branch_taken            (w_id_ex_branch_taken),
        .o_branch_mispredict       (w_id_ex_branch_mispredict),
        .o_branch_recovery_target  (w_id_ex_branch_recovery_tgt),
        .o_jalr_en_out             (w_id_ex_jalr_en),
        .o_jalr_target             (w_id_ex_jalr_tgt),
        
        .o_valid                   (w_id_ex_valid),
        .o_pc                      (w_id_ex_pc),
        .o_pc_plus_4               (w_id_ex_pc_plus_4),
        .o_ex_result               (w_id_ex_result),
        .o_mem_addr                (w_id_ex_mem_addr),
        .o_store_data              (w_id_ex_store_data),
        .o_rs1_data                (w_id_ex_rs1_data),
        .o_rd_addr                 (w_id_ex_rd_addr),
        .o_reg_write               (w_id_ex_reg_write),
        .o_result_src              (w_id_ex_result_src),
        .o_mem_read                (w_id_ex_mem_read),
        .o_mem_write               (w_id_ex_mem_write),
        .o_mem_size                (w_id_ex_mem_size),
        .o_mem_uns                 (w_id_ex_mem_uns),
        
        .o_csr_addr                (w_id_ex_csr_addr),
        .o_csr_op                  (w_id_ex_csr_op),
        .o_csr_read                (w_id_ex_csr_read),
        .o_csr_write               (w_id_ex_csr_write),
        .o_is_ecall                (w_id_ex_is_ecall),
        .o_is_ebreak               (w_id_ex_is_ebreak),
        .o_is_mret                 (w_id_ex_is_mret),
        .o_sleep_req               (w_id_ex_sleep_req),
        .o_illegal_instr           (w_id_ex_illegal_instr),
        .o_instr                   (w_id_ex_instr),
        .o_mul_busy                (w_id_mul_busy)
    );

    // =========================================================================
    // 6. PIPELINE REGISTER (STAGE 2 ID/EX -> STAGE 3 MEM/WB)
    // =========================================================================
    pipe_reg_ex_mem u_pipe_reg_ex_mem (
        .i_clk           (i_clk),
        .i_rst_n         (i_rst_n),
        
        .i_stall         (w_hz_stall_ex_mem),
        .i_flush         (w_hz_flush_ex_mem),
        
        .i_valid         (w_id_ex_valid),
        .i_pc            (w_id_ex_pc),
        .i_pc_plus_4     (w_id_ex_pc_plus_4),
        .i_ex_result     (w_id_ex_result),
        .i_store_data    (w_id_ex_store_data),
        .i_rs1_data      (w_id_ex_rs1_data),
        .i_rs1_addr      (w_id_rs1_addr),
        .i_rd_addr       (w_id_ex_rd_addr),
        .i_reg_write     (w_id_ex_reg_write),
        .i_result_src    (w_id_ex_result_src),
        .i_mem_read      (w_id_ex_mem_read),
        .i_mem_write     (w_id_ex_mem_write),
        .i_mem_size      (w_id_ex_mem_size),
        .i_mem_uns       (w_id_ex_mem_uns),
        
        .i_csr_addr      (w_id_ex_csr_addr),
        .i_csr_op        (w_id_ex_csr_op),
        .i_csr_read      (w_id_ex_csr_read),
        .i_csr_write     (w_id_ex_csr_write),
        .i_is_ecall      (w_id_ex_is_ecall),
        .i_is_ebreak     (w_id_ex_is_ebreak),
        .i_is_mret       (w_id_ex_is_mret),
        .i_sleep_req     (w_id_ex_sleep_req),
        .i_illegal_instr (w_id_ex_illegal_instr),
        .i_instr         (w_id_ex_instr),
        
        .o_valid         (w_ex_mem_valid),
        .o_pc            (w_ex_mem_pc),
        .o_pc_plus_4     (w_ex_mem_pc_plus_4),
        .o_ex_result     (w_ex_mem_result),
        .o_store_data    (w_ex_mem_store_data),
        .o_rs1_data      (w_ex_mem_rs1_data),
        .o_rs1_addr      (w_ex_mem_rs1_addr),
        .o_rd_addr       (w_ex_mem_rd_addr),
        .o_reg_write     (w_ex_mem_reg_write),
        .o_result_src    (w_ex_mem_result_src),
        .o_mem_read      (w_ex_mem_mem_read),
        .o_mem_write     (w_ex_mem_mem_write),
        .o_mem_size      (w_ex_mem_size),
        .o_mem_uns       (w_ex_mem_uns),
        
        .o_csr_addr      (w_ex_mem_csr_addr),
        .o_csr_op        (w_ex_mem_csr_op),
        .o_csr_read      (w_ex_mem_csr_read),
        .o_csr_write     (w_ex_mem_csr_write),
        .o_is_ecall      (w_ex_mem_is_ecall),
        .o_is_ebreak     (w_ex_mem_is_ebreak),
        .o_is_mret       (w_ex_mem_is_mret),
        .o_sleep_req     (w_ex_mem_sleep_req),
        .o_illegal_instr (w_ex_mem_illegal_instr),
        .o_instr         (w_ex_mem_instr)
    );


    // =========================================================================
    // 7. STAGE 3: MEMORY ACCESS & WRITE-BACK (MEM/WB)
    // =========================================================================
    stage_mem_wb u_stage_mem_wb (
        .i_valid         (w_ex_mem_valid),
        .i_pc            (w_ex_mem_pc),
        .i_pc_plus_4     (w_ex_mem_pc_plus_4),
        .i_ex_result     (w_ex_mem_result),
        .i_store_data    (w_ex_mem_store_data),
        .i_rd_addr       (w_ex_mem_rd_addr),
        .i_reg_write     (w_ex_mem_reg_write),
        .i_result_src    (w_ex_mem_result_src),
        
        .i_mem_read      (w_ex_mem_mem_read),
        .i_mem_write     (w_ex_mem_mem_write),
        .i_mem_size      (w_ex_mem_size),
        .i_mem_uns       (w_ex_mem_uns),
        .i_csr_data      (w_csr_data),
        
        .i_mem_en        (w_hz_mem_en),
        .i_wb_en         (w_hz_wb_en),
        
        .i_dmem_rdata    (w_dmem_rdata_mux),
        
        .o_dmem_addr     (w_dmem_addr),
        .o_dmem_wdata    (w_dmem_wdata),
        .o_dmem_we       (w_dmem_we),
        .o_is_device_bus (w_ex_is_device),
        
        .o_wb_we         (w_wb_we),
        .o_wb_rd_addr    (w_wb_rd_addr),
        .o_wb_data       (w_wb_data)
    );

    // =========================================================================
    // 8. HAZARD CONTROLLER
    // =========================================================================
    hazard_unit u_hazard (
        .i_clk               (i_clk),
        .i_rst_n             (i_rst_n),
        
        .i_branch_mispredict (w_id_ex_branch_mispredict),
        .i_jalr_en           (w_id_ex_jalr_en),
        .i_stall_load_use    (w_stall_load_use),
        .i_mul_busy          (w_id_mul_busy),
        
        .i_ex_mem_valid      (w_ex_mem_valid),
        .i_ex_mem_mem_read   (w_ex_mem_mem_read),
        .i_ex_mem_mem_write  (w_ex_mem_mem_write),
        .i_dmem_ready        (w_dmem_ready_mux),
        
        .i_exc_req           (w_csr_exc_req),
        .i_int_req           (w_csr_int_req),
        .i_mret              (w_ex_mem_is_mret),
        
        .o_trap_taken        (w_hz_trap_taken),
        .o_stall_pc          (w_hz_stall_pc),
        .o_stall_if_id       (w_hz_stall_if_id),
        .o_flush_if_id       (w_hz_flush_if_id),
        .o_flush_id_ex       (w_hz_flush_id_ex),
        .o_stall_ex_mem      (w_hz_stall_ex_mem),
        .o_flush_ex_mem      (w_hz_flush_ex_mem),
        
        .o_mem_en            (w_hz_mem_en),
        .o_wb_en             (w_hz_wb_en)
    );

    // =========================================================================
    // 8.1. EXTERNAL INTERRUPT 2-FF SYNCHRONIZERS (METASTABILITY HARDENING)
    // =========================================================================
    sync_2ff #(.WIDTH(1), .RST_VAL(0)) u_sync_ext_irq (
        .i_clk   (i_clk),
        .i_rst_n (i_rst_n),
        .i_async (i_ext_irq),
        .o_sync  (w_ext_irq_sync)
    );

    sync_2ff #(.WIDTH(1), .RST_VAL(0)) u_sync_timer_irq (
        .i_clk   (i_clk),
        .i_rst_n (i_rst_n),
        .i_async (i_timer_irq),
        .o_sync  (w_timer_irq_sync)
    );

    // =========================================================================
    // 9. CSR UNIT (PRIVILEGED MACHINE-MODE CONTROL)
    // =========================================================================
    CSR_Unit u_csr (
        .i_clk             (i_clk),
        .i_rst_n           (i_rst_n),
        
        .i_ext_irq         (w_ext_irq_sync),
        .i_timer_irq       (w_timer_irq_sync),
        
        .i_is_ecall        (w_ex_mem_is_ecall),
        .i_is_ebreak       (w_ex_mem_is_ebreak),
        .i_illegal_instr   (w_ex_mem_illegal_instr),
        .i_instr           (w_ex_mem_instr),
        .i_bus_error       (w_mem_bus_error),
        .i_mem_write       (w_ex_mem_mem_write),
        .i_valid           (w_ex_mem_valid),
        
        .i_trap_taken      (w_hz_trap_taken),
        .o_exc_req         (w_csr_exc_req),
        .o_int_req         (w_csr_int_req),
        
        .i_alu_result      (w_ex_mem_result),
        .i_pc              (w_ex_mem_pc),
        .i_next_commit_pc  (w_next_uncommitted_pc),
        .i_rs1_data        (w_ex_mem_rs1_data),
        .i_rs1_addr        (w_ex_mem_rs1_addr),
        
        .i_csr_addr        (w_ex_mem_csr_addr),
        .i_csr_write       (w_ex_mem_csr_write),
        .i_csr_read        (w_ex_mem_csr_read),
        .i_csr_op          (w_ex_mem_csr_op),
        .i_is_mret         (w_ex_mem_is_mret),
        
        .o_csr_data        (w_csr_data),
        .o_csr_pc          (w_csr_pc),
        .o_csr_pc_sel      (w_csr_pc_sel)
    );

endmodule