#include <da20261.h>

// A and B come from a fixed image. The passive monitor checks every CPU read
// against a full signed dot product, including the transaction after the last ACK.
static const uint8_t ks[] = {63,64,65,73,74,85,86,102,103,127,128};
static const uint8_t ns[] = {8,9,16,32};
enum { OUT_BASE=0x3400, GUARD=0x6d0fb154 };
int main(void) {
    volatile uint32_t *out = (volatile uint32_t *)(uintptr_t)OUT_BASE;
    const unsigned limit = mailbox.m;
    unsigned pair = 0;
    for (unsigned r=1; r<=8; ++r)
        for (unsigned nc=0; nc<sizeof(ns); ++nc)
            for (unsigned kc=0; kc<sizeof(ks); ++kc,++pair) {
                unsigned m=8+r, n=ns[nc], k=ks[kc], count=mul_i32(m,n);
                const struct gemm_job job = {m,n,k,A_BASE,B_BASE,OUT_BASE,4096};
                for (unsigned stress=0; stress<2; ++stress) {
                    out[-1]=GUARD;
                    out[count]=GUARD;
                    if (gemm_run(&job,pair&1) != GEMM_OK) return 1;
                    if (gemm_event.pending!=1 || gemm_event.after_ack!=0 ||
                        out[-1]!=GUARD || out[count]!=GUARD) return 2;
                    for (unsigned i=0; i<count; ++i) (void)out[i];
                    // Read full 64-bit counters through LO/HI as software would.
                    for (unsigned i=0; i<8; ++i) {
                        REG(0x54)=i;
                        (void)REG(0x58);
                        if (REG(0x5c)) return 3;
                    }
                    mailbox.marker=2*pair+stress+1;
                }
                if (pair+1==limit) return 0;
            }
    return 4;
}
