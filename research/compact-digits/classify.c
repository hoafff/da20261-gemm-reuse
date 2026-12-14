#include <da20261.h>
// Signed features and prototypes are already resident. One GEMM per batch.
// -||x||^2 is identical for every class, so it cancels from argmax.
int main(void) {
    const uint32_t rows = mailbox.m;
    if (!rows || rows > 32 || mailbox.mode > 1) return 1;
    volatile int32_t *const norm = (volatile int32_t *)(uintptr_t)0x2400;
    volatile int32_t *const products = (volatile int32_t *)(uintptr_t)C_BASE;
    mailbox.marker = 1;
    struct gemm_job job = {rows, 10, 76, A_BASE, B_BASE, C_BASE, 4096};
    if (gemm_run(&job, mailbox.mode) != GEMM_OK) return 2;
    for (unsigned i = 0; i < rows; ++i) {
        int32_t best = INT32_MIN;
        unsigned winner = 0;
        for (unsigned j = 0; j < 10; ++j) {
            int32_t score = 2 * products[10*i+j] - norm[j];
            if (score > best) {
                best = score;
                winner = j;
            }
        }
        da20261_put_i32(winner);
    }
    mailbox.marker = 2;
    return 0;
}
