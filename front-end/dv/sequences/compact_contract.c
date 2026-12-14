#include <da20261.h>

// Use an isolated mailbox word for A. No code, stack or live mailbox state shares it.
int main(void) {
    const unsigned low = 0x0ff0;
    volatile int8_t *a = (volatile int8_t *)(uintptr_t)A_BASE;
    volatile int8_t *b = (volatile int8_t *)(uintptr_t)B_BASE;
    volatile int32_t *c = (volatile int32_t *)(uintptr_t)C_BASE;
    struct gemm_job j = {1, 1, 1, low, B_BASE, C_BASE, 4096};
    *(volatile uint32_t *)(uintptr_t)low = 0x80;
    b[0] = 127;
    c[0] = 0x12345678;
    if (gemm_run(&j, DA20261_POLL) != GEMM_INVALID_ARGUMENT || c[0] != 0x12345678) return 1;
    mailbox.marker = 1;
    // Bypass the allocator deliberately to test the hardware contract.
    REG(0x20) = 1; REG(0x24) = 1; REG(0x28) = 1;
    REG(0x2c) = low; REG(0x30) = B_BASE; REG(0x34) = C_BASE; REG(0x38) = 4096;
    REG(0x18) = 1;
    while (!(REG(0x1c) & 6u)) BARRIER();
    if ((REG(0x1c) & 7u) != 2 || REG(0x40) != 1 || c[0] != -16256) return 2;
    REG(0x40) = 1;
    j.a = A_BASE;
    for (unsigned trial = 0; trial < 3; ++trial) {
        j.k = trial == 2 ? 127 : 128;
        for (unsigned i=0; i<128; ++i) {
            a[i] = -128;
            b[i] = trial == 0 ? -128 : trial == 1 ? 127 : (i & 1) ? -127 : 127;
        }
        c[1] = 0x12345678;
        if (gemm_run(&j, trial & 1) != GEMM_OK) return 3;
        int32_t expected = trial == 0 ? 2097152 : trial == 1 ? -2080768 : -16256;
        if (c[0] != expected || c[1] != 0x12345678) return 4;
    }
    return 0;
}
