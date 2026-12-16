.option rvc
.option norelax
.section .text.im2col, "ax", @progbits
.globl im2col8_coffee_top
.globl coffee_real_lbu
.globl coffee_pack_sb
.globl coffee_kpad_sb
# a0=historical stripe 0..3, a1=448B A region or +224;
# output y=(stripe>>1), x=8+8*(stripe&1)..15+8*(stripe&1).
# Pure leaf; only a0..a7,t0,t2; no call or stack.
im2col8_coffee_top:
 c.mv a2,a0
 c.andi a0,2
 c.add a0,a2
 slli a2,a0,1
 c.add a0,a2
 c.slli a0,3
 c.lui a5,1
 c.add a0,a5
 addi a0,a0,-75
 c.li a7,8
 addi t2,zero,-128
.Lpatch:
 c.mv a4,a0
 c.li a3,3
.Lrow:
 addi a2,a1,9
 c.mv t0,a4
.Lbyte:
 c.mv a6,t2
 bltu t0,a5,.Lstore
coffee_real_lbu:
 lbu a6,0(t0)
.Lstore:
coffee_pack_sb:
 sb a6,0(a1)
 c.addi a1,1
 c.addi t0,1
 bne a1,a2,.Lbyte
 addi a4,a4,96
 c.addi a3,-1
 c.bnez a3,.Lrow
coffee_kpad_sb:
 sb zero,0(a1)
 c.addi a1,1
 c.addi a0,3
 c.addi a7,-1
 bne a7,zero,.Lpatch
 c.jr ra
.size im2col8_coffee_top, .-im2col8_coffee_top
