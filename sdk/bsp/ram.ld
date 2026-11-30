ENTRY(_start)
MEMORY { FW (rwx) : ORIGIN = 0, LENGTH = 4096 }
SECTIONS {
    .text : {
        KEEP(*(.init)) *(.text .text.*) KEEP(*(.boundary))
        . = ALIGN(4); __guard_start = .; __guard_end = .;
    } >FW
    .rodata : { *(.rodata .rodata.* .srodata*) } >FW
    .data : { *(.data .data.* .sdata*) } >FW
    .bss (NOLOAD) : { . = ALIGN(4); __bss_start = .; KEEP(*(.boundary_data)) *(.sbss* .bss* COMMON) . = ALIGN(4); __bss_end = .; } >FW
    __user_stack = 0xd00; __irq_stack = 0xf80;
    .mailbox 0xf80 (NOLOAD) : { KEEP(*(.mailbox)) } >FW
    ASSERT(__bss_end + 512 <= __user_stack, "insufficient user stack")
    __operand_floor = ORIGIN(FW) + LENGTH(FW);
    __ram_end = 0x4000;
    ASSERT(__irq_stack - __user_stack >= 256, "insufficient interrupt stack")
    ASSERT(SIZEOF(.mailbox) <= 128, "test mailbox overlaps operands")
}
