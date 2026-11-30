#include "da20261.h"

/* LLD --wrap=main runs the application through this shim after normal BSP startup. */
extern int __real_main(void);
extern volatile int32_t __da20261_exit_word;
extern volatile int32_t __da20261_output_word;

void da20261_put_i32(int32_t value) {
    __da20261_output_word = value;
}

int __wrap_main(void) {
    int status = __real_main();
    __da20261_exit_word = status;
    return status;
}

int32_t __mulsi3(int32_t a, int32_t b) {
    return mul_i32(a, b);
}
