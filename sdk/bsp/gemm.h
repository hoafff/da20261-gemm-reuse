#ifndef R4_GEMM_H
#define R4_GEMM_H

#include <stdint.h>

#define REG(off) (*(volatile uint32_t *)(uintptr_t)(0x40001000u + (off)))
#define BARRIER() __asm__ volatile("" ::: "memory")

enum { A_BASE = 0x1000, B_BASE = 0x2000, C_BASE = 0x3000, RAM_END = 0x4000 };
enum gemm_result {
    GEMM_OK, GEMM_WRONG_DEVICE, GEMM_INVALID_ARGUMENT, GEMM_NOT_READY,
    GEMM_INCONSISTENT, GEMM_BUSY, GEMM_CONFIG_REJECT, GEMM_MMIO_FAULT, GEMM_FATAL
};

struct gemm_job { uint32_t m, n, k, a, b, c, wd; };
struct gemm_event {
    uint32_t code, addr, info, status, panels, pending, after_ack, cause, pc;
};
/* CODE/ADDR/INFO describe an error event. A synchronous MMIO fault with
 * pending=0 has only cause, pc, status, pending and the attempted descriptor. */
extern volatile struct gemm_event gemm_event;
extern volatile struct gemm_job gemm_attempt;
enum gemm_result gemm_run(const struct gemm_job *job, unsigned use_irq);

/* The historical tb_soc ABI occupies the first ten words. RAM survives reset. */
struct case_mailbox {
    uint32_t m, n, k, mode, marker, result, cycles_low, cycles_high, cause, pc;
#ifdef R4_DEMO45
    uint32_t recovery_cookie;
    int32_t sum[4];
#endif
};
extern volatile struct case_mailbox mailbox;

static inline int32_t mul_i32(int32_t a, int32_t b) {
    int32_t result;
    __asm__ (".insn r 0x33,0,1,%0,%1,%2" : "=r"(result) : "r"(a), "r"(b));
    return result;
}

#endif
