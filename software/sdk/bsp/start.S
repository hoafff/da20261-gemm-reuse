    .section .init,"ax",@progbits
    .globl _start
    .option push
    .option norvc
_start:
    la sp, __user_stack
    la t0, __irq_stack
    csrw mscratch, t0
    la t0, trap_entry
    csrw mtvec, t0
    la t0, __bss_start
    la t1, __bss_end
1:  bgeu t0, t1, 2f
    sw zero, 0(t0)
    addi t0,t0,4
    j 1b
2:  call main
3:  j 3b
    .balign 4
    .globl trap_entry
trap_entry:
    csrrw sp, mscratch, sp
    # Preserve all integer caller-saved registers across the asynchronous C call.
    addi sp,sp,-64
    sw ra,0(sp)
    sw t0,4(sp)
    sw t1,8(sp)
    sw t2,12(sp)
    sw a0,16(sp)
    sw a1,20(sp)
    sw a2,24(sp)
    sw a3,28(sp)
    sw a4,32(sp)
    sw a5,36(sp)
    sw a6,40(sp)
    sw a7,44(sp)
    sw t3,48(sp)
    sw t4,52(sp)
    sw t5,56(sp)
    sw t6,60(sp)
    csrr a0,mcause
    csrr a1,mepc
    call fw_trap
    csrw mepc,a0
    lw ra,0(sp)
    lw t0,4(sp)
    lw t1,8(sp)
    lw t2,12(sp)
    lw a0,16(sp)
    lw a1,20(sp)
    lw a2,24(sp)
    lw a3,28(sp)
    lw a4,32(sp)
    lw a5,36(sp)
    lw a6,40(sp)
    lw a7,44(sp)
    lw t3,48(sp)
    lw t4,52(sp)
    lw t5,56(sp)
    lw t6,60(sp)
    addi sp,sp,64
    csrrw sp,mscratch,sp
    mret

    .globl fw_start_checked, fw_start_store, fw_start_recover
fw_start_checked:
    li t0,0x40001000
    li t1,1
fw_start_store:
    sw t1,0x18(t0)
    li a0,0
    ret
fw_start_recover:
    li a0,1
    ret

#ifdef R4_DEMO45
    .globl demo_sum_load, demo_denied_load
demo_sum_load:
    lw a0,0(a0)
    ret
demo_denied_load:
    lw a0,0(a0)
    ret
#endif
    .option pop
    .section .boundary,"ax",@progbits
    .option push
    .option norvc
    .globl store_at_text_boundary
store_at_text_boundary:
    sw a1,0(a0)
    ret
    .option pop
