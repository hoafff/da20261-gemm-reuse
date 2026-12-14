#include <da20261.h>

// The boot image contains A, B, K and the XOR mask. The MCU uses one job
// descriptor twice; the second run does not initialize or clear C.
int main(void) {
    const unsigned k = *(volatile uint32_t *)(uintptr_t)0x3ff0;
    const unsigned mask = *(volatile uint32_t *)(uintptr_t)0x3ff4;
    if ((k != 73 && k != 74) || (mask != 0 && mask != 255))
        return 1;

    enum { M = 7, N = 32, C_ADDR = 0x3400 };
    volatile uint8_t *a = (volatile uint8_t *)(uintptr_t)A_BASE;
    volatile int32_t *c = (volatile int32_t *)(uintptr_t)C_ADDR;
    const struct gemm_job job = {M, N, k, A_BASE, B_BASE, C_ADDR, 4096};
    c[-1] = 0x6d0fb154;
    c[M*N] = 0x6d0fb154;
    for (unsigned run = 0; run < 2; ++run) {
        if (run == 1) {
            // The same read-modify-write loop runs in both cohorts. No reset,
            // host-side RAM edit, B update or C clear separates the two jobs.
            for (unsigned i = 0; i < M*k; ++i)
                a[i] ^= (uint8_t)mask;
        }
        if (gemm_run(&job, run ? DA20261_IRQ : DA20261_POLL) != GEMM_OK)
            return 2;
        if (gemm_event.pending != 1 || gemm_event.after_ack != 0 ||
            c[-1] != 0x6d0fb154 || c[M*N] != 0x6d0fb154)
            return 3;

        // One firmware anchor. The independent host plan checks every word
        // twice: once at DMA write acceptance and once at CPU readback.
        int changed = run && mask;
        int first = k == 73 ? (changed ? 62190 : -63519) : (changed ? 62508 : -63843);
        if (c[0] != first)
            return 4;
        for (unsigned i = 1; i < M*N; ++i)
            (void)c[i];
        mailbox.marker = run + 1;
    }
    return 0;
}
