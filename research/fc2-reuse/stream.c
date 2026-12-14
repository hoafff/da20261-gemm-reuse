#include "image.c"

/* All input bitmaps are in system RAM before reset is released. Each one is
 * copied to the normal application's scratch buffer before its inference. */
int main(void) {
    unsigned count = mailbox.n;
    unsigned policy = mailbox.mode;
    if (mailbox.m != 1 || !count || count > 31 ||
        (policy != 0 && policy != 4 && policy != 5 && policy != 6))
        return 10;
    const volatile uint32_t *next = (const volatile uint32_t *)0x2080;
    mark(7);
    if (policy == 5)
        transpose_weights(10, 32, (const uint8_t *)W2, (uint32_t *)CPU_W2T);
    mark(8);
    for (unsigned i = 0; i < count; ++i) {
        volatile uint32_t *dst = (volatile uint32_t *)RAW_OR_C;
        for (unsigned word = 0; word < 32; ++word)
            *dst++ = *next++;
        if (policy == 6)
            transpose_weights(10, 32, (const uint8_t *)W2, (uint32_t *)CPU_W2T);
        int err = run_image(policy != 0);
        if (err) return err;
    }
    return 0;
}
