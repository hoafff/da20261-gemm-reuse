#ifndef DA20261_H
#define DA20261_H

#include "gemm.h"

enum da20261_wait_mode {
    DA20261_POLL = 0,
    DA20261_IRQ = 1,
};

/* Each store emits one signed 32-bit word. */
void da20261_put_i32(int32_t value);

#endif
