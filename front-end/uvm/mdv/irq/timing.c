#include <da20261.h>

// Deliberate APB collision stimulus. M-mode interrupts stay masked while
// this loop generates ACKs; the controller's IRQ enable is independent.
int main(void) {
    const uint32_t mode=*(volatile uint32_t *)(uintptr_t)0x3ff0;
    const uint32_t enabled=mode>=3;
    const uint32_t late=(mode==2 || mode==5);
    __asm__ volatile("csrci mstatus,8" ::: "memory");
    *(volatile uint32_t *)(uintptr_t)0x1000=2;
    *(volatile uint32_t *)(uintptr_t)0x2000=0xfd;
    REG(0x20)=1; REG(0x24)=1; REG(0x28)=1;
    REG(0x2c)=0x1000; REG(0x30)=0x2000; REG(0x34)=0x3000;
    REG(0x38)=4096; REG(0x44)=enabled; REG(0x18)=1;
    do { REG(0x40)=1; } while (!(REG(0x1c)&2));
    if (REG(0x40)!=(late ? 0:1)) return 1;
    if (enabled && !late) {
        __asm__ volatile("csrs mie,%0\n\tcsrsi mstatus,8" :: "r"(0x800u) : "memory");
        while (!gemm_event.pending) BARRIER();
        __asm__ volatile("csrci mstatus,8" ::: "memory");
        if (gemm_event.pending!=1 || (gemm_event.status&6)!=2 ||
            gemm_event.panels!=0xff000101 || gemm_event.after_ack) return 2;
    } else if (!late) {
        REG(0x40)=1;
    }
    if (REG(0x40)!=0 || *(volatile int32_t *)(uintptr_t)0x3000!=-6) return 3;
    return 0;
}
