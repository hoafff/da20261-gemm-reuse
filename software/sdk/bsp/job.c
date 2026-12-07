#include "gemm.h"

volatile struct case_mailbox mailbox __attribute__((section(".mailbox")));
volatile struct gemm_event gemm_event;
volatile struct gemm_job gemm_attempt;
static volatile unsigned expected_panels, start_armed, irq_result, start_error;
extern const char fw_start_store[], fw_start_recover[], __operand_floor[], __ram_end[];
extern int fw_start_checked(void);

enum { COMMAND=0x18, STATUS=0x1c, PANELS=0x3c, PENDING=0x40, ENABLE=0x44,
       CODE=0x48, ADDR=0x4c, INFO=0x50 };
enum { BUSY=1, JOB_DONE=2, ERROR=4, READY=8, FATAL=16, DONE_IRQ=1, ERROR_IRQ=2 };

static int identified(void) {
    unsigned id=REG(0), abi=REG(4), caps=REG(8), geometry=REG(12);
    unsigned limits=REG(16), memory=REG(20);
    if (id!=0x44413236 || limits!=0x00802020 || memory!=0x10048001) return 0;
#if !defined(R4_DEMO45) || defined(DA20261_RESEARCH_ABI)
    /* Explicitly supported by the historical reload/hold experiment runner. */
    if (abi==0x80030001) return caps==0x707f && geometry==0x40080802;
#endif
    return abi==0x30000 && caps==0xf07f && geometry==0x20080802;
}

static int fits(uint32_t base, uint32_t bytes) {
    return !(base & 7) && base >= (uintptr_t)__operand_floor &&
           base <= (uintptr_t)__ram_end - bytes;
}

static int preflight(const struct gemm_job *d) {
    if (!d->m || d->m>32 || !d->n || d->n>32 || !d->k || d->k>128 ||
        (d->wd && d->wd<4096)) return 0;
    unsigned a=(mul_i32(d->m,d->k)+3u)&~3u, b=(mul_i32(d->k,d->n)+3u)&~3u;
    unsigned c=4u*mul_i32(d->m,d->n);
    if (!fits(d->a,a) || !fits(d->b,b) || !fits(d->c,c)) return 0;
    return (d->a+a<=d->b || d->b+b<=d->a) &&
           (d->a+a<=d->c || d->c+c<=d->a) &&
           (d->b+b<=d->c || d->c+c<=d->b);
}

/* Only the owner of an event calls this, with external interrupts masked. */
static enum gemm_result consume(unsigned p, unsigned s) {
    unsigned panels=REG(PANELS);
    gemm_event.pending=p;
    gemm_event.status=s;
    gemm_event.panels=panels;
    enum gemm_result rc=GEMM_INCONSISTENT;
    if ((p & ERROR_IRQ) || (s & (ERROR|FATAL))) {
        gemm_event.code=REG(CODE);
        gemm_event.addr=REG(ADDR);
        gemm_event.info=REG(INFO);
        if (s & FATAL) rc=GEMM_FATAL;
        else if ((s & ERROR) && ((s>>8)&15)==4) rc=GEMM_CONFIG_REJECT;
    }
    if ((p & DONE_IRQ) || (!(p & ERROR_IRQ) && (s & JOB_DONE))) {
        unsigned total=(panels>>8)&31, completed=panels&31;
        rc=(s & (BUSY|ERROR|FATAL|JOB_DONE))==JOB_DONE && total==expected_panels &&
           completed==total && total && !(p & ERROR_IRQ) ? GEMM_OK : GEMM_INCONSISTENT;
    }
    if (p) {
        BARRIER();
        REG(PENDING)=p & (DONE_IRQ|ERROR_IRQ);
        gemm_event.after_ack=REG(PENDING);
    } else gemm_event.after_ack=0;
    return rc;
}

uint32_t fw_trap(uint32_t cause, uint32_t pc) {
    if (cause==0x8000000bu) {
        unsigned p=REG(PENDING), s=REG(STATUS);
        if (p) irq_result=1u+consume(p,s);
        return pc;
    }
    if (cause==7 && start_armed && pc==(uintptr_t)fw_start_store) {
        unsigned s=REG(STATUS), p=REG(PENDING);
        gemm_event.cause=cause;
        gemm_event.pc=pc;
        gemm_event.status=s;
        gemm_event.pending=p;
        /* A sticky CODE in CFG_REJECT alone is not a new config event. */
        if (((s>>8)&15)==4 && (s & (ERROR|FATAL))==ERROR && p==ERROR_IRQ)
            start_error=consume(ERROR_IRQ,s);
        else start_error=GEMM_MMIO_FAULT;
        return (uintptr_t)fw_start_recover;
    }
    mailbox.cause=cause;
    mailbox.pc=pc;
    mailbox.result=0xbad;
    for (;;) __asm__ volatile("" ::: "memory");
}

