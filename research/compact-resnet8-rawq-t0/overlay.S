.option rvc
.option norelax
.equ RQ_ARM, 0xa7c
.equ RQ_CAP, 0x40002000

.section .entry,"ax",@progbits
.global b_submit
b_submit:
 addi sp,sp,-32
 sw ra,28(sp)
 sw s0,24(sp)
 sw s1,20(sp)
 sw s2,16(sp)
 sw s3,12(sp)
 sw s4,8(sp)
 sw s5,4(sp)
 csrrci s5,mstatus,8
 li s0,0x40001000
 li s1,RQ_CAP
 mv s2,a1
 li s3,0x3400
 li t0,0x3800
 li s4,1
 beq s2,t0,pointer_ok
 addi t0,t0,256
 li s4,2
 bne s2,t0,b_fail
pointer_ok:
 li t0,0xa5c
 bne a0,t0,b_fail
 sw a0,0(sp)
 la t1,legacy_id
 mv t0,s0
 li a2,6
legacy_identity:
 lw t2,0(t0)
 lw a3,0(t1)
 bne t2,a3,b_fail
 addi t0,t0,4
 addi t1,t1,4
 addi a2,a2,-1
 bnez a2,legacy_identity
 lw a0,0(sp)
 la t1,descriptor
 li a2,7
descriptor_check:
 lw t2,0(a0)
 lw a3,0(t1)
 bne t2,a3,b_fail
 addi a0,a0,4
 addi t1,t1,4
 addi a2,a2,-1
 bnez a2,descriptor_check
 j probe_or_config

.section .veneer,"ax",@progbits
.global b_trap_entry
b_trap_entry:
 j b_trap

.section .quant,"ax",@progbits
.global b_skip_quant
b_skip_quant:
 c.jr ra

.section .body,"ax",@progbits
probe_or_config:
 lw a3,0x1c(s0)
 andi t0,a3,0x1d
 li t1,8
 bne t0,t1,b_fail
 lw a3,0x40(s0)
 bnez a3,b_fail
 li t6,RQ_ARM
 li t0,1
 bne s4,t0,verify_prior
 mv t0,s1
 la t1,rq_id
 li a2,3
b_probe_loop:
 sw t0,0(t6)
.global b_probe_lw
b_probe_lw:
 lw t2,0(t0)
 sw zero,0(t6)
 lw a3,0(t1)
 bne t2,a3,b_fail
 addi t0,t0,4
 addi t1,t1,4
 addi a2,a2,-1
 bnez a2,b_probe_loop
verify_prior:
 lw a3,0x18(s1)
 li t0,0
 li t1,1
 beq s4,t1,verified_previous_expected
 li t0,0x00011140
verified_previous_expected:
 bne a3,t0,b_fail
config:
 sw zero,0x44(s0)
 lw t0,0(sp)
 addi t1,s0,0x20
 li a2,7
b_config_loop:
 lw t2,0(t0)
 sw t2,0(t1)
 addi t0,t0,4
 addi t1,t1,4
 addi a2,a2,-1
 bnez a2,b_config_loop
 sw s3,0x0c(s1)
 sw s2,0x10(s1)
 lw a3,0x1c(s0)
 andi a3,a3,0x1d
 li t0,8
 bne a3,t0,b_fail
 addi t0,s1,0x14
 sw t0,0(t6)
 li t1,0x00010001
.global b_start_sw
b_start_sw:
 sw t1,0(t0)
 sw zero,0(t6)
 li a2,4096
b_poll:
 lw a3,0x1c(s0)
 andi t2,a3,0x16
 bnez t2,b_terminal
 addi a2,a2,-1
 bnez a2,b_poll
 j b_fail
b_terminal:
 andi a3,a3,0x17
 li t0,2
 bne a3,t0,b_fail
 lw a3,0x40(s0)
 li t0,1
 bne a3,t0,b_fail
 lw a3,0x3c(s0)
 li t0,0xff030404
 bne a3,t0,b_fail
 lw a3,0x18(s1)
 slli t0,s4,16
 li t1,0x1140
 or t0,t0,t1
 bne a3,t0,b_fail
 lw a3,0x1c(s1)
 bne a3,s3,b_fail
 lw a3,0x20(s1)
 bne a3,s2,b_fail
 li t0,1
 sw t0,0x40(s0)
 lw a3,0x40(s0)
 bnez a3,b_fail
 lw a3,0x1c(s0)
 andi a3,a3,0x1d
 li t0,8
 bne a3,t0,b_fail
 li a0,0
 j b_return
b_probe_failed:
 li t6,RQ_ARM
 sw zero,0(t6)
 li a0,10
 j b_return
b_start_failed:
 li t6,RQ_ARM
 sw zero,0(t6)
 lw t0,0x1c(s0)
 andi t0,t0,0x717
 li t1,0x404
 bne t0,t1,b_fail
 lw t0,0x40(s0)
 li t1,2
 bne t0,t1,b_fail
 lw t2,0x48(s0)
 lw t2,0x4c(s0)
 lw t2,0x50(s0)
 sw t1,0x40(s0)
 lw t2,0x40(s0)
 bnez t2,b_fail
b_fail:
 li a0,11
b_return:
 andi t0,s5,8
 csrs mstatus,t0
 lw s5,4(sp)
 lw s4,8(sp)
 lw s3,12(sp)
 lw s2,16(sp)
 lw s1,20(sp)
 lw s0,24(sp)
 lw ra,28(sp)
 addi sp,sp,32
 ret
.global b_trap
b_trap:
 csrr t0,mtval
 li t1,RQ_ARM
 lw t2,0(t1)
 beqz t2,b_unexpected
 bne t0,t2,b_unexpected
 li t1,5
 bne a0,t1,b_test_store
 la t1,b_probe_lw
 bne a1,t1,b_unexpected
 la a0,b_probe_failed
 ret
b_test_store:
 li t1,7
 bne a0,t1,b_unexpected
 la t1,b_start_sw
 bne a1,t1,b_unexpected
 la a0,b_start_failed
 ret
b_unexpected:
 li t0,0xff8
 li t1,0x0bad
 sw t1,0(t0)
1: j 1b

.section .checks,"a",@progbits
.balign 4
legacy_id:
 .word 0x44413236,0x80030001,0x707f,0x40080802,0x00802020,0x10048001
descriptor:
 .word 16,16,28,0x1c00,0x2800,0x2000,8192
rq_id:
 .word 0x52415751,0x10000,0xf
