#include <da20261.h>

enum { M = 2, N = 2, K = 3 };

static const int8_t a_values[M * K] = {
    1, -2,  3,
    4,  0, -1,
};
static const int8_t b_values[K * N] = {
     2,  1,
    -3,  4,
     5, -2,
};
static const int32_t expected[M * N] = {23, -13, 3, 6};

int main(void) {
    static const struct gemm_job job = {
        .m = M, .n = N, .k = K,
        .a = A_BASE, .b = B_BASE, .c = C_BASE, .wd = 8192,
    };
    static const enum da20261_wait_mode modes[] = {DA20261_POLL, DA20261_IRQ};
    volatile int8_t *a = (volatile int8_t *)(uintptr_t)A_BASE;
    volatile int8_t *b = (volatile int8_t *)(uintptr_t)B_BASE;
    volatile int32_t *c = (volatile int32_t *)(uintptr_t)C_BASE;

    for (unsigned i = 0; i < M * K; ++i)
        a[i] = a_values[i];
    for (unsigned i = 0; i < K * N; ++i)
        b[i] = b_values[i];

    int result = 0;
    for (unsigned run = 0; run < sizeof modes / sizeof modes[0]; ++run) {
        /* All expected words are nonzero, so a missing write stays visible. */
        for (unsigned i = 0; i < M * N; ++i)
            c[i] = 0;

        enum gemm_result status = gemm_run(&job, modes[run]);
        if (status != GEMM_OK)
            return (int)status;

        for (unsigned i = 0; i < M * N; ++i) {
            int32_t word = c[i];
            da20261_put_i32(word);
            if (word != expected[i])
                result = -1;
        }
    }
    return result;
}
