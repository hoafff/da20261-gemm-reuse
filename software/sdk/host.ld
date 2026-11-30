/* Reserve the two host communication words alongside the existing r4.5 BSP. */
ASSERT(_start == ORIGIN(FW), "r4.5 requires _start at reset PC 0")
SECTIONS {
    .sdk_host 0x0ff8 (NOLOAD) : {
        __da20261_exit_word = .;
        . += 4;
        __da20261_output_word = .;
        . += 4;
    } >FW
} INSERT AFTER .mailbox;
