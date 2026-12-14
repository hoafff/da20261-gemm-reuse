#include <da20261.h>

// Both operand arrays are preloaded from the seeded boot image. All
// subsequent accesses, including the two sentinel reads, pass through P0.
#define SHAPE(r,c,d) {r,c,d},
static const uint8_t shapes[][3] = {
#include "shapes.h"
};
#undef SHAPE

int main(void) {
    const unsigned base = 0x3400;
    volatile uint32_t *c = (volatile uint32_t *)(uintptr_t)base;
    for (unsigned i = 0; i < sizeof shapes / sizeof shapes[0]; ++i) {
        const unsigned m=shapes[i][0], n=shapes[i][1], k=shapes[i][2];
        const unsigned count=mul_i32(m,n);
        const struct gemm_job job = {m,n,k,A_BASE,B_BASE,base,4096};
        for (unsigned trial=0; trial<4; ++trial) {
            unsigned irq=trial & 1;
            c[-1] = 0x6d0fb154;
            c[count] = 0x6d0fb154;
            if (gemm_run(&job,irq) != GEMM_OK) return 1;
            if (gemm_event.pending!=1 || gemm_event.after_ack!=0 ||
                c[-1]!=0x6d0fb154 || c[count]!=0x6d0fb154) return 2;
            for (unsigned x=0; x<count; ++x) (void)c[x];
            mailbox.marker = 4*i+trial+1;
        }
    }
    return 0;
}
