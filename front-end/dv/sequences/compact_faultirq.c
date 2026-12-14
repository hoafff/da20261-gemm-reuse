#include <da20261.h>

enum { COOKIE=0x13579bdf, GUARD=0x3456a987 };
static volatile int8_t *const a = (volatile int8_t *)0x3000;
static volatile int8_t *const b = (volatile int8_t *)0x3100;
static volatile int32_t *const c = (volatile int32_t *)0x3200;

// Collision stimulus only. Interrupts remain masked until the controlled
// W1C/event collision. The SDK's real trap handler then consumes ERROR.
static void exercise_w1c(void) {
    REG(0x44)=3;
    REG(0x20)=9; REG(0x24)=9; REG(0x28)=4;
    REG(0x2c)=0x3000; REG(0x30)=0x3100; REG(0x34)=0x3200;
    REG(0x38)=4096;
    REG(0x18)=1;
    do {
        REG(0x40)=2;
    } while (REG(0x40)==0);
    __asm__ volatile("csrs mie,%0\n\tcsrsi mstatus,8" :: "r"(0x800u) : "memory");
    while (!gemm_event.pending) BARRIER();
    __asm__ volatile("csrci mstatus,8" ::: "memory");
}

int main(void) {
    const struct gemm_job job={9,9,4,0x3000,0x3100,0x3200,4096};
    unsigned mode=mailbox.mode;
    int restart=mailbox.recovery_cookie==COOKIE;
    if (restart) {
        mailbox.recovery_cookie=0;
        if (REG(0x40) || REG(0x48) || REG(0x1c)!=0x28 || c[-1]!=GUARD || c[81]!=GUARD) return 10;
        // For diagnosis only. An aborted product is never an input to the next job.
        unsigned changed=0;
        for(unsigned i=0;i<81;i++) changed+=c[i]!=GUARD;
        mailbox.cycles_low=changed;
    } else {
        for (int i=-1;i<=81;i++) c[i]=GUARD;
        mailbox.recovery_cookie=COOKIE;
    }
    for (int i=0;i<36;i++) a[i]=(restart ? -1:1)*(1+i/4);
    for (int t=0;t<4;t++) for(int j=0;j<9;j++) b[9*t+j]=j+1;
    if(!restart) {
        if(mode>=4 && mode<=6) exercise_w1c();
        else if(gemm_run(&job,DA20261_IRQ)!=GEMM_FATAL) return 11;
        if(gemm_event.pending!=2 || gemm_event.after_ack || !(gemm_event.status&16) ||
           gemm_event.panels!=0x01000401 || !gemm_event.code || REG(0x40)) return 12;
        mailbox.cycles_low=gemm_event.addr;
        mailbox.cycles_high=gemm_event.info;
        mailbox.marker=gemm_event.code;
        (void)c[0]; // HALT must still deny the load after the ISR acknowledged ERROR.
        return 13;
    }
    if(gemm_run(&job,DA20261_IRQ)!=GEMM_OK || gemm_event.pending!=1 ||
       gemm_event.after_ack || gemm_event.panels!=0xff030404) return 14;
    for(int i=0;i<9;i++) for(int j=0;j<9;j++)
        if(c[i*9+j]!=mul_i32(-4*(i+1),j+1)) return 15;
    if(c[-1]!=GUARD || c[81]!=GUARD) return 16;
    return 0;
}
