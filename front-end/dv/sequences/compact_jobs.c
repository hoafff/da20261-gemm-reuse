#include <da20261.h>

// The MCU writes both operands and reads every result over the fabric.
// The scalar oracle below uses global matrix coordinates.
static const uint8_t shapes[][3] = {
    {6, 32, 80}, {7, 32, 73}, {7, 32, 74}, {6, 8, 80},
    {6, 32, 88}, {28, 24, 72}, {29, 16, 85}, {32, 32, 128}
};

static int8_t a_value(unsigned index, unsigned seed) {
    return (int8_t)((29*index + 17*(index >> 2) + seed) & 255);
}

static int8_t b_value(unsigned index, unsigned seed) {
    return (int8_t)((53*index + 11*(index >> 3) + seed + 3) & 255);
}

int main(void) {
    volatile int8_t *a = (volatile int8_t *)(uintptr_t)A_BASE;
    volatile int8_t *b = (volatile int8_t *)(uintptr_t)B_BASE;
    volatile int32_t *c = (volatile int32_t *)(uintptr_t)C_BASE;
    for (unsigned s = 0; s < sizeof shapes / sizeof shapes[0]; s++) {
        unsigned m = shapes[s][0], n = shapes[s][1], k = shapes[s][2];
        struct gemm_job job = {.m=m, .n=n, .k=k, .a=A_BASE, .b=B_BASE, .c=C_BASE};
        for (unsigned i = 0; i < m*k; i++)
            a[i] = a_value(i,s);
        for (unsigned i = 0; i < k*n; i++)
            b[i] = b_value(i,s);
        for (unsigned irq = 0; irq < 2; irq++) {
            for (unsigned i = 0; i < m*n; i++) c[i] = 0x76543210;
            enum gemm_result rc = gemm_run(&job, irq);
            if (rc != GEMM_OK) return 100 + rc;
            for (unsigned i = 0; i < m; i++)
                for (unsigned j = 0; j < n; j++) {
                    int32_t expected = 0;
                    for (unsigned t = 0; t < k; t++)
                        expected += mul_i32(a_value(i*k+t,s), b_value(t*n+j,s));
                    if (c[i*n+j] != expected) return 200 + s;
                }
        }
    }
    return 0;
}