static enum gemm_result run_masked(const struct gemm_job *d, unsigned use_irq) {
    if (!identified()) return GEMM_WRONG_DEVICE;
    unsigned s=REG(STATUS);
    if (s & FATAL) { consume(REG(PENDING),s); return GEMM_FATAL; }
    if (s & BUSY) return GEMM_BUSY;
    unsigned p=REG(PENDING);
    if (p) {
        enum gemm_result old=consume(p,s);
        if (old==GEMM_INCONSISTENT || gemm_event.after_ack) return GEMM_INCONSISTENT;
    }
    if (!preflight(d)) return GEMM_INVALID_ARGUMENT;
    gemm_attempt.m=d->m; gemm_attempt.n=d->n; gemm_attempt.k=d->k;
    gemm_attempt.a=d->a; gemm_attempt.b=d->b; gemm_attempt.c=d->c; gemm_attempt.wd=d->wd;
    expected_panels=mul_i32((d->m+7)>>3,(d->n+7)>>3);
    irq_result=0;
    REG(ENABLE)=use_irq ? 3 : 0;
    REG(0x20)=d->m; REG(0x24)=d->n; REG(0x28)=d->k;
    REG(0x2c)=d->a; REG(0x30)=d->b; REG(0x34)=d->c; REG(0x38)=d->wd;
    BARRIER();
    if (!(REG(STATUS) & READY)) return GEMM_NOT_READY;
    start_armed=1;
    int trapped=fw_start_checked();
    start_armed=0;
    if (trapped) return start_error;
    if (use_irq) {
        __asm__ volatile("csrs mie,%0\n\tcsrsi mstatus,8" :: "r"(0x800u) : "memory");
        while (!irq_result) BARRIER();
        __asm__ volatile("csrci mstatus,8" ::: "memory");
        return irq_result-1u;
    }
    do { s=REG(STATUS); } while (!(s & (ERROR|JOB_DONE)));
    return consume(REG(PENDING),s);
}

enum gemm_result gemm_run(const struct gemm_job *job, unsigned use_irq) {
    unsigned saved_status, saved_mie;
    __asm__ volatile("csrrci %0,mstatus,8\n\tcsrr %1,mie"
                     : "=r"(saved_status), "=r"(saved_mie) :: "memory");
    enum gemm_result rc=run_masked(job,use_irq);
    if (!(saved_mie & 0x800)) __asm__ volatile("csrc mie,%0" :: "r"(0x800u) : "memory");
    if (saved_status & 8) __asm__ volatile("csrsi mstatus,8" ::: "memory");
    BARRIER();
    return rc;
}

#ifndef R4_DEMO45
volatile uint32_t boundary_word __attribute__((section(".boundary_data")));
extern void store_at_text_boundary(volatile uint32_t *, uint32_t);
static int32_t dot(uint32_t a,uint32_t b) {
    int32_t v;
    __asm__ (".insn r 0x33,4,4,%0,%1,%2" : "=r"(v) : "r"(a),"r"(b));
    return v;
}
static uint32_t pack4(int8_t *v,uint32_t s) {
    uint32_t x=0;
    for (unsigned i=0;i<4;i++) { x |= (uint32_t)(uint8_t)*v << (8*i); v+=s; }
    return x;
}
__attribute__((noinline))
static void cpu_gemm(unsigned m,unsigned n,unsigned k,int simd) {
    int8_t *ar=(int8_t *)(uintptr_t)0x1000u;
    int8_t *b=(int8_t *)(uintptr_t)0x2000u;
    int32_t *c=(int32_t *)(uintptr_t)0x3000u;
    for(unsigned i=0;i<m;i++,ar+=k) for(unsigned j=0;j<n;j++) {
        int32_t acc=0;
        unsigned x=0;
        int8_t *bc=b+j;
        if (simd) for(;x+4<=k;x+=4,bc+=4*n)
            acc+=dot(pack4(ar+x,1),pack4(bc,n));
        for(;x<k;x++,bc+=n) acc+=mul_i32(ar[x],*bc);
        *c++=acc;
    }
}
int main(void) {
    unsigned m=mailbox.m,n=mailbox.n,k=mailbox.k,mode=mailbox.mode;
    // Byte-lane smoke. High/low writes must merge in DIM_M, using the real bridge.
    REG(32)=0x01020304u;
    *(volatile uint8_t *)(uintptr_t)0x40001021u=0x5a;
    *(volatile uint16_t *)(uintptr_t)0x40001022u=0xb6c7;
    if(REG(32)!=0xb6c75a04u) { mailbox.result=0xb02; return 0; }
    mailbox.marker=1;
    BARRIER();
    unsigned rc=0;
    if(mode<2) {
        const struct gemm_job job={m,n,k,A_BASE,B_BASE,C_BASE,8192};
        rc=gemm_run(&job,mode);
        if(rc==GEMM_FATAL) rc=16u+gemm_event.code;
    }
    else if(mode<=3) cpu_gemm(m,n,k,mode==3);
    else if(mode==4) {
        __asm__ volatile("sw zero,0(%0)" :: "r"(0x40001021u) : "memory");
        rc=8;  // The synchronous exception handler reports mcause and mepc.
    } else if(mode==5 || mode==7) {
        uint32_t loaded,first,second;
        __asm__ volatile("lw %0,0(%3)\n\t"
            ".insn r 0x33,0,1,%1,%4,%5\n\t"
            ".insn r 0x33,0,1,%2,%6,%7"
            : "=&r"(loaded),"=&r"(first),"=&r"(second)
            : "r"(0xfa8u),"r"(7),"r"(9),"r"(3),"r"(11) : "memory");
        mailbox.cycles_low=first; mailbox.cycles_high=second;
        rc=loaded!=19 || first!=63 || second!=33 ? 9 : 0;
    } else if(mode==6) {
        store_at_text_boundary(&boundary_word,0x1acc1234u);
        rc=boundary_word==0x1acc1234u ? 0 : 10;
    }
    BARRIER();
    mailbox.marker=2;
    if (mode<2 && !rc) {
        REG(84)=0; mailbox.cycles_low=REG(88); mailbox.cycles_high=REG(92);
    }
    mailbox.result=rc ? 0xb00u+rc : 0x600du;
    return 0;
}
#endif
