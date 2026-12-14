#include <da20261.h>

// Keep a boot cookie in a reserved RAM word, outside the two jobs and startup
// sections. There is one ELF, and the bench does not reload RAM at warm reset.
int main(void) {
    volatile uint32_t *cookie=(volatile uint32_t *)(uintptr_t)0x3ff0;
    if (*cookie==0) {
        *cookie=0x51a7b007;
        const struct gemm_job old={8,9,4,0x1000,0x2000,0x3000,4096};
        enum gemm_result result=gemm_run(&old,1);
        if (gemm_event.after_ack!=0) return 1;
        if (result==GEMM_FATAL && gemm_event.pending==2 &&
            (gemm_event.panels&31)==(gemm_event.code==0x10 ? 0:1) && ((gemm_event.status>>8)&15)==6) {
            mailbox.marker=0x100+gemm_event.code;
        } else if (result==GEMM_OK && gemm_event.pending==1 &&
                   (gemm_event.panels&31)==2) {
            mailbox.marker=0x101;
        } else return 2;
        for (;;) { __asm__ volatile("nop"); }
    }
    if (*cookie!=0x51a7b007) return 3;
    volatile uint32_t *c=(volatile uint32_t *)(uintptr_t)0x3800;
    const struct gemm_job next={7,9,73,0x1800,0x2800,0x3800,8192};
    c[-1]=0x0f1e2d3c;
    c[63]=0x76543210;
    if (gemm_run(&next,0)!=GEMM_OK || gemm_event.pending!=1 ||
        gemm_event.after_ack!=0 || (gemm_event.panels&31)!=2) return 4;
    if (c[-1]!=0x0f1e2d3c || c[63]!=0x76543210) return 5;
    for (unsigned i=0;i<63;i++) (void)c[i];
    mailbox.marker=0x200;
    return 0;
}
