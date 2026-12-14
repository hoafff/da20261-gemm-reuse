#include <da20261.h>

// One ELF. Each shard chooses M by the boot image at 0x3ff0, beyond the
// largest guard at 0x3c00. Work and delay policy change without resetting.
static const uint8_t ns[]={8,9,16,32};
static const uint8_t ks[]={63,64,65,73,74,85,86,102,103,127,128};
int main(void) {
    const unsigned m=*(volatile uint32_t *)(uintptr_t)0x3ff0;
    if (m<9 || m>16) return 1;
    volatile uint32_t *c=(volatile uint32_t *)(uintptr_t)0x3400;
    unsigned marker=0;
    for (unsigned i=0; i<sizeof ns; i++) {
        unsigned n=ns[i], words=mul_i32(m,n);
        for (unsigned j=0; j<sizeof ks; j++) {
            const struct gemm_job job={m,n,ks[j],A_BASE,B_BASE,0x3400,4096};
            for (unsigned trial=0;trial<4;trial++) {
                c[-1]=0x6d0fb154;
                c[words]=0x6d0fb154;
                if (gemm_run(&job,trial & 1)!=GEMM_OK) return 2;
                if (gemm_event.pending!=1 || gemm_event.after_ack!=0 ||
                    c[-1]!=0x6d0fb154 || c[words]!=0x6d0fb154) return 3;
                for (unsigned x=0; x<words; ++x) (void)c[x];
                mailbox.marker=++marker;
            }
        }
    }
    return 0;
}
